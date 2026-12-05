"""Explicit integrity policies: raw bytes for sources, UTF-8/LF for portable text."""

import hashlib
import json

CONTENT_FIELDS = (
    "qid",
    "question",
    "language",
    "answerable",
    "gold_pages",
    "reference_answer",
    "evidence",
    "related_pages",
    "intent_group",
    "refusal_type",
    "annotation_reason",
    "related_dev_ids",
    "revalidation_priority",
)


def digest_bytes(data, algorithm="sha256_bytes"):
    if algorithm == "sha256_utf8_lf":
        data.decode("utf-8", errors="strict")
        if b"\x00" in data:
            raise ValueError("Binary data cannot use the UTF-8/LF integrity policy")
        data = data.replace(b"\r\n", b"\n")
    elif algorithm != "sha256_bytes":
        raise ValueError(f"Unknown integrity algorithm: {algorithm}")
    return hashlib.sha256(data).hexdigest()


def legacy_eol_hashes(data):
    """Only byte-level EOL variants; no JSON parsing, trimming or whitespace folding."""
    lf = data.replace(b"\r\n", b"\n")
    return {digest_bytes(v) for v in (data, lf, lf.replace(b"\n", b"\r\n"))}


def annotation_content_digest(rows):
    selected = [{key: q.get(key) for key in CONTENT_FIELDS} for q in rows]
    return digest_bytes(
        json.dumps(
            selected, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        ).encode("utf-8")
    )


def verify_joint_approval(root, rows, snapshot):
    record = root / snapshot["approval_record"]
    assert record.resolve().is_relative_to(root.resolve())
    decision = json.loads(record.read_text(encoding="utf-8"))
    assert decision["decision"] == "approved_for_calibration"
    assert decision["approved_by"] == ["Achref CHABENE", "Wiem SAAFI"]
    assert decision["decision_date"] == "2026-12-05"
    assert decision["qids"] == [q["qid"] for q in rows]
    assert annotation_content_digest(rows) == decision["annotation_content_sha256"]
    assert (
        decision["approved_annotation_sha256"] == snapshot["dataset_annotations_sha256"]
    )
    annotation_path = (
        root / "data/evaluation/calibration/v1_r2/calibration_annotations.jsonl"
    )
    assert (
        digest_bytes(annotation_path.read_bytes())
        == decision["approved_annotation_sha256"]
    )
    previous_path = root / decision["preapproval_annotations_file"]
    previous_data = previous_path.read_bytes()
    assert digest_bytes(previous_data) == decision["preapproval_annotations_sha256"]
    previous = [
        json.loads(s) for s in previous_data.decode("utf-8").splitlines() if s.strip()
    ]
    assert annotation_content_digest(previous) == annotation_content_digest(rows)
    for key in ("achref_approval", "wiem_approval"):
        individual = json.loads(
            (root / decision[key]["file"]).read_text(encoding="utf-8")
        )
        assert (
            digest_bytes((root / decision[key]["file"]).read_bytes())
            == decision[key]["sha256"]
        )
        assert (
            individual["annotation_sha256"]
            == decision["preapproval_annotations_sha256"]
        )
        assert individual["qids"] == decision["qids"]
        assert individual["status"] == "approved_individually"
        assert individual["approved_on"] == decision["decision_date"]
        assert individual["approved_by"] == (
            "Achref CHABENE" if key == "achref_approval" else "Wiem SAAFI"
        )
    return decision
