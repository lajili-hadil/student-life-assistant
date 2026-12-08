"""Check the actual M4 handoff, without raw PDFs or model downloads in CI."""

import hashlib
import json
import re
from collections import Counter
from pathlib import Path

from src.evaluation.m4_eval import validate_question

DATA = Path(__file__).resolve().parents[1] / "data"


def readl(path):
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def test_candidates_have_truthful_origin_and_balanced_languages():
    rows = readl(
        DATA
        / "evaluation/test/candidats_90_validation_humaine/questions_90_A_VALIDER.jsonl"
    )
    assert len(rows) == len({row["qid"] for row in rows}) == 90
    assert Counter(row["language"] for row in rows) == {"fr": 30, "en": 30, "ar": 30}
    assert len({row["intent_group"] for row in rows}) == 30
    for row in rows:
        validate_question(row)
        assert row["origin"] == "ai_assisted"
        assert row["human_review_status"] == "pending"
        assert not row["approved_for_final_test"]
    for lang in ("fr", "en", "ar"):
        assert (
            sum(not row["answerable"] for row in rows if row["language"] == lang) == 6
        )


def test_positive_proofs_are_present_in_the_versioned_corpus():
    pages = {
        (row["doc_id"], row["page"]): row["text"]
        for row in readl(DATA / "corpus/pages.jsonl")
    }
    rows = readl(
        DATA
        / "evaluation/test/candidats_90_validation_humaine/questions_90_A_VALIDER.jsonl"
    )
    for row in rows:
        for proof in row["evidence"]:
            text = re.sub(r"\s+", " ", pages[proof["doc_id"], proof["page"]]).strip()
            assert proof["quote"] in text


def test_source_splits_do_not_leak_reserved_test_documents():
    split = json.loads(
        (DATA / "evaluation/split_manifest.json").read_text(encoding="utf-8")
    )
    reserved = set(split["test_reserved"])
    for name in ("train", "validation"):
        assert not reserved.intersection(split[name])
        for row in readl(DATA / f"training/{name}_synthetic_DRAFT.jsonl"):
            assert set(row["source_doc_ids"]) <= set(split[name])
            assert not row["approved_for_training"]
    for row in readl(
        DATA
        / "evaluation/test/candidats_90_validation_humaine/questions_90_A_VALIDER.jsonl"
    ):
        assert set(row["source_doc_ids"]) <= reserved


def test_only_the_historical_core_is_indexed_by_default():
    sources = json.loads((DATA / "corpus/manifest.json").read_text(encoding="utf-8"))
    assert {row["doc_id"] for row in sources if row["index_default"]} == {
        "DOC002",
        "DOC003",
    }
    assert len(readl(DATA / "corpus/pages_core.jsonl")) == 6


def test_no_human_test_or_human_audit_is_falsely_declared_complete():
    assert not readl(DATA / "evaluation/test/questions_test.jsonl")
    status = json.loads(
        (DATA / "evaluation/results/status.json").read_text(encoding="utf-8")
    )
    assert not status["real_final_results"]


def test_school_source_confirmation_is_distinct_from_question_human_approval():
    approval = json.loads(
        (DATA / "provenance/validation_ecole_2026-11-23.json").read_text(
            encoding="utf-8"
        )
    )
    sources = json.loads((DATA / "corpus/manifest.json").read_text(encoding="utf-8"))
    for source in sources:
        if source["doc_id"] in approval["source_sha256"]:
            assert source["sha256"] == approval["source_sha256"][source["doc_id"]]
            assert (
                source["school_validation_status"]
                == "school_confirmation_reported_by_user"
            )
    folder = DATA / "evaluation/test/candidats_90_validation_humaine"
    report = json.loads(
        (folder / "revue_assistant_90.json").read_text(encoding="utf-8")
    )
    assert report["questions_reviewed"] == 90
    assert not report["human_review_completed"]
    digest = hashlib.sha256(
        (folder / "questions_90_A_VALIDER.jsonl")
        .read_text(encoding="utf-8")
        .encode("utf-8")
    ).hexdigest()
    assert digest == report["reviewed_dataset_sha256"]


def test_all_original_sources_are_present_with_exact_manifest_hashes():
    sources = json.loads((DATA / "corpus/manifest.json").read_text(encoding="utf-8"))
    assert len(sources) == 23
    for source in sources:
        original = DATA / source["file"]
        assert original.is_file(), source["file"]
        assert hashlib.sha256(original.read_bytes()).hexdigest() == source["sha256"]
