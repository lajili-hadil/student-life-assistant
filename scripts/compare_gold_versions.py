"""Avant/après une correction des preuves acceptées (gold_pages), sur les MÊMES prédictions.

Le modèle n'est pas relancé : seules les annotations changent. Le tableau présente :
- Hit@k et MRR@10 : une page acceptée suffit (pages alternatives) ;
- recall@k de l'évaluateur du membre 4 (`src/evaluation/m4_eval.py`), avec sa définition
  actuelle : part des pages gold trouvées dans les k premiers résultats (toutes nécessaires).

Exemple (corpus review, bge-m3, 300 mots) :
    python -m scripts.compare_gold_versions \
        --predictions docs/results/dev_review_k20/bge-m3__cs300_ov50_ctx/predictions_m4.jsonl \
        --before data/evaluation/dev/questions_dev.jsonl \
        --after data/evaluation/dev/review/questions_dev_review_v1.jsonl \
        --out docs/results/dev_review_k20/avant_apres_gold_pages

`--before` peut être lié à un autre corpus_id (DEV core) : ses gold_pages sont alors évaluées
sur le corpus_id des prédictions, et ce remplacement est écrit dans le rapport.
"""

from __future__ import annotations

import argparse
import copy
import json
from pathlib import Path

from src.evaluation.m4_eval import evaluate, readl, unique_ranking

KS = (1, 3, 5)


def alternative_metrics(questions: list[dict], predictions: list[dict]) -> dict:
    """Hit@k et MRR@10 au niveau page : une seule page acceptée suffit."""
    by_id = {p["qid"]: p for p in predictions}
    hits = {k: [] for k in KS}
    rr = []
    for q in questions:
        if not q["answerable"]:
            continue
        gold = {(g["doc_id"], g["page"]) for g in q["gold_pages"]}
        ranks = [rank for rank, key in unique_ranking(by_id[q["qid"]]["results"]) if key in gold]
        first = min(ranks) if ranks else None
        for k in KS:
            hits[k].append(first is not None and first <= k)
        rr.append(1 / first if first is not None and first <= 10 else 0.0)
    n = len(rr)
    out = {f"hit@{k}": sum(v) / n for k, v in hits.items()}
    out["mrr@10"] = sum(rr) / n
    return out


def score(questions: list[dict], predictions: list[dict]) -> dict:
    m4 = evaluate(questions, predictions, allow_provisional=True)["metrics"]["all"]
    return {
        "n_questions": m4["n"],
        "n_answerable": m4["n_answerable"],
        "n_with_alternative_pages": sum(1 for q in questions if len(q["gold_pages"]) > 1),
        **alternative_metrics(questions, predictions),
        **{f"recall@{k}_m4": m4["retrieval"][f"recall@{k}"] for k in KS},
    }


def gold_set(q: dict) -> set[tuple[str, int]]:
    return {(g["doc_id"], g["page"]) for g in q["gold_pages"]}


def changed_qids(before: list[dict], after: list[dict]) -> list[str]:
    """qid dont les pages acceptées changent, appariés par qid (l'ordre des fichiers ne compte pas)."""
    b = {q["qid"]: q for q in before}
    a = {q["qid"]: q for q in after}
    if len(b) != len(before) or len(a) != len(after):
        raise SystemExit("Arrêt : qid en double dans un fichier de questions")
    if b.keys() != a.keys():
        raise SystemExit(f"Arrêt : questions différentes ; seulement avant={sorted(b.keys() - a.keys())}, "
                         f"seulement après={sorted(a.keys() - b.keys())}")
    return sorted(qid for qid in a if gold_set(a[qid]) != gold_set(b[qid]))


def table(rows: dict[str, dict]) -> str:
    cols = ["n_questions", "n_answerable", "n_with_alternative_pages", "hit@1", "hit@3", "mrr@10",
            "recall@1_m4", "recall@3_m4"]
    head = ["Version", "Questions", "Avec réponse", "Avec pages alternatives", "Hit@1", "Hit@3",
            "MRR@10", "recall@1 (M4)", "recall@3 (M4)"]
    lines = ["| " + " | ".join(head) + " |", "|---" + "|---:" * (len(head) - 1) + "|"]
    for name, r in rows.items():
        vals = [str(r[c]) if c.startswith("n_") else f"{r[c]:.3f}" for c in cols]
        lines.append(f"| {name} | " + " | ".join(vals) + " |")
    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--predictions", type=Path, required=True)
    ap.add_argument("--before", type=Path, required=True)
    ap.add_argument("--after", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()

    preds = readl(args.predictions)
    corpus_ids = {p.get("corpus_id") for p in preds}
    if len(corpus_ids) != 1:
        raise SystemExit(f"Arrêt : prédictions sur plusieurs corpus {sorted(map(str, corpus_ids))}")
    corpus_id = corpus_ids.pop()

    before = readl(args.before)
    relabeled = sorted({q.get("corpus_id") for q in before} - {corpus_id})
    before = [{**copy.deepcopy(q), "corpus_id": corpus_id} for q in before]
    after = readl(args.after)

    rows = {"Avant": score(before, preds), "Après": score(after, preds)}
    changed = changed_qids(before, after)

    args.out.mkdir(parents=True, exist_ok=True)
    report = {"predictions": str(args.predictions), "corpus_id": corpus_id,
              "before": str(args.before), "after": str(args.after),
              "before_corpus_id_replaced": relabeled, "changed_qids": changed, "metrics": rows}
    (args.out / "avant_apres.json").write_text(json.dumps(report, indent=2, ensure_ascii=False),
                                               encoding="utf-8")
    md = [
        "# Avant / après correction des preuves acceptées",
        "",
        (f"Mêmes prédictions (`{args.predictions}`), corpus `{corpus_id}`. Le modèle n'est pas relancé : "
         "**c'est une correction des preuves acceptées, pas une amélioration du modèle.**"),
        "",
        table(rows),
        "",
        f"Questions dont les pages acceptées changent : {', '.join(changed) or 'aucune'}.",
        "",
        "- **Hit@k / MRR@10** : une page acceptée suffit (pages alternatives).",
        ("- **recall@k (M4)** : définition actuelle de l'évaluateur, part des pages gold trouvées "
         "(toutes nécessaires). Avec deux pages alternatives, une question réussie au rang 1 vaut 0,5."),
    ]
    if relabeled:
        md += ["", (f"Les gold_pages « avant » sont liées à {', '.join(relabeled)} ; elles sont évaluées "
                    f"telles quelles sur `{corpus_id}`.")]
    (args.out / "avant_apres.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(table(rows))


if __name__ == "__main__":
    main()
