"""CRLF portability must not turn off content or binary integrity checks."""

from pathlib import Path

import pytest

from scripts.membre4.calibration_integrity import (
    annotation_content_digest,
    digest_bytes,
)


def test_actual_schema_allows_only_eol_changes():
    data = (
        Path(__file__).resolve().parents[1]
        / "data/evaluation/eval_question_v2.schema.json"
    ).read_bytes()
    lf = data.replace(b"\r\n", b"\n")
    crlf = lf.replace(b"\n", b"\r\n")
    assert digest_bytes(lf, "sha256_utf8_lf") == digest_bytes(crlf, "sha256_utf8_lf")
    assert digest_bytes(
        crlf.replace(b"gold_pages", b"gold_pagez"), "sha256_utf8_lf"
    ) != digest_bytes(lf, "sha256_utf8_lf")
    assert digest_bytes(lf + b" ", "sha256_utf8_lf") != digest_bytes(
        lf, "sha256_utf8_lf"
    )


def test_binary_hash_remains_byte_exact():
    data = b"%PDF-1.7\r\n\x00stream\r\n"
    assert digest_bytes(data) != digest_bytes(data.replace(b"\r\n", b"\n"))
    with pytest.raises(ValueError):
        digest_bytes(data, "sha256_utf8_lf")


def test_approval_digest_binds_answer_not_status_metadata():
    row = {
        "qid": "CAL1",
        "question": "When?",
        "answerable": True,
        "reference_answer": "Before",
        "gold_pages": [{"doc_id": "DOC002", "page": 3}],
    }
    assert annotation_content_digest([row]) == annotation_content_digest(
        [row | {"approved_for_calibration": True}]
    )
    assert annotation_content_digest([row]) != annotation_content_digest(
        [row | {"reference_answer": "After"}]
    )
