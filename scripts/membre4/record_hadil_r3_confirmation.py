"""Record scoped M1 completion without changing candidate labels or final-test approvals."""

from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path

from scripts.membre4.prepare_final_test_review import readl, write_json

ROOT = Path(__file__).resolve().parents[2]
BASE = Path("data/evaluation/test/review_2026-12-08")
R3 = BASE / "r3_apres_hadil"
REVIEW = BASE / "reviews/REVUE_90_R3_Hadil_original.csv"


def validate_confirmation(candidates, confirmation, previous):
    by_id = {r["qid"]: r for r in confirmation}
    old = {r["qid"]: r for r in previous}
    expected = {q["qid"] for q in candidates}
    if len(confirmation) != 90 or set(by_id) != expected or set(old) != expected:
        raise ValueError("Review IDs do not match the 90 candidates")
    approved = []
    accepted = []
    for q in candidates:
        r = by_id[q["qid"]]
        for key in ["question", "reference_answer", "language", "origin"]:
            if r[key] != (q[key] or ""):
                raise ValueError(q["qid"] + ": reviewed content mismatch")
        for key in ["gold_pages", "evidence"]:
            if json.loads(r[key]) != q[key]:
                raise ValueError(q["qid"] + ": reviewed evidence mismatch")
        if r["gold_pages_semantics"] != (q.get("gold_pages_semantics") or ""):
            raise ValueError(q["qid"] + ": semantics mismatch")
        required = q["qid"].split("-")[-1] in {"001", "006", "011", "019", "020"}
        if required:
            if (r["decision"] != "approved" or not r["reviewer"].startswith("Hadil Lajili")
                    or r["reviewed_on"] != "2026-12-08" or r["corrections"].strip()):
                raise ValueError(q["qid"] + ": missing scoped confirmation")
            approved.append(q["qid"])
            accepted.append(q["qid"])
        elif q["answerable"]:
            if old[q["qid"]]["decision"] != "approved" or q["m1_review"]["r3_changed_fields"]:
                raise ValueError(q["qid"] + ": no transferable M1 approval for unchanged content")
            accepted.append(q["qid"])
        elif r["decision"]:
            raise ValueError("Refusal absence was outside this M1 confirmation")
        if q["human_review_status"] != "pending" or q["approved_for_final_test"]:
            raise ValueError("Unexpected global approval; completion is scoped M1 only")
    if len(approved) != 15 or len(accepted) != 72:
        raise ValueError("Expected 15 reconfirmations and 72 positive M1 reviews")
    return sorted(approved), sorted(accepted)


def load_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def build(root=ROOT):
    candidates = readl(root / R3 / "candidates_90_review_r3.jsonl")
    approved, accepted = validate_confirmation(candidates, load_csv(root / REVIEW),
                                             load_csv(root / BASE / "reviews/REVUE_90_Hadil_original.csv"))
    files = {"r3_candidates": R3 / "candidates_90_review_r3.jsonl", "r3_review_original": REVIEW,
             "r2_review_original": BASE / "reviews/REVUE_90_Hadil_original.csv",
             "web_context": R3 / "CONFIRMATION_CONTEXTE_WEB.json"}
    report = {"reviewed_on": "2026-12-08", "reviewer": "Hadil Lajili", "reviewed_commit": "6b7a7c585e163623e25e09a951535521f028c7fa",
              "scope": "M1: proofs, context, evaluator compatibility; not translation, refusal absence or final release approval",
              "m1_review_complete": True, "reconfirmed_r3_qids": approved, "m1_accepted_positive_qids": accepted,
              "n_reconfirmed_r3": 15, "n_unchanged_positive_reviews_carried_from_r2": 57,
              "n_positive_m1_review_complete": 72, "n_refusals_awaiting_absence_review": 18,
              "global_human_review_complete": False, "approved_for_final_test": False,
              "input_sha256": {name: hashlib.sha256((root / path).read_bytes()).hexdigest() for name, path in files.items()},
              "remaining": ["Wiem refusal absence / overlap review", "translation and global independent review", "supervisor decision on AI-assisted origin versus human-origin contract"],
              "no_model_run_claim": "Hadil reports no model was run on these questions; no model is run by this recorder"}
    write_json(root / R3 / "REVUE_M1_TERMINEE.json", report)
    folder = root / R3
    write_json(folder / "SHA256SUMS.json", {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(folder.iterdir()) if p.is_file() and p.name != "SHA256SUMS.json"})
    return report


if __name__ == "__main__":
    print(json.dumps(build(), ensure_ascii=False))
