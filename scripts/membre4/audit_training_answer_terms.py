"""Review the versioned 75-pair M2 export; never trains or approves examples."""

import csv
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

from synthetic_quality import contains_term, surface_issues

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
DATA = ROOT / "data"
OUT = DATA / "training/answer_terms_v1_2026-12-06"


def read_rows(path):
    return [
        json.loads(s)
        for s in path.read_text(encoding="utf-8-sig").splitlines()
        if s.strip()
    ]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    originals = {
        q["qid"]: q
        for split in ("train", "validation")
        for q in read_rows(DATA / f"training/{split}_synthetic_DRAFT.jsonl")
    }
    old_mapped = {
        q["qid"]: q
        for split in ("train", "validation")
        for q in read_rows(DATA / f"training/{split}_pairs_mapped_DRAFT.jsonl")
    }
    source = [
        q
        for split in ("train", "validation")
        for q in read_rows(OUT / f"{split}_synthetic_DRAFT.jsonl")
    ]
    mapped = [
        q
        for split in ("train", "validation")
        for q in read_rows(OUT / f"{split}_pairs_mapped_DRAFT.jsonl")
    ]
    assert len(source) == len(mapped) == len({q["qid"] for q in mapped}) == 75
    chunks = {c["chunk_id"]: c for c in read_rows(OUT / "chunks_snapshot.jsonl")}
    split_manifest = json.loads(
        (DATA / "evaluation/split_manifest.json").read_text(encoding="utf-8")
    )
    pages = {
        (p["doc_id"], p["page"]): p
        for p in read_rows(DATA / "corpus/pages_review.jsonl")
    }
    by_id = {q["qid"]: q for q in source}
    evidence_count = negative_count = changed_negative_rows = 0
    for row in mapped:
        q = by_id[row["qid"]]
        p = row["pair"]
        assert q == originals[q["qid"]], q["qid"]
        assert not surface_issues(q), q["qid"]
        assert p["question"] == q["question"] and p["language"] == q["language"]
        assert (
            p["expected_term"] == q["expected_term"]
            and p["answer_aliases"] == q["answer_aliases"]
        )
        assert p["expected_term"].strip() and all(
            isinstance(t, str) and t.strip() for t in p["answer_aliases"]
        )
        assert (
            row["approved_for_training"] is False
            and row["human_review_status"] == "pending"
        )
        assert (
            q["approved_for_training"] is False
            and q["human_review_status"] == "pending"
        )
        positive = chunks[p["positive_chunk_id"]]
        assert (
            p["positive_chunk_id"] == old_mapped[q["qid"]]["pair"]["positive_chunk_id"]
        )
        assert (positive["doc_id"], positive["page"]) in {
            (g["doc_id"], g["page"]) for g in q["gold_pages"]
        }
        assert contains_term(positive["text"], q["expected_term"])
        for e in q["evidence"]:
            assert " ".join(e["quote"].split()) in " ".join(
                pages[e["doc_id"], e["page"]]["text"].split()
            )
            evidence_count += 1
        allowed = (
            set(split_manifest["train"])
            if row["split"] == "train"
            else set(split_manifest["validation"])
        )
        for cid in p["hard_negative_chunk_ids"]:
            c = chunks[cid]
            assert (
                c["doc_id"] in allowed
                and c["doc_id"] not in split_manifest["test_reserved"]
            )
            assert (c["doc_id"], c["page"]) not in {
                (g["doc_id"], g["page"]) for g in q["gold_pages"]
            }
            assert not any(
                contains_term(c.get("title", "") + " " + c["text"], t)
                for t in [p["expected_term"], *p["answer_aliases"]]
            ), (q["qid"], cid)
            negative_count += 1
        changed_negative_rows += (
            p["hard_negative_chunk_ids"]
            != old_mapped[q["qid"]]["pair"]["hard_negative_chunk_ids"]
        )
    assert Counter(q["split"] for q in mapped) == {"train": 60, "validation": 15}
    csv_path = OUT / "TABLEAU_VALIDATION_75.csv"
    if csv_path.exists():
        with csv_path.open(encoding="utf-8-sig", newline="") as f:
            assert not any(
                r.get("avis_humain") or r.get("relecteur") or r.get("date_validation")
                for r in csv.DictReader(f, delimiter=";")
            ), "Archive the completed review before regenerating"
    with csv_path.open("w", encoding="utf-8-sig", newline="") as f:
        fields = [
            "qid",
            "split",
            "language",
            "question",
            "reference_answer",
            "expected_term",
            "answer_aliases",
            "gold_pages",
            "evidence",
            "positive_chunk_id",
            "negative_ids",
            "negative_texts",
            "avis_humain",
            "relecteur",
            "date_validation",
        ]
        w = csv.DictWriter(f, fields, delimiter=";", lineterminator="\n")
        w.writeheader()
        for row in mapped:
            q = by_id[row["qid"]]
            p = row["pair"]
            r = {
                k: q[k]
                for k in [
                    "qid",
                    "split",
                    "language",
                    "question",
                    "reference_answer",
                    "expected_term",
                    "answer_aliases",
                    "gold_pages",
                    "evidence",
                ]
            }
            for key in ("answer_aliases", "gold_pages", "evidence"):
                r[key] = json.dumps(r[key], ensure_ascii=False)
            r.update(
                positive_chunk_id=p["positive_chunk_id"],
                negative_ids=" | ".join(p["hard_negative_chunk_ids"]),
                negative_texts="\n".join(
                    chunks[c]["text"] for c in p["hard_negative_chunk_ids"]
                ),
            )
            w.writerow(r)
    with csv_path.open(encoding="utf-8-sig", newline="") as f:
        assert len(list(csv.DictReader(f, delimiter=";"))) == 75
    report = {
        "date": "2026-12-06",
        "rows": 75,
        "train": 60,
        "validation": 15,
        "source_fact_slots": 25,
        "expected_term_and_all_aliases_inside_pair": True,
        "source_annotations_unchanged": True,
        "positive_chunk_ids_unchanged": True,
        "verified_evidence_quotes": evidence_count,
        "checked_hard_negatives": negative_count,
        "rows_with_changed_negative_selection": changed_negative_rows,
        "answer_alias_or_gold_page_in_negatives": 0,
        "reserved_test_sources_in_negatives": 0,
        "surface_issues": 0,
        "approved_for_training": False,
        "human_review_complete": False,
        "m2_consumer_reviewed": {
            "ref": "a3e72ad2e9164174bd815ff902daddf03a48c8dd",
            "path": "scripts/finetune_reranker.py",
            "reads_nested_pair_terms": True,
            "pilot_runner_checks_approval_before_training": False,
        },
        "original_data_sha256": {
            p.relative_to(ROOT).as_posix(): digest(p)
            for p in sorted((DATA / "training").glob("*"))
            if p.is_file()
        },
        "limitations": [
            "Conceptual paraphrases and translations still require human acceptance.",
            "Validation has only five source facts from one document; hard-negative validation pairs are empty by same-page/source exclusion.",
            "Keep the current generator-versioned export separate from the frozen original files.",
            "The inspected M2 pilot script does not enforce approved_for_training: add a fail-closed gate before final training. No training was executed.",
        ],
    }
    (OUT / "AUDIT_75.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print(
        json.dumps(
            {
                k: report[k]
                for k in [
                    "rows",
                    "train",
                    "validation",
                    "verified_evidence_quotes",
                    "checked_hard_negatives",
                    "rows_with_changed_negative_selection",
                    "approved_for_training",
                ]
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
