"""Regression checks for Hadil's observed training-data shortcuts and stale caches."""

import json
import re
import unicodedata
from collections import Counter
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "data"


def readl(path):
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def questions():
    return readl(DATA / "training/train_synthetic_DRAFT.jsonl") + readl(
        DATA / "training/validation_synthetic_DRAFT.jsonl"
    )


def normalized(text):
    text = unicodedata.normalize("NFKD", text).casefold().replace("’", "'")
    return re.sub(
        r"\s+", " ", "".join(c for c in text if not unicodedata.combining(c))
    ).strip()


def test_all_75_rewrites_preserve_ids_splits_languages_and_quarantine():
    rows = questions()
    assert len(rows) == len({row["qid"] for row in rows}) == 75
    assert Counter(row["split"] for row in rows) == {"train": 60, "validation": 15}
    assert Counter(row["language"] for row in rows) == {"fr": 25, "en": 25, "ar": 25}
    for row in rows:
        assert row["dataset_version"] == "2026-11-24-v2"
        assert row["approved_for_training"] is False
        assert row["human_review_status"] == "pending"
        assert row["question"].strip()


def test_questions_never_name_a_brochure_or_document_identifier():
    titles = [
        normalized(source["title"])
        for source in json.loads(
            (DATA / "corpus/manifest.json").read_text(encoding="utf-8")
        )
    ]
    for row in questions():
        q = normalized(row["question"])
        assert not re.search(
            r"\b(?:brochure|document|doc\d+|img\d+)\b|المطوية|الوثيقة", q
        )
        assert not any(title in q for title in titles)


def test_expected_answer_names_and_translated_aliases_are_not_in_questions():
    for row in questions():
        q = normalized(row["question"])
        for alias in [row["expected_term"], *row["answer_aliases"]]:
            assert not re.search(
                r"(?<!\w)" + re.escape(normalized(alias)) + r"(?!\w)", q
            ), (row["qid"], alias)


def test_arabic_questions_and_reference_answers_have_no_latin_letters():
    arabic = [row for row in questions() if row["language"] == "ar"]
    assert len(arabic) == 25
    for row in arabic:
        assert not any(
            "LATIN" in unicodedata.name(c, "")
            for c in row["question"] + row["reference_answer"]
        )


def test_repeated_concepts_and_translations_stay_in_one_split():
    rows = questions()
    train = {row["intent_group"] for row in rows if row["split"] == "train"}
    validation = {row["intent_group"] for row in rows if row["split"] == "validation"}
    assert train.isdisjoint(validation)
    for group in train | validation:
        assert {row["language"] for row in rows if row["intent_group"] == group} == {
            "fr",
            "en",
            "ar",
        }


def test_mapped_training_pairs_use_current_questions_and_exclude_positive_pages():
    rows = {row["qid"]: row for row in questions()}
    chunks = {
        chunk["chunk_id"]: chunk
        for chunk in readl(DATA / "training/chunks_snapshot.jsonl")
    }
    for split in ("train", "validation"):
        pairs = readl(DATA / f"training/{split}_pairs_mapped_DRAFT.jsonl")
        assert len(pairs) == (60 if split == "train" else 15)
        for mapped in pairs:
            row = rows[mapped["qid"]]
            assert mapped["pair"]["question"] == row["question"]
            assert mapped["approved_for_training"] is False
            positive_pages = {
                (g["doc_id"], g["page"])
                for g in row["gold_pages"] + row["alternative_supporting_pages"]
            }
            positive = chunks[mapped["pair"]["positive_chunk_id"]]
            assert (positive["doc_id"], positive["page"]) in positive_pages
            for cid in mapped["pair"]["hard_negative_chunk_ids"]:
                assert (
                    chunks[cid]["doc_id"],
                    chunks[cid]["page"],
                ) not in positive_pages


def test_generated_proofs_are_literal_and_do_not_use_reserved_test_sources():
    pages = {
        (row["doc_id"], row["page"]): normalized(row["text"])
        for row in readl(DATA / "corpus/pages.jsonl")
    }
    split = json.loads(
        (DATA / "evaluation/split_manifest.json").read_text(encoding="utf-8")
    )
    for row in questions():
        assert set(row["source_doc_ids"]) <= set(split[row["split"]])
        assert not set(row["source_doc_ids"]).intersection(split["test_reserved"])
        for proof in row["evidence"]:
            assert normalized(proof["quote"]) in pages[proof["doc_id"], proof["page"]]
