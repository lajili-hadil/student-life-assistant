import csv
import hashlib
import json
from pathlib import Path

from src.evaluation.m4_eval import readl

ROOT = Path(__file__).resolve().parents[1]


def test_review_only_adds_supported_alternatives_without_human_approval():
    core = {q["qid"]: q for q in readl(ROOT / "data/evaluation/dev/questions_dev.jsonl")}
    review = readl(ROOT / "data/evaluation/dev/review/questions_dev_review_v1.jsonl")
    assert len(review) == len(core) == 24
    changed = set()
    for q in review:
        old = core[q["qid"]]
        for key in ["question", "language", "answerable", "reference_answer", "human_review_status"]:
            assert q[key] == old[key]
        if q["gold_pages"] != old["gold_pages"]:
            changed.add(q["qid"])
            assert {tuple(p.items()) for p in old["gold_pages"]} <= {tuple(p.items()) for p in q["gold_pages"]}
            assert q["gold_pages_semantics"] == "any_accepted_page"
        assert all(p["doc_id"] != "CAP001" for p in q["gold_pages"])
    assert changed == {"DEV001", "DEV004"}


def test_priority_lot_is_unlabelled_and_bound_to_input():
    folder = ROOT / "docs/membre4/hadil_followup_2026-12-07"
    manifest = json.loads((folder / "selection_manifest.json").read_text(encoding="utf-8"))
    rows = readl(folder / "lot_40_candidates.jsonl")
    with (folder / "LOT_40_A_ANNOTER.csv").open(encoding="utf-8-sig", newline="") as f:
        csv_rows = list(csv.DictReader(f))
    assert len(rows) == len(csv_rows) == len({r["qid"] for r in rows}) == 40
    assert [r["qid"] for r in rows] == [r["qid"] for r in csv_rows]
    assert sum(r["band"] == "haut" and r["submitted_answerability"] == "Not_Documented" for r in rows) == 33
    for row in rows:
        assert row["answerable"] is None and row["reference_answer"] is None
        assert row["gold_pages"] == row["evidence"] == []
        assert row["human_review_status"] == "pending"
        assert not any(row[k] for k in ["approved_for_training", "approved_for_calibration", "approved_for_final_test"])
    for name, digest in manifest["files_sha256"].items():
        assert hashlib.sha256((folder / name).read_bytes()).hexdigest() == digest
