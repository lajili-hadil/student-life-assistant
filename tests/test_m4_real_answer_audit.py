import csv
from collections import Counter
from pathlib import Path

import pytest

from scripts.membre4 import prepare_real_answer_audit as audit

ROOT = Path(__file__).resolve().parents[1]


def test_real_sample_strata_context_and_human_guard(tmp_path, monkeypatch):
    monkeypatch.setattr(audit, "OUT", tmp_path / "audit")
    rows = audit.build(ROOT)
    assert len(rows) == 30
    assert Counter(r["language"] for r in rows) == {"fr": 10, "en": 10, "ar": 10}
    assert len({(r["configuration"], r["qid"]) for r in rows}) == 30
    assert sum(not r["original_dev_answerable"] for r in rows) == 12
    assert all(r["human_verdict"] is None and r["judge_verdict"] is None for r in rows)
    assert all(len(r["provided_context"]) == 5 for r in rows)
    first = [(r["configuration"], r["qid"]) for r in rows]
    assert [(r["configuration"], r["qid"]) for r in audit.build(ROOT)] == first
    path = tmp_path / "audit/AUDIT_HUMAIN_30_A_COMPLETER.csv"
    with path.open(encoding="utf-8-sig", newline="") as f:
        table = list(csv.DictReader(f))
    table[0]["human_verdict"] = "pending_details"
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(table[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(table)
    before = path.read_bytes()
    with pytest.raises(ValueError, match="Human audit present"):
        audit.build(ROOT)
    assert path.read_bytes() == before
