import shutil
from pathlib import Path

import pytest

from scripts.membre4 import review_real_answer_audit as review
from scripts.membre4.prepare_real_answer_audit import OUT, readl

ROOT = Path(__file__).resolve().parents[1]


def test_semantic_review_is_separate_from_human_and_real_outputs(tmp_path):
    folder = tmp_path / OUT
    folder.mkdir(parents=True)
    source = ROOT / OUT / "sample_30_real_outputs.jsonl"
    shutil.copyfile(source, folder / source.name)
    before = source.read_bytes()
    summary = review.build(tmp_path)
    rows = readl(folder / "assistant_review_30.jsonl")
    assert len(rows) == 30 and summary["n_assistant_reviewed"] == 30
    assert not summary["human_audit_completed"] and not summary["independent_judge_completed"]
    assert summary["human_judge_agreement"] is None
    assert all(r["human_verdict"] is None and r["human_reviewer"] is None for r in rows)
    refusals = [r for r in rows if r["verdict"] == "refusal_appropriate_with_unverified_referral"]
    assert all(r["assistant_cited_faithfulness"] is None for r in refusals)
    assert source.read_bytes() == before
    (folder / source.name).write_bytes(before.replace(b"DEV003", b"DEV999", 1))
    with pytest.raises(ValueError, match="Frozen sample changed"):
        review.build(tmp_path)
