"""Scores du reranker pour des questions courtes, pour choisir le score minimal d'un document proposé en clarification.

Usage (même environnement que l'API en mode CPU réel) :
    python -m scripts.clarification_scores --env-file .env.demo-cpu
Écrit docs/results/clarification/scores_questions_courtes.csv et affiche un résumé par question.
"""

from __future__ import annotations

import argparse
import csv
import os
from pathlib import Path

QUESTIONS = [
    ("fr", "plan d'étude"), ("fr", "paiement"), ("fr", "frais de scolarité"), ("fr", "emploi du temps"),
    ("fr", "stage"), ("fr", "absence"), ("fr", "rattrapage"), ("fr", "bourse"), ("fr", "clubs"),
    ("fr", "PFE"), ("fr", "parking"), ("fr", "cantine"), ("fr", "wifi"), ("fr", "transport"),
    ("en", "study plan"), ("en", "payment"), ("en", "internship"), ("en", "absences"), ("en", "parking"),
    ("ar", "خطة الدراسة"), ("ar", "الدفع"), ("ar", "التربص"), ("ar", "الغيابات"), ("ar", "موقف السيارات"),
]


def load_env(path: str) -> None:
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip())


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--env-file", default=".env.demo-cpu")
    parser.add_argument("--out", default="docs/results/clarification/scores_questions_courtes.csv")
    args = parser.parse_args()
    load_env(args.env_file)

    from src.generation.citations import title_for
    from src.pipeline import build_pipeline

    pipeline = build_pipeline()
    reranker = pipeline.reranker
    rows = []
    for language, query in QUESTIONS:
        passages = pipeline.retriever.retrieve(query, language, pipeline.k_retrieve)
        if hasattr(reranker, "set_language"):
            reranker.set_language(language)
        passages = reranker.rerank(query, passages, pipeline.k_rerank)
        threshold = (getattr(reranker, "thresholds", None) or {}).get(getattr(reranker, "last_lang", language),
                                                                    getattr(reranker, "threshold", 0.0))
        print(f"\n[{language}] {query}  (seuil {threshold:.4f})")
        for rank, p in enumerate(passages, start=1):
            title = title_for(p)
            print(f"  {rank}. {p.score:.4f}  {p.chunk.doc_id} p{p.chunk.page}  {title}")
            rows.append({"language": language, "query": query, "threshold": round(threshold, 4), "rank": rank,
                         "score": round(p.score, 4), "ratio": round(p.score / threshold, 3) if threshold else "",
                         "doc_id": p.chunk.doc_id, "page": p.chunk.page, "title": title})
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(f"\n{len(rows)} lignes -> {out}")


if __name__ == "__main__":
    main()
