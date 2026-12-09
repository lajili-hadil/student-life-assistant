"""Separate conversational DEV ablation; no generation, training or refusal-threshold fitting."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from src.common.schemas import Turn
from src.evaluation.m4_eval import evaluate, readl
from src.generation.query_rewrite import rewrite_query
from src.ingestion.chunking import build_chunks
from src.ingestion.loader import load_corpus
from src.retrieval.retriever import BM25Retriever, DenseRetriever, to_m4_prediction


def run(questions, retriever, corpus_id, allow_provisional=False):
    if not questions:
        raise ValueError("Empty conversational set")
    if any(q["corpus_id"] != corpus_id for q in questions):
        raise ValueError("Conversation/corpus mismatch; use the declared core snapshot")
    pending = any(q.get("human_review_status") != "approved" or q.get("approved_for_evaluation") is not True for q in questions)
    if not allow_provisional and pending:
        raise ValueError("Human review pending; --allow-provisional required for a DEV diagnostic")
    reports = {}
    query_audit = []
    for mode in ["raw", "rewritten"]:
        predictions = []
        for q in questions:
            effective = q["question"]
            if mode == "rewritten":
                effective = rewrite_query(effective, [Turn.model_validate(turn) for turn in q["history"]])
                query_audit.append({"qid": q["qid"], "case_kind": q["case_kind"], "raw_query": q["question"],
                                    "effective_query": effective, "changed": effective != q["question"],
                                    "should_use_history": q["should_use_history"]})
            passages = retriever.retrieve(effective, q["language"], 20)
            predictions.append(to_m4_prediction(q["qid"], corpus_id, passages))
        groups = {"all": questions, "followups": [q for q in questions if q["should_use_history"]],
                  "independent_controls": [q for q in questions if not q["should_use_history"]]}
        reports[mode] = {}
        for group, rows in groups.items():
            if rows:
                ids = {q["qid"] for q in rows}
                reports[mode][group] = evaluate(rows, [p for p in predictions if p["qid"] in ids], allow_provisional)
    return {"kind": "provisional_conversational_DEV_diagnostic" if pending else "reviewed_conversational_DEV_diagnostic",
            "reports": reports, "query_audit": query_audit,
            "independent_queries_modified": sum(q["changed"] and not q["should_use_history"] for q in query_audit),
            "limitations": ["Not final-test results; cases intentionally overlap existing core DEV intents.",
                            "Retrieval-only ablation: no response faithfulness or refusal quality is measured.",
                            "Three provisional refusals are excluded from positive retrieval metrics.",
                            "Paired languages represent six scenarios, not 18 independent intentions."]}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data", type=Path, default=Path("data"))
    p.add_argument("--questions", type=Path, default=Path("data/evaluation/conversation/dev_followup_v1/conversations_18_A_RELIRE.jsonl"))
    p.add_argument("--model", default="bm25")
    p.add_argument("--allow-provisional", action="store_true")
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    rows = readl(args.questions)
    # Fail before downloading/loading a model when the review gate is closed.
    if not args.allow_provisional and any(q.get("human_review_status") != "approved" or q.get("approved_for_evaluation") is not True for q in rows):
        p.error("Human review pending: use --allow-provisional only for a DEV diagnostic")
    corpus = load_corpus(args.data, snapshot="core")
    chunks = build_chunks(corpus.pages, 300, 50)
    if args.model == "bm25":
        retriever = BM25Retriever(chunks)
    else:
        from src.retrieval.embedders import load_embedder

        retriever = DenseRetriever(load_embedder(args.model), chunks)
    result = run(rows, retriever, corpus.corpus_id, args.allow_provisional)
    result["config"] = {"model": args.model, "snapshot": "core", "corpus_id": corpus.corpus_id,
                        "chunk_size": 300, "overlap": 50, "k": 20}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({"kind": result["kind"], "independent_queries_modified": result["independent_queries_modified"]}))


if __name__ == "__main__":
    main()
