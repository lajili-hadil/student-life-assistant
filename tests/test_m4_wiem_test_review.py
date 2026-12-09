import copy
import json
from pathlib import Path

import pytest

from scripts.membre4 import apply_wiem_test_review as wiem
from scripts.membre4.prepare_final_test_review import readl

ROOT = Path(__file__).resolve().parents[1]


def test_wiem_review_binds_to_r3_content_and_labels():
    candidates = readl(ROOT / wiem.R3)
    reviews = wiem.csv_rows(ROOT / wiem.REVIEW_R3)
    assert len(wiem.bind_review(candidates, reviews)) == 90
    changed = copy.deepcopy(candidates)
    changed[0]["question"] += " autre contexte"
    with pytest.raises(ValueError, match="text mismatch"):
        wiem.bind_review(changed, reviews)
    changed = copy.deepcopy(reviews)
    changed[0]["decision"] = ""
    with pytest.raises(ValueError, match="decision"):
        wiem.bind_review(candidates, changed)


def test_r4_replaces_only_025_without_approval_transfer(tmp_path, monkeypatch):
    before = (ROOT / wiem.R3).read_bytes()
    final_before = (ROOT / "data/evaluation/test/questions_test.jsonl").read_bytes()
    monkeypatch.setattr(wiem, "OUT", tmp_path / "r4")
    report = wiem.build(ROOT)
    old = {q["qid"]: q for q in readl(ROOT / wiem.R3)}
    rows = readl(tmp_path / "r4/candidates_90_review_r4.jsonl")
    assert report["n_m2_approved_unchanged"] == 87 and report["n_r4_pending_reconfirmation"] == 3
    assert report["n_provisional_refusals"] == 18 and report["n_intents"] == 30
    for q in rows:
        assert q["human_review_status"] == "pending" and not q["approved_for_final_test"]
        if q["qid"].endswith("-025"):
            assert not q["answerable"] and q["reference_answer"] is None
            assert q["gold_pages"] == q["evidence"] == []
            assert q["m2_review"]["r4_confirmation_required"]
            assert not q["m2_review"]["applies_to_r4_content"]
            assert q["question"] != old[q["qid"]]["question"]
            assert q["intent_group"] != old[q["qid"]]["intent_group"]
        else:
            for key in ["question", "reference_answer", "answerable", "gold_pages", "evidence", "intent_group"]:
                assert q[key] == old[q["qid"]][key]
            assert q["m2_review"]["applies_to_r4_content"]
    groups = json.loads((tmp_path / "r4/REPORTING_INTENTIONS.json").read_text(encoding="utf-8"))
    assert len(groups["intent_groups"]) == 30 and len(groups["paired_source_contexts"]) == 4
    assert (ROOT / wiem.R3).read_bytes() == before
    assert (ROOT / "data/evaluation/test/questions_test.jsonl").read_bytes() == final_before
