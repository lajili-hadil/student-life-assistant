"""Strict page-level evaluation. Missing output is an error, never a good refusal.

python -X utf8 scripts/membre4/evaluate.py --questions data/evaluation/dev/questions_dev.jsonl \
    --predictions predictions.jsonl --out report.json --allow-provisional
"""

from __future__ import annotations

import argparse
import json
import math
from collections import defaultdict
from pathlib import Path
from statistics import mean


def readl(path):
    return [
        json.loads(x)
        for x in Path(path).read_text(encoding="utf-8-sig").splitlines()
        if x.strip()
    ]


def page_key(x):
    doc = x.get("doc_id", x.get("source_id"))
    page = x.get("page")
    if not isinstance(doc, str) or not doc or type(page) is not int or page < 1:
        raise ValueError("Invalid page locator")
    return doc, page


def unique_ranking(results):
    # Rank is the original chunk rank. Repeated chunks from one page gain no extra credit.
    seen = set()
    out = []
    for rank, item in enumerate(results, 1):
        key = page_key(item)
        if key not in seen:
            out.append((rank, key))
            seen.add(key)
    return out


def safe_div(a, b):
    return a / b if b else None


def retrieval_metrics(results, gold):
    gold = {page_key(g) for g in gold}
    if not gold:
        raise ValueError("Answerable questions require nonempty gold_pages")
    ranking = unique_ranking(results)
    relevant = [rank for rank, key in ranking if key in gold]
    out = {
        f"recall@{k}": sum(rank <= k for rank in relevant) / len(gold)
        for k in [1, 3, 5]
    }
    # Any accepted page is enough for a hit; page recall retains its original meaning.
    out.update({f"hit@{k}": float(any(rank <= k for rank in relevant)) for k in [1, 3, 5]})
    out["mrr@10"] = 1 / min(relevant) if relevant and min(relevant) <= 10 else 0.0
    dcg = sum(1 / math.log2(rank + 1) for rank in relevant if rank <= 5)
    ideal = sum(1 / math.log2(rank + 1) for rank in range(1, min(5, len(gold)) + 1))
    out["ndcg@5"] = dcg / ideal
    return out


def p95(values):
    return sorted(values)[max(0, math.ceil(0.95 * len(values)) - 1)] if values else None


def validate_question(q):
    if q.get("language") not in {"fr", "en", "ar"} or not q.get("question", "").strip():
        raise ValueError("Invalid question or language")
    if type(q.get("answerable")) is not bool:
        raise ValueError("answerable must be a bool")
    gold = q.get("gold_pages")
    if not isinstance(gold, list):
        raise TypeError("gold_pages must be a list")
    if q["answerable"]:
        if not gold or not q.get("reference_answer"):
            raise ValueError("Positive question requires gold and reference")
    elif gold or q.get("reference_answer") not in {None, ""}:
        raise ValueError("Refusal must have [] gold_pages and null reference_answer")
    for g in gold:
        page_key(g)


def evaluate(questions, predictions, allow_provisional=False):
    if not questions:
        raise ValueError("Question set is empty; no final test has been written")
    ids = [q.get("qid") for q in questions]
    pids = [p.get("qid") for p in predictions]
    if (
        any(not isinstance(x, str) or not x for x in ids + pids)
        or len(ids) != len(set(ids))
        or len(pids) != len(set(pids))
    ):
        raise ValueError("Missing or duplicate qid")
    if len({q.get("corpus_id") for q in questions}) != 1:
        raise ValueError("Mixed corpus snapshots in one evaluation")
    if set(ids) != set(pids):
        raise ValueError(
            f"Prediction coverage mismatch; missing={sorted(set(ids) - set(pids))}, extra={sorted(set(pids) - set(ids))}"
        )
    by_id = {p["qid"]: p for p in predictions}
    groups = defaultdict(list)
    warning = []
    for q in questions:
        validate_question(q)
        reviewed = q.get("human_review_status") == "approved"
        if not reviewed and not allow_provisional:
            raise ValueError(
                "Unapproved annotations: use --allow-provisional only for development diagnostics"
            )
        if not reviewed:
            warning.append(q["qid"])
        pred = by_id[q["qid"]]
        if pred.get("corpus_id") != q.get("corpus_id") or not q.get("corpus_id"):
            raise ValueError("Prediction/question corpus mismatch")
        results = pred.get("results")
        if not isinstance(results, list):
            raise TypeError("results must be an explicit list (can be empty)")
        for item in results:
            page_key(item)
        if "refused" in pred and type(pred["refused"]) is not bool:
            raise ValueError("refused must be a bool")
        if "latency_ms" in pred and (
            type(pred["latency_ms"]) not in {float, int}
            or pred["latency_ms"] < 0
            or not math.isfinite(pred["latency_ms"])
        ):
            raise ValueError("Invalid latency")
        row = {
            "qid": q["qid"],
            "answerable": q["answerable"],
            "refused": pred.get("refused"),
            "latency_ms": pred.get("latency_ms"),
            "retrieval": retrieval_metrics(results, q["gold_pages"])
            if q["answerable"]
            else None,
        }
        row["citation_gold_hits"] = row["citation_count"] = 0
        if "sources" in pred:
            if not isinstance(pred["sources"], list):
                raise ValueError("sources must be a list")
            actual = [page_key(x) for x in pred["sources"]]
            if q["answerable"]:
                gold = {page_key(x) for x in q["gold_pages"]}
                row["citation_count"] = len(actual)
                row["citation_gold_hits"] = sum(x in gold for x in actual)
        for group in ["all", q["language"]]:
            groups[group].append(row)
    summary = {}
    for lang, rows in groups.items():
        positive = [r for r in rows if r["retrieval"] is not None]
        refused_rows = [r for r in rows if r["refused"] is not None]
        tp = sum(r["refused"] and not r["answerable"] for r in refused_rows)
        fp = sum(r["refused"] and r["answerable"] for r in refused_rows)
        fn = sum(not r["refused"] and not r["answerable"] for r in refused_rows)
        tn = sum(not r["refused"] and r["answerable"] for r in refused_rows)
        lat = [r["latency_ms"] for r in rows if r["latency_ms"] is not None]
        metrics = (
            {
                name: mean(r["retrieval"][name] for r in positive)
                for name in positive[0]["retrieval"]
            }
            if positive
            else None
        )
        summary[lang] = {
            "n": len(rows),
            "n_answerable": len(positive),
            "retrieval": metrics,
            "refusal": {
                "n_observed": len(refused_rows),
                "tp": tp,
                "fp": fp,
                "fn": fn,
                "tn": tn,
                "precision": safe_div(tp, tp + fp),
                "recall": safe_div(tp, tp + fn),
                "f1": safe_div(2 * tp, 2 * tp + fp + fn),
            }
            if refused_rows
            else None,
            "latency": {
                "n": len(lat),
                "mean_ms": mean(lat) if lat else None,
                "p95_ms": p95(lat),
            },
            "citation_gold_page_precision": safe_div(
                sum(r["citation_gold_hits"] for r in rows),
                sum(r["citation_count"] for r in rows),
            ),
        }
    return {
        "kind": "provisional_development_diagnostic"
        if warning
        else "reviewed_dataset_evaluation",
        "corpus_id": questions[0]["corpus_id"],
        "splits": sorted({q.get("split", "unspecified") for q in questions}),
        "unapproved_qids": warning,
        "metrics": summary,
        "limitations": [
            "Citation metric measures matching gold pages, not semantic support of every claim.",
            "No faithfulness score without separate claim-level judge outputs and human audit.",
            "XLSX sheet ordinals are not original PDF pages; use source_locator when displaying citations.",
        ],
        "per_question": groups["all"],
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--questions", required=True)
    ap.add_argument("--predictions", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--allow-provisional", action="store_true")
    a = ap.parse_args()
    result = evaluate(readl(a.questions), readl(a.predictions), a.allow_provisional)
    path = Path(a.out)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {"kind": result["kind"], "metrics": result["metrics"]},
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
