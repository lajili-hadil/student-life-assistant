"""Diagnostic on DEV only. No reranking, refusal, generation or final test results."""

import json, platform, sys, time
from pathlib import Path
from build_data import ROOT, DATA, dump, jsonl, readl
from evaluate import evaluate

sys.path.insert(
    0,
    str(
        ROOT
        if (ROOT / "src").is_dir()
        else ROOT / "repo_review/student-life-assistant-main"
    ),
)
from src.ingestion.loader import load_pages
from src.ingestion.chunking import build_chunks
from src.retrieval.bm25 import BM25


def main():
    pages = load_pages(DATA)
    chunks = build_chunks(pages, chunk_size=300, overlap=50)
    model = BM25([c.text for c in chunks])
    pred = []
    questions = readl(DATA / "evaluation/dev/questions_dev.jsonl")
    for q in questions:
        start = time.perf_counter()
        scores = model.scores(q["question"])
        ranked = sorted(zip(chunks, scores), key=lambda x: (-x[1], x[0].chunk_id))[:10]
        elapsed = (time.perf_counter() - start) * 1000
        pred.append(
            {
                "qid": q["qid"],
                "corpus_id": q["corpus_id"],
                "results": [
                    {
                        "doc_id": c.doc_id,
                        "page": c.page,
                        "chunk_id": c.chunk_id,
                        "score": score,
                    }
                    for c, score in ranked
                ],
                "latency_ms": elapsed,
                "latency_scope": "lexical_retrieval_only",
            }
        )
    jsonl(DATA / "evaluation/results/bm25_dev_predictions.jsonl", pred)
    report = evaluate(questions, pred, allow_provisional=True)
    report["experiment"] = {
        "model": "local minimal BM25, k1=1.5, b=0.75",
        "chunk_size_words": 300,
        "overlap_words": 50,
        "source_docs": ["DOC002", "DOC003"],
        "n_pages": len(pages),
        "n_chunks": len(chunks),
        "python": platform.python_version(),
        "platform": platform.platform(),
        "latency_scope": "CPU lexical retrieval only, not full-pipeline p95",
        "git_commit": "cb5d5464f7a4c426a0046546d481d6dee608ecf3",
        "code_provenance": "develop inspected on 2026-11-23; M1 ingestion/BM25 code unchanged",
        "refusal": "not measured",
        "generation": "not measured",
        "scientific_status": "DEV diagnostic, labels AI-assisted and not human-approved",
    }
    zero = [p["qid"] for p in pred if not p["results"] or p["results"][0]["score"] == 0]
    report["experiment"]["zero_top_score_qids"] = zero
    report["limitations"].append(
        "Zero lexical scores are ties broken by chunk_id. Apparent high recall on six pages, especially Arabic, is not evidence of meaningful cross-language retrieval."
    )
    dump(DATA / "evaluation/results/bm25_dev_report.json", report)
    by_id = {p["qid"]: p for p in pred}
    errors = []
    for q in questions:
        if not q["answerable"]:
            continue
        p = by_id[q["qid"]]
        gold = {(g["doc_id"], g["page"]) for g in q["gold_pages"]}
        if (
            not p["results"]
            or (p["results"][0]["doc_id"], p["results"][0]["page"]) not in gold
        ):
            errors.append(
                {
                    "qid": q["qid"],
                    "language": q["language"],
                    "question": q["question"],
                    "gold_pages": q["gold_pages"],
                    "top1": p["results"][0] if p["results"] else None,
                    "category": "all_lexical_scores_zero"
                    if q["qid"] in zero
                    else "wrong_page_at_rank1",
                    "human_semantic_analysis": "pending",
                }
            )
    jsonl(DATA / "evaluation/results/bm25_dev_top1_errors.jsonl", errors)
    text = [
        "# Analyse des erreurs du diagnostic DEV",
        "",
        f"{len(errors)} des 18 questions positives n’ont pas une page attendue au rang 1. Il s’agit de recherche lexicale uniquement, pas de réponses générées.",
        "",
        f"Questions avec meilleur score nul : {', '.join(zero)}. Les cinq questions arabes ont des scores lexicaux nuls : leur classement découle du départage déterministe des égalités. Le Recall@5 élevé sur six pages ne prouve donc pas une compréhension de l’arabe.",
        "",
        "Les cas individuels sont dans bm25_dev_top1_errors.jsonl. L’analyse sémantique humaine, les embeddings, le reranker, le refus et la génération restent à mesurer. Ce diagnostic ne doit pas être cité comme résultat du test final.",
    ]
    (DATA / "evaluation/results/analyse_erreurs_DEV.md").write_text(
        "\n".join(text) + "\n", encoding="utf-8"
    )
    print(json.dumps(report["metrics"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
