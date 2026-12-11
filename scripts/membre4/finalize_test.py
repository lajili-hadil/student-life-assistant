"""Release the human test only after completion and independent review of all 90 rows."""

import argparse, csv, json, re
from collections import Counter
from pathlib import Path
from build_data import DATA, dump, jsonl, readl
from evaluate import validate_question


def norm(x):
    return re.sub(r"\s+", " ", x).strip().casefold()


def release(input_file, output_file):
    with Path(input_file).open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    if len(rows) != 90 or Counter(x["language"] for x in rows) != {
        "fr": 30,
        "en": 30,
        "ar": 30,
    }:
        raise ValueError("90 rows and 30 per language required")
    pages = {(p["doc_id"], p["page"]): p for p in readl(DATA / "corpus/pages.jsonl")}
    split = json.loads(
        (DATA / "evaluation/split_manifest.json").read_text(encoding="utf-8")
    )
    snapshot = json.loads(
        (DATA / "corpus/corpus_snapshot.json").read_text(encoding="utf-8")
    )
    known = (
        readl(DATA / "evaluation/dev/questions_dev.jsonl")
        + readl(DATA / "evaluation/calibration/v2/calibration_a_revalider.jsonl")
        + readl(DATA / "training/train_synthetic_DRAFT.jsonl")
        + readl(DATA / "training/validation_synthetic_DRAFT.jsonl")
    )
    known_questions = {norm(x["question"]) for x in known}
    known_intents = {x["intent_group"] for x in known}
    out = []
    for row in rows:
        qid = row["qid"]
        if row.get("human_review_status") != "approved":
            raise ValueError(qid + ": human approval required")
        if row.get("origin") != "human":
            raise ValueError(qid + ": human origin required by the specification")
        if (
            not row.get("author", "").strip()
            or not row.get("reviewer", "").strip()
            or row["author"].strip() == row["reviewer"].strip()
        ):
            raise ValueError(qid + ": author and independent reviewer required")
        if row.get("answerable", "").lower() not in {"true", "false"}:
            raise ValueError(qid + ": explicit true/false required")
        if not row.get("annotation_reason", "").strip():
            raise ValueError(
                qid
                + ": annotation reason required, especially corpus-wide absence for refusals"
            )
        docs = json.loads(row.get("source_doc_ids") or "[]")
        if (
            not isinstance(docs, list)
            or not docs
            or not set(docs) <= set(split["test_reserved"])
        ):
            raise ValueError(qid + ": reserved source documents required")
        if row.get("corpus_id") != snapshot["review_corpus_id"]:
            raise ValueError(qid + ": stale corpus snapshot")
        if (
            norm(row["question"]) in known_questions
            or row.get("intent_group") in known_intents
            or not row.get("intent_group", "").strip()
        ):
            raise ValueError(qid + ": known question/intent overlap or missing intent")
        q = dict(
            qid=qid,
            question=row["question"].strip(),
            language=row["language"],
            answerable=row["answerable"].lower() == "true",
            gold_pages=json.loads(row.get("gold_pages") or "[]"),
            reference_answer=row.get("reference_answer") or None,
            evidence=json.loads(row.get("evidence") or "[]"),
            intent_group=row["intent_group"],
            source_doc_ids=docs,
            annotation_reason=row["annotation_reason"],
            corpus_id=row["corpus_id"],
            origin="human",
            author=row["author"],
            reviewer=row["reviewer"],
            human_review_status="approved",
            split="test",
        )
        validate_question(q)
        if q["answerable"] and not q["evidence"]:
            raise ValueError(qid + ": positive evidence required")
        for g in q["gold_pages"]:
            if g["doc_id"] not in docs or (g["doc_id"], g["page"]) not in pages:
                raise ValueError(qid + ": invalid source/page")
            if not any(
                e["doc_id"] == g["doc_id"] and e["page"] == g["page"]
                for e in q["evidence"]
            ):
                raise ValueError(qid + ": each gold page needs evidence")
        for e in q["evidence"]:
            key = e["doc_id"], e["page"]
            if (
                key not in pages
                or not e.get("quote")
                or norm(e["quote"]) not in norm(pages[key]["text"])
            ):
                raise ValueError(qid + ": unsupported literal proof")
        out.append(q)
    if len({x["qid"] for x in out}) != 90:
        raise ValueError("Duplicate qid")
    if sum(not x["answerable"] for x in out) != 18:
        raise ValueError("Expected 18 refusals for this 20 percent plan")
    if len({norm(x["question"]) for x in out}) != 90:
        raise ValueError("Duplicate test questions")
    jsonl(Path(output_file), out)
    print(
        "90 human-reviewed rows exported; semantic independence remains a human responsibility."
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--input", required=True)
    p.add_argument("--output", required=True)
    a = p.parse_args()
    release(a.input, a.output)
