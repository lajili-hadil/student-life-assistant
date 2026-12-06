"""The M2 consumer needs terms inside pair, not just in source annotations."""

import json
from pathlib import Path


def test_all_versioned_mapped_pairs_keep_terms_and_aliases():
    release = (
        Path(__file__).resolve().parents[1] / "data/training/answer_terms_v1_2026-12-06"
    )
    count = 0
    approval = json.loads(
        (release / "APPROBATION_TRAINING_ACHREF.json").read_text(encoding="utf-8")
    )
    assert approval["approved_by"] == "Achref CHABENE"
    for split, expected in [("train", 60), ("validation", 15)]:
        source = {
            q["qid"]: q
            for q in map(
                json.loads,
                (release / f"{split}_synthetic_DRAFT.jsonl")
                .read_text(encoding="utf-8")
                .splitlines(),
            )
        }
        rows = list(
            map(
                json.loads,
                (release / f"{split}_pairs_mapped_DRAFT.jsonl")
                .read_text(encoding="utf-8")
                .splitlines(),
            )
        )
        assert len(rows) == expected
        for row in rows:
            assert row["pair"]["expected_term"] == source[row["qid"]]["expected_term"]
            assert row["pair"]["answer_aliases"] == source[row["qid"]]["answer_aliases"]
            assert row["approved_for_training"] is True
            assert source[row["qid"]]["approved_for_training"] is True
            assert row["human_review_status"] == "approved"
            assert row["qid"] in approval["qids"]
            count += 1
    assert count == 75
