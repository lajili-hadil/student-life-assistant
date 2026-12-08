"""Check the immutable R2 review revision, sources, and label/word balance."""

import hashlib
import json
import re
import subprocess
import unicodedata
from collections import Counter
from pathlib import Path

from calibration_integrity import digest_bytes, verify_joint_approval
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[2]
LOT = ROOT / "data/evaluation/calibration/v1_r2"


def read_rows(path):
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def norm(text):
    return " ".join(unicodedata.normalize("NFKC", text).split())


def has_summer(text):
    return bool(
        re.search(r"(?<!\w)(?:été|summer|الصيفي|الصيفية)(?!\w)", text, re.IGNORECASE)
    )


def main():
    for line in (LOT / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines():
        expected, name = line.split(maxsplit=1)
        path = LOT / name
        assert path.resolve().is_relative_to(LOT.resolve())
        assert hashlib.sha256(path.read_bytes()).hexdigest() == expected, name
    rows = read_rows(LOT / "calibration_annotations.jsonl")
    old = read_rows(LOT / "historique/r2_envoyee.jsonl")
    snapshot = json.loads((LOT / "corpus_snapshot.json").read_text(encoding="utf-8"))
    assert len(rows) == len({q["qid"] for q in rows}) == 30
    assert Counter((q["language"], q["answerable"]) for q in rows) == {
        (language, answerable): 5
        for language in ("fr", "en", "ar")
        for answerable in (True, False)
    }
    assert snapshot["approved_for_calibration"] is True
    decision = verify_joint_approval(ROOT, rows, snapshot)
    texts = {}
    for entry in snapshot["documents"]:
        path = ROOT / entry["file"]
        assert hashlib.sha256(path.read_bytes()).hexdigest() == entry["sha256"]
        assert (
            subprocess.check_output(
                ["git", "show", f"{snapshot['git_commit']}:{entry['file']}"], cwd=ROOT
            )
            == path.read_bytes()
        )
        texts[entry["source_id"]] = [
            page.extract_text() for page in PdfReader(path).pages
        ]
    count = 0
    for previous, q in zip(old, rows):
        for key in (
            "qid",
            "answerable",
            "language",
            "gold_pages",
            "reference_answer",
            "evidence",
        ):
            assert previous[key] == q[key], (q["qid"], key)
        assert q["corpus_id"] == snapshot["corpus_id"]
        assert q["reviewers"] == decision["approved_by"]
        assert q["review_date"] == decision["decision_date"]
        assert (
            q["approved_for_calibration"] is True
            and q["human_review_status"] == "approved"
            and q["joint_review_status"] == "approved"
        )
        if q["answerable"]:
            assert q["reference_answer"] and q["gold_pages"]
            assert {(e["doc_id"], e["page"]) for e in q["evidence"]} == {
                (g["doc_id"], g["page"]) for g in q["gold_pages"]
            }
        else:
            assert (
                not q["gold_pages"]
                and not q["evidence"]
                and q["reference_answer"] is None
            )
        for evidence in q["evidence"]:
            assert norm(evidence["quote"]) in norm(
                texts[evidence["doc_id"]][evidence["page"] - 1]
            )
            count += 1
    assert count == 18
    rewritten = {
        q["qid"]
        for previous, q in zip(old, rows)
        if previous["question"] != q["question"]
    }
    assert rewritten == {
        "CAL-FR-006",
        "CAL-FR-007",
        "CAL-FR-008",
        "CAL-FR-009",
        "CAL-FR-010",
        "CAL-EN-006",
        "CAL-EN-007",
        "CAL-EN-008",
        "CAL-AR-008",
        "CAL-AR-009",
    }
    assert snapshot["calibration_index"]["status"] == "planned_not_built"
    for language, positive, negative in (("fr", 5, 5), ("en", 4, 4), ("ar", 3, 2)):
        for answerable in (True, False):
            expected = positive if answerable else negative
            assert (
                sum(
                    q["language"] == language
                    and q["answerable"] == answerable
                    and has_summer(q["question"])
                    for q in rows
                )
                == expected
            )
    assert next(q for q in rows if q["qid"] == "CAL-AR-013")["related_dev_ids"] == [
        "DEV006"
    ]
    core = read_rows(LOT / "calibration_core_gold_pages.jsonl")
    assert core == [{k: q[k] for k in core[0]} for q in rows]
    report = json.loads(
        (LOT / "VERIFICATION_TECHNIQUE.json").read_text(encoding="utf-8")
    )
    for name, spec in report["protected_integrity"].items():
        assert (
            digest_bytes((ROOT / name).read_bytes(), spec["algorithm"])
            == spec["sha256"]
        ), name
    assert (
        hashlib.sha256((LOT / "calibration_annotations.jsonl").read_bytes()).hexdigest()
        == snapshot["dataset_annotations_sha256"]
    )
    print(
        "R2 approved: 30 questions, 18 quotes, joint decision 2026-12-05; portable protected-text checks passed, PDF/source bytes exact. Index still planned."
    )


if __name__ == "__main__":
    main()
