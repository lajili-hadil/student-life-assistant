import copy
import csv
import hashlib
import json
from pathlib import Path

import pytest

from scripts.membre4 import prepare_final_test_review as review

ROOT = Path(__file__).resolve().parents[1]


def fixture_data():
    rows = review.readl(ROOT / review.INPUT)
    pages = {(p["doc_id"], p["page"]): p for p in review.readl(ROOT / "data/corpus/pages_review.jsonl")}
    reserved = set(json.loads((ROOT / "data/evaluation/split_manifest.json").read_text(encoding="utf-8"))["test_reserved"])
    return rows, pages, reserved


def test_audit_rejects_changed_proof_and_fake_approval():
    rows, pages, reserved = fixture_data()
    review.audit(rows, pages, reserved)
    altered = copy.deepcopy(rows)
    altered[0]["evidence"][0]["quote"] = "Citation inventée sans source"
    with pytest.raises(ValueError, match="unsupported quote"):
        review.audit(altered, pages, reserved)
    altered = copy.deepcopy(rows)
    altered[0]["approved_for_final_test"] = True
    with pytest.raises(ValueError, match="provenance/approval"):
        review.audit(altered, pages, reserved)
    altered = copy.deepcopy(rows)
    altered[-1]["evidence"] = rows[0]["evidence"]
    with pytest.raises(ValueError, match="refusal with positive evidence"):
        review.audit(altered, pages, reserved)


def test_packet_preserves_frozen_files_and_human_edits(tmp_path, monkeypatch):
    protected = [ROOT / review.INPUT, ROOT / "data/evaluation/test/questions_test.jsonl",
                 ROOT / "data/evaluation/calibration/v1_r2/calibration_annotations.jsonl"]
    before = {p: p.read_bytes() for p in protected}
    monkeypatch.setattr(review, "OUTPUT", tmp_path / "packet")
    report = review.build(ROOT)
    folder = tmp_path / "packet"
    assert report["n"] == 90 and not report["release_ready"]
    generated = review.readl(folder / "candidates_90_review_r2.jsonl")
    assert all(q["origin"] == "ai_assisted" and not q["approved_for_final_test"] for q in generated)
    review.audit(generated, *fixture_data()[1:])
    assert {p: p.read_bytes() for p in protected} == before
    hashes = json.loads((folder / "SHA256SUMS.json").read_text(encoding="utf-8"))
    assert all(hashlib.sha256((folder / name).read_bytes()).hexdigest() == digest for name, digest in hashes.items())
    with (folder / "REVUE_90_A_COMPLETER.csv").open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    rows[0]["comment"] = "Relecture en cours, ne pas écraser"
    with (folder / "REVUE_90_A_COMPLETER.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    edited = (folder / "REVUE_90_A_COMPLETER.csv").read_bytes()
    with pytest.raises(ValueError, match="Human review present"):
        review.build(ROOT)
    assert (folder / "REVUE_90_A_COMPLETER.csv").read_bytes() == edited


def test_normalized_input_hash_ignores_only_crlf(tmp_path):
    p = tmp_path / "sample"
    p.write_bytes("épreuve\npreuve\n".encode())
    digest = review.text_hash(p)
    p.write_bytes("épreuve\r\npreuve\r\n".encode())
    assert review.text_hash(p) == digest
    p.write_bytes("épreuve \npreuve\n".encode())
    assert review.text_hash(p) != digest
