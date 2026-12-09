import copy
from pathlib import Path

import pytest

from scripts.membre4 import record_hadil_r3_confirmation as record
from scripts.membre4.prepare_final_test_review import readl

ROOT = Path(__file__).resolve().parents[1]


def inputs():
    return (readl(ROOT / record.R3 / "candidates_90_review_r3.jsonl"), record.load_csv(ROOT / record.REVIEW),
            record.load_csv(ROOT / record.BASE / "reviews/REVUE_90_Hadil_original.csv"))


def test_m1_approval_is_bound_to_content_and_only_covers_72_positives():
    rows, current, previous = inputs()
    reconfirmed, accepted = record.validate_confirmation(rows, current, previous)
    assert len(reconfirmed) == 15 and len(accepted) == 72
    assert all(q["human_review_status"] == "pending" and not q["approved_for_final_test"] for q in rows)
    assert not any(q["qid"] in accepted for q in rows if not q["answerable"])
    tampered = copy.deepcopy(rows)
    tampered[0]["evidence"][0]["quote"] += " autre contenu"
    with pytest.raises(ValueError, match="evidence mismatch"):
        record.validate_confirmation(tampered, current, previous)


def test_missing_confirmation_and_accidental_final_approval_are_rejected():
    rows, current, previous = inputs()
    bad = copy.deepcopy(current)
    bad[0]["decision"] = ""
    with pytest.raises(ValueError, match="missing scoped confirmation"):
        record.validate_confirmation(rows, bad, previous)
    rows[0]["approved_for_final_test"] = True
    with pytest.raises(ValueError, match="global approval"):
        record.validate_confirmation(rows, current, previous)
