import json
from pathlib import Path

import pytest

from scripts.membre4 import apply_hadil_test_review as hadil
from scripts.membre4.prepare_final_test_review import readl
from src.evaluation.m4_eval import retrieval_metrics

ROOT = Path(__file__).resolve().parents[1]


def test_r3_preserves_scoped_review_without_global_approval(tmp_path, monkeypatch):
    before = (ROOT / hadil.BASE / "candidates_90_review_r2.jsonl").read_bytes()
    final_before = (ROOT / "data/evaluation/test/questions_test.jsonl").read_bytes()
    monkeypatch.setattr(hadil, "OUTPUT", tmp_path / "r3")
    report = hadil.build(ROOT)
    assert report["decisions_on_r2"] == {"approved": 60, "correction_required": 12, "deferred": 18}
    assert report["r3_rows_to_reconfirm"] == 15
    qs = readl(tmp_path / "r3/candidates_90_review_r3.jsonl")
    assert len(qs) == 90
    for q in qs:
        assert q["human_review_status"] == "pending" and q["origin"] == "ai_assisted"
        assert not q["approved_for_final_test"] and not q["approved_for_training"] and not q["approved_for_calibration"]
        number = q["qid"].split("-")[-1]
        if number == "006":
            assert q["gold_pages_semantics"] == "all_required"
            m = retrieval_metrics([{"doc_id": "DOC004", "page": 1}], q["gold_pages"])
            assert m["recall@1"] == .5 and m["hit@1"] == 1
        if number == "011":
            assert q["evidence"][0]["quote"] == "L’étudiant ne doit pas :"
        if number in {"019", "020"}:
            assert q["web_context_confirmation"]["doc_id"] in {"IMG004", "IMG005"}
    assert (ROOT / hadil.BASE / "candidates_90_review_r2.jsonl").read_bytes() == before
    assert (ROOT / "data/evaluation/test/questions_test.jsonl").read_bytes() == final_before
    changes = json.loads((tmp_path / "r3/CHANGEMENTS_R2_R3.json").read_text(encoding="utf-8"))
    assert sum(bool(x["changed_fields"]) for x in changes) == 9


def test_web_confirmation_rejects_a_different_image_mapping():
    js = (ROOT / hadil.JS).read_text(encoding="utf-8")
    assert hadil.confirm_web_context(js)["mappings"][0]["year"] == 2
    with pytest.raises(ValueError):
        hadil.confirm_web_context(js.replace("src:N.a", "src:b.a"))
