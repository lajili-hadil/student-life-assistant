"""Pré-tri de la banque de questions candidates par la recherche du membre 1.

But : aider le membre 4 à annoter. Pour chaque question de la banque (1 200 questions du
4 décembre), la recherche bge-m3 propose les passages du corpus les plus proches. Ces
propositions ne sont PAS une vérité terrain : une personne doit lire le passage et décider.

Exemples :
    # test rapide, sans téléchargement
    python -m scripts.scan_question_bank --model hashing-test --limit 30

    # vraie analyse (Colab, GPU conseillé)
    python -m scripts.scan_question_bank --model bge-m3

Sorties dans --out (défaut docs/results/question_bank_scan) :
    scan.jsonl          top-k passages par question (doc, page, titre, score)
    scan_a_relire.csv   une ligne par question, avec la page proposée et un extrait, pour l'annotation
    resume.md           répartition des scores, documents les plus retrouvés, cohérence entre langues
    config.json         modèle, corpus, paramètres

Le score de recherche ne décide pas si une question a une réponse : sur DEV, les scores des
questions sans réponse recouvrent ceux des questions avec réponse. Les tranches de score
servent seulement à ordonner la relecture.
"""

from __future__ import annotations

import argparse
import csv
import json
import statistics
from collections import Counter, defaultdict
from pathlib import Path

from src.ingestion.chunking import build_chunks
from src.ingestion.loader import load_corpus
from src.retrieval.embedders import load_embedder
from src.retrieval.retriever import DenseRetriever

DEFAULT_BANK = Path("data/question_bank/esprim_web_2026-12-04/questions_candidates.jsonl")
EXCERPT = 300


def load_bank(path: Path, limit: int | None = None) -> list[dict]:
    rows = []
    with open(path, encoding="utf-8-sig") as f:
        for line in f:
            if line.strip():
                rows.append(json.loads(line))
    return rows[:limit] if limit else rows


def load_partitions(pack: Path) -> dict[str, str]:
    """doc_id -> nom de partition (train, validation, test_reserved, …) ; vide si absent."""
    path = pack / "evaluation" / "split_manifest.json"
    if not path.exists():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    return {doc: name for name, docs in data.items() if isinstance(docs, list) for doc in docs}


def score_band(score: float, high: float, low: float) -> str:
    """Tranche pour ordonner la relecture, pas une décision de réponse."""
    if score >= high:
        return "haut"
    if score < low:
        return "bas"
    return "moyen"


def scan(questions: list[dict], retriever, k: int, partitions: dict[str, str],
         high: float, low: float) -> list[dict]:
    out = []
    for q in questions:
        passages = retriever.retrieve(q["question"], q.get("language"), k=k)
        results = [{
            "chunk_id": p.chunk.chunk_id,
            "doc_id": p.chunk.doc_id,
            "page": p.chunk.page,
            "title": p.chunk.title or "",
            "score": round(float(p.score), 4),
            "partition": partitions.get(p.chunk.doc_id, "inconnue"),
            "text": p.chunk.text,
        } for p in passages]
        top = results[0] if results else None
        out.append({
            "qid": q["qid"],
            "language": q.get("language"),
            "category": q.get("category"),
            "intent": q.get("intent"),
            "sub_intent": q.get("sub_intent"),
            "question": q["question"],
            "expected_information": q.get("expected_information"),
            "submitted_answerability": q.get("submitted_answerability") or [],
            "top_score": top["score"] if top else None,
            "band": score_band(top["score"], high, low) if top else "bas",
            "results": results,
        })
    return out


def cross_language_agreement(rows: list[dict]) -> dict:
    """Pour chaque intention posée en plusieurs langues : le document le plus souvent classé
    premier est-il le même dans chaque langue ? (Les sous-intentions sont presque toutes propres
    à une seule langue dans cette banque : le regroupement se fait sur `intent`.)"""
    groups: dict[str, dict[str, Counter]] = defaultdict(lambda: defaultdict(Counter))
    for r in rows:
        if not r["results"] or not r["intent"]:
            continue
        groups[r["intent"]][r["language"]][r["results"][0]["doc_id"]] += 1
    multi = {g: langs for g, langs in groups.items() if len(langs) >= 2}
    agree = 0
    by_pair: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for langs in multi.values():
        majority = {lang: c.most_common(1)[0][0] for lang, c in langs.items()}
        if len(set(majority.values())) == 1:
            agree += 1
        names = sorted(majority)
        for i, a in enumerate(names):
            for b in names[i + 1:]:
                cell = by_pair[f"{a}-{b}"]
                cell[0] += majority[a] == majority[b]
                cell[1] += 1
    return {"groups_multilang": len(multi), "groups_same_top1_doc": agree,
            "pairs": {p: {"same": s, "total": t} for p, (s, t) in sorted(by_pair.items())}}


def write_csv(rows: list[dict], path: Path) -> None:
    cols = ["qid", "language", "category", "intent", "sub_intent", "question",
            "expected_information", "submitted_answerability", "band", "top_score",
            "top1_doc", "top1_page", "top1_title", "top1_partition", "top1_extrait",
            "top2", "top3", "decision_annotateur", "gold_page_annotateur", "commentaire"]
    order = {"haut": 0, "moyen": 1, "bas": 2}
    rows = sorted(rows, key=lambda r: (r["category"] or "", r["intent"] or "", r["sub_intent"] or "",
                                       order[r["band"]], r["language"] or ""))
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for r in rows:
            res = r["results"]
            t1 = res[0] if res else {}
            other = [f"{x['doc_id']} p{x['page']} ({x['score']:.2f})" for x in res[1:3]]
            w.writerow([
                r["qid"], r["language"], r["category"], r["intent"], r["sub_intent"], r["question"],
                r["expected_information"], "; ".join(r["submitted_answerability"]), r["band"],
                r["top_score"], t1.get("doc_id"), t1.get("page"), t1.get("title"),
                t1.get("partition"), " ".join((t1.get("text") or "").split())[:EXCERPT],
                other[0] if other else "", other[1] if len(other) > 1 else "", "", "", "",
            ])


def summary(rows: list[dict], agreement: dict, cfg: dict) -> str:
    lines = [
        "# Pré-tri de la banque de questions par la recherche (membre 1)",
        "",
        (f"Modèle : {cfg['model']} ; corpus : {cfg['corpus_id']} ({cfg['n_chunks']} passages) ; "
         f"{len(rows)} questions ; tranches : haut ≥ {cfg['high']}, bas < {cfg['low']}."),
        "",
        ("**Ces résultats ne sont pas une vérité terrain.** La page proposée doit être lue par une "
         "personne avant toute annotation. Le score ne décide pas si une question a une réponse."),
        "",
        "## Score du premier passage selon l'étiquette fournie",
        "",
        "| Étiquette fournie | Questions | Score médian | Tranche haute | Tranche basse |",
        "|---|---:|---:|---:|---:|",
    ]
    by_label: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        for lab in r["submitted_answerability"] or ["(aucune)"]:
            by_label[lab].append(r)
    for lab, rs in sorted(by_label.items()):
        scores = [r["top_score"] for r in rs if r["top_score"] is not None]
        lines.append(f"| {lab} | {len(rs)} | {statistics.median(scores):.3f} | "
                     f"{sum(r['band'] == 'haut' for r in rs)} | {sum(r['band'] == 'bas' for r in rs)} |")
    lines += ["", "Les étiquettes viennent du fichier d'origine et ne sont pas vérifiées.", "",
              "## Par langue", "", "| Langue | Questions | Score médian | Tranche haute | Tranche basse |",
              "|---|---:|---:|---:|---:|"]
    by_lang: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        by_lang[r["language"]].append(r)
    for lang, rs in sorted(by_lang.items()):
        scores = [r["top_score"] for r in rs]
        lines.append(f"| {lang} | {len(rs)} | {statistics.median(scores):.3f} | "
                     f"{sum(r['band'] == 'haut' for r in rs)} | {sum(r['band'] == 'bas' for r in rs)} |")
    docs = Counter((r["results"][0]["doc_id"], r["results"][0]["title"], r["results"][0]["partition"])
                   for r in rows if r["results"])
    lines += ["", "## Documents proposés en premier", "", "| Document | Titre | Partition | Questions |",
              "|---|---|---|---:|"]
    for (doc, title, part), n in docs.most_common():
        lines.append(f"| {doc} | {title} | {part} | {n} |")
    reserved = sum(1 for r in rows if r["results"] and r["results"][0]["partition"] == "test_reserved")
    lines += ["", (f"{reserved} questions ont en premier un document réservé au test : "
                   "elles ne doivent pas devenir des paires d'entraînement."), ""]
    cats: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        cats[r["category"] or "(sans catégorie)"].append(r)
    lines += ["## Par catégorie (du plus mal couvert au mieux couvert)", "",
              "| Catégorie | Questions | Score médian | Tranche basse | Document le plus proposé |",
              "|---|---:|---:|---:|---|"]
    for cat, rs in sorted(cats.items(), key=lambda kv: statistics.median(r["top_score"] for r in kv[1])):
        med = statistics.median(r["top_score"] for r in rs)
        top_doc = Counter(r["results"][0]["doc_id"] for r in rs if r["results"]).most_common(1)[0][0]
        lines.append(f"| {cat} | {len(rs)} | {med:.3f} | {sum(r['band'] == 'bas' for r in rs)} | {top_doc} |")
    a = agreement
    lines += ["", "## Cohérence entre langues", "",
              (f"Intentions posées dans au moins deux langues : {a['groups_multilang']}. Même document "
               f"majoritaire en premier dans toutes les langues : {a['groups_same_top1_doc']}."), "",
              "| Paire de langues | Même document | Total |", "|---|---:|---:|"]
    for pair, v in a["pairs"].items():
        lines.append(f"| {pair} | {v['same']} | {v['total']} |")
    lines += ["", ("Une intention dont le document majoritaire change selon la langue est un cas à "
                   "examiner pour la recherche interlingue (ou une intention trop large)."), ""]
    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pack", type=Path, default=Path("data"))
    ap.add_argument("--bank", type=Path, default=DEFAULT_BANK)
    ap.add_argument("--snapshot", default="review")
    ap.add_argument("--model", default="bge-m3")
    ap.add_argument("--chunk-size", type=int, default=300)
    ap.add_argument("--overlap", type=int, default=50)
    ap.add_argument("--k", type=int, default=5)
    ap.add_argument("--high", type=float, default=0.60, help="score à partir duquel la tranche est haute")
    ap.add_argument("--low", type=float, default=0.45, help="score sous lequel la tranche est basse")
    ap.add_argument("--limit", type=int, default=None, help="nombre de questions (test rapide)")
    ap.add_argument("--device", default=None)
    ap.add_argument("--out", type=Path, default=Path("docs/results/question_bank_scan"))
    args = ap.parse_args()

    questions = load_bank(args.bank, args.limit)
    corpus = load_corpus(args.pack, snapshot=args.snapshot)
    chunks = build_chunks(corpus.pages, args.chunk_size, args.overlap)
    retriever = DenseRetriever(load_embedder(args.model, device=args.device), chunks, use_context=True)
    rows = scan(questions, retriever, args.k, load_partitions(args.pack), args.high, args.low)
    agreement = cross_language_agreement(rows)

    cfg = {"model": args.model, "snapshot": args.snapshot, "corpus_id": corpus.corpus_id,
           "n_chunks": len(chunks), "chunk_size": args.chunk_size, "overlap": args.overlap,
           "k": args.k, "high": args.high, "low": args.low, "bank": str(args.bank),
           "n_questions": len(rows)}
    args.out.mkdir(parents=True, exist_ok=True)
    with open(args.out / "scan.jsonl", "w", encoding="utf-8") as f:
        f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
    write_csv(rows, args.out / "scan_a_relire.csv")
    (args.out / "resume.md").write_text(summary(rows, agreement, cfg), encoding="utf-8")
    (args.out / "config.json").write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"{len(rows)} questions analysées -> {args.out}")
    print("Tranches : " + ", ".join(f"{b} {sum(r['band'] == b for r in rows)}" for b in ("haut", "moyen", "bas")))


if __name__ == "__main__":
    main()
