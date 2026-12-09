"""M4 integration rules. Free-text verification notes never establish source status."""

from __future__ import annotations

import json
from pathlib import Path

VALIDATED_SOURCE_STATUSES = frozenset({"validated"})
APPROVED_CALIBRATION_PATH = Path("evaluation/calibration/v1_r2/calibration_annotations.jsonl")
CALIBRATION_SOURCE_IDS = frozenset({"DOC002", "DOC003"})


def source_is_validated(manifest_entry: dict) -> bool:
    """Only the exact structured manifest status is accepted; unknown/missing is denied."""
    value = manifest_entry.get("status")
    return isinstance(value, str) and value in VALIDATED_SOURCE_STATUSES


def may_serve_public_document(policy_entry: dict) -> bool:
    """Content verification is separate from the recorded authorization to redistribute."""
    return policy_entry.get("public_serving_authorization") == "authorized"


def load_approved_calibration(data_dir: str | Path, requested: str | Path | None = None) -> list[dict]:
    """Allow only the approved core lot, never the provisional v2 expanded-corpus drafts."""
    data_dir = Path(data_dir).resolve()
    approved = (data_dir / APPROVED_CALIBRATION_PATH).resolve()
    path = Path(requested).resolve() if requested is not None else approved
    if path != approved:
        raise ValueError("Calibration path not approved: only v1_r2 core is authorized")
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8-sig").splitlines() if line.strip()]
    if len(rows) != 30 or len({q["qid"] for q in rows}) != 30:
        raise ValueError("Expected 30 unique approved calibration questions")
    for q in rows:
        if q.get("approved_for_calibration") is not True or q.get("human_review_status") != "approved":
            raise ValueError("Calibration annotation not approved")
        references = [p.get("doc_id") for key in ["gold_pages", "evidence", "related_pages"] for p in q.get(key) or []]
        references += q.get("source_doc_ids") or []
        if not set(references) <= CALIBRATION_SOURCE_IDS:
            raise ValueError("Calibration references a source outside approved core")
    return rows
