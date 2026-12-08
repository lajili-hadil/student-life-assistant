import csv
import hashlib
import json
import shutil
from pathlib import Path

import pytest

from scripts.membre4 import prepare_hadil_followup as followup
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
    complements = rows[33:]
    assert len({r["category"] for r in complements}) >= 4
    assert all(r["submitted_answerability"] in {"Answerable", "Requires_Administration"} for r in complements)
    assert manifest["input_scan_sha256"] == followup.normalized_text_sha256(
        ROOT / "docs/results/question_bank_scan/scan_a_relire.csv")


def prepare_fixture(tmp_path, monkeypatch):
    for name in ["data/evaluation/dev/questions_dev.jsonl",
                 "data/evaluation/dev/review/questions_dev_review_v1.jsonl",
                 "data/corpus/pages_review.jsonl",
                 "data/question_bank/esprim_web_2026-12-04/questions_candidates.jsonl",
                 "docs/results/question_bank_scan/scan_a_relire.csv",
                 "docs/results/dev_review_k20/bge-m3__cs300_ov50_ctx/predictions_m4.jsonl"]:
        dest = tmp_path / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, dest)
    monkeypatch.setattr(followup, "ROOT", tmp_path)
    monkeypatch.setattr(followup, "OUT", tmp_path / "generated")
    return tmp_path / "data/evaluation/dev/review/questions_dev_review_v1.jsonl"


def test_reproduction_lf_crlf_input_has_identical_outputs_and_never_writes_dev(tmp_path, monkeypatch):
    canonical = prepare_fixture(tmp_path, monkeypatch)
    original = canonical.read_bytes()
    scan = tmp_path / "docs/results/question_bank_scan/scan_a_relire.csv"
    lf = scan.read_bytes().replace(b"\r\n", b"\n")
    outputs = []
    for raw in [lf, lf.replace(b"\n", b"\r\n")]:
        scan.write_bytes(raw)
        followup.main()
        outputs.append({p.name: p.read_bytes() for p in followup.OUT.iterdir()})
        assert canonical.read_bytes() == original
    assert outputs[0] == outputs[1]
    assert all(b"\r\n" not in raw for raw in outputs[0].values())
    # A human edit to DEV must be detected, never overwritten or silently normalized.
    rows = readl(canonical)
    rows[0]["question"] += " revue humaine"
    canonical.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8", newline="\n")
    edited = canonical.read_bytes()
    with pytest.raises(AssertionError):
        followup.main()
    assert canonical.read_bytes() == edited


def test_existing_annotations_block_regeneration(tmp_path, monkeypatch):
    prepare_fixture(tmp_path, monkeypatch)
    followup.main()
    target = followup.OUT / "LOT_40_A_ANNOTER.csv"
    with target.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    rows[0]["annotation_answer"] = "Réponse relue"
    with target.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    annotated = target.read_bytes()
    with pytest.raises(ValueError, match="Annotations présentes"):
        followup.main()
    assert target.read_bytes() == annotated
