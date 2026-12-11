"""Ablation M1 de la reformulation des questions de suivi (décision 0003), sur le jeu DEV de M4.

Trois requêtes par cas, mêmes passages et même modèle :
- brute : la question telle qu'elle est posée ;
- reformulée : `rewrite_query` de M3 avec l'historique (ce que ferait le pipeline) ;
- référence : `reference_standalone_query` écrite par M4 (borne haute d'une bonne reformulation).

Le jeu est en revue humaine (pending) : les résultats sont un diagnostic DEV, pas un résultat validé.
Recherche seule : ni génération, ni refus, ni seuil. Les 3 cas sans réponse sont exclus des métriques.

    python -m scripts.m1_followup_ablation --model bm25
    python -m scripts.m1_followup_ablation --model bge-m3 --snapshot review   # GPU conseillé
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from src.common.schemas import Turn
from src.evaluation.m4_eval import evaluate, readl, unique_ranking
from src.generation.query_rewrite import rewrite_query
from src.ingestion.chunking import build_chunks
from src.ingestion.loader import load_corpus
from src.retrieval.retriever import BM25Retriever, DenseRetriever, to_m4_prediction

DEFAULT_QUESTIONS = Path("data/evaluation/conversation/dev_followup_v1/conversations_18_A_RELIRE.jsonl")
MODES = ("brute", "reformulee", "reference")


def query_for(q: dict, mode: str) -> str:
    if mode == "brute":
        return q["question"]
    if mode == "reformulee":
        return rewrite_query(q["question"], [Turn.model_validate(t) for t in q["history"]])
    return q["reference_standalone_query"]


def first_gold_rank(q: dict, results: list[dict]) -> int | None:
    gold = {(g["doc_id"], g["page"]) for g in q["gold_pages"]}
    ranks = [rank for rank, key in unique_ranking(results) if key in gold]
    return min(ranks) if ranks else None


def run(questions: list[dict], retriever, corpus_id: str, k: int = 20) -> dict:
    # Les cas sont liés au corpus core ; les pages gold (DOC002/DOC003) existent à l'identique dans review.
    questions = [{**q, "corpus_id": corpus_id} for q in questions]
    groups = {
        "suivis": [q for q in questions if q["should_use_history"]],
        "controles_independants": [q for q in questions if not q["should_use_history"]],
    }
    out: dict = {"metriques": {}, "par_question": []}
    preds = {}
    for mode in MODES:
        preds[mode] = [to_m4_prediction(q["qid"], corpus_id, retriever.retrieve(query_for(q, mode), q["language"], k))
                       for q in questions]
        out["metriques"][mode] = {}
        for name, rows in groups.items():
            ids = {q["qid"] for q in rows}
            m = evaluate(rows, [p for p in preds[mode] if p["qid"] in ids], allow_provisional=True)["metrics"]
            out["metriques"][mode][name] = {
                lang: {"n_avec_reponse": v["n_answerable"],
                       **{key: v["retrieval"][key] for key in ("hit@1", "hit@3", "mrr@10")}}
                for lang, v in m.items()
            }
    by_mode = {mode: {p["qid"]: p for p in preds[mode]} for mode in MODES}
    for q in questions:
        row = {"qid": q["qid"], "type": q["case_kind"], "avec_reponse": q["answerable"],
               "requete_reformulee_modifiee": query_for(q, "reformulee") != q["question"]}
        for mode in MODES:
            res = by_mode[mode][q["qid"]]["results"]
            row[f"rang_{mode}"] = first_gold_rank(q, res) if q["answerable"] else None
            row[f"top1_{mode}"] = f"{res[0]['doc_id']} p{res[0]['page']}" if res else None
        out["par_question"].append(row)
    return out


def table(report: dict) -> str:
    lines = ["| Groupe | Requête | Hit@1 | Hit@3 | MRR@10 | n |", "|---|---|---:|---:|---:|---:|"]
    for name in ("suivis", "controles_independants"):
        for mode in MODES:
            m = report["metriques"][mode][name]["all"]
            lines.append(f"| {name} | {mode} | {m['hit@1']:.3f} | {m['hit@3']:.3f} | {m['mrr@10']:.3f} "
                         f"| {m['n_avec_reponse']} |")
    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", type=Path, default=Path("data"))
    ap.add_argument("--questions", type=Path, default=DEFAULT_QUESTIONS)
    ap.add_argument("--model", default="bm25")
    ap.add_argument("--snapshot", default="core", choices=["core", "review"])
    ap.add_argument("--out", type=Path, default=Path("docs/results/followup_ablation"))
    args = ap.parse_args()

    corpus = load_corpus(args.data, snapshot=args.snapshot)
    chunks = build_chunks(corpus.pages, 300, 50)
    if args.model == "bm25":
        retriever = BM25Retriever(chunks)
    else:
        from src.retrieval.embedders import load_embedder

        retriever = DenseRetriever(load_embedder(args.model), chunks)
    report = run(readl(args.questions), retriever, corpus.corpus_id)
    report["config"] = {"model": args.model, "snapshot": args.snapshot, "corpus_id": corpus.corpus_id,
                        "n_passages": len(chunks), "chunk_size": 300, "overlap": 50, "k": 20,
                        "statut": "diagnostic DEV provisoire (jeu en revue humaine)"}
    name = f"{args.model}_{args.snapshot}"
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / f"{name}.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                                           encoding="utf-8", newline="\n")
    md = table(report)
    (args.out / f"{name}.md").write_text(f"# Ablation reformulation — {name}\n\n{md}\n", encoding="utf-8", newline="\n")
    print(md)


if __name__ == "__main__":
    main()
