"""Apply Wiem's scoped usage review without approving answers or training."""

import csv
import hashlib
import json
from collections import Counter


def negative_source_allowed(doc_id, partition_doc_ids, positive_doc_ids, policy):
    """Conservative document gate; does not replace answer/alias or chunk checks."""
    allowed = set(policy["negative_pool"]["allowed_doc_ids"])
    partition = set(partition_doc_ids)
    return bool(
        partition
        and partition <= allowed
        and doc_id in partition
        and doc_id not in set(positive_doc_ids)
    )


def apply_review(lot, rows, splits):
    policy_path = lot / "usage_review_policy.json"
    if not policy_path.exists():
        return None, []
    policy = json.loads(policy_path.read_text(encoding="utf-8"))
    source = lot / policy["review_source"]["file"]
    assert source.resolve().is_relative_to(lot.resolve())
    assert (
        hashlib.sha256(source.read_bytes()).hexdigest()
        == policy["review_source"]["sha256"]
    )
    with source.open(encoding="utf-8-sig", newline="") as f:
        reviews = list(csv.DictReader(f, delimiter=";"))
    assert len(reviews) == len({r["qid"] for r in reviews}) == len(rows) == 40
    by_id = {r["qid"]: r for r in reviews}
    number_groups = {
        n: (name, group)
        for name, group in policy["training_source_groups"].items()
        for n in group["pilot_numbers"]
    }
    allowed = set(policy["negative_pool"]["allowed_doc_ids"])
    assert allowed <= set(splits["train"])
    assert not allowed & set(splits["test_reserved"])
    candidates = []
    for q in rows:
        r = by_id[q["qid"]]
        n = q["pilot_number"]
        assert int(r["pilot_number"]) == n
        for key in (
            "language",
            "category",
            "question",
            "reference_answer",
            "recommended_route",
        ):
            assert r[key] == q[key], (n, key)
        assert json.loads(r["gold_pages"]) == q["gold_pages"]
        assert json.loads(r["source_versions"]) == q["source_versions"]
        assert r["date_relecture"] == policy["review_source"]["date_as_supplied"]
        assert r["avis_humain"] and r["relecteur"]
        q["usage_review"] = {
            "status": "reviewed",
            "reviewer": r["relecteur"],
            "date": r["date_relecture"],
            "scope": policy["review_source"]["scope"],
            "comment": r["avis_humain"],
            "source_file": policy["review_source"]["file"],
            "source_sha256": policy["review_source"]["sha256"],
        }
        q["usage_restrictions"] = {
            "add_to_existing_dev": False,
            "add_to_frozen_calibration": False,
            "add_to_final_test": False,
        }
        for group in policy["intent_group_updates"]:
            if n in group["pilot_numbers"]:
                if q["intent_group"] != group["intent_group"]:
                    q["previous_intent_group"] = q["intent_group"]
                q["intent_group"] = group["intent_group"]
                q["grouping_note"] = group["reason"]
        if n in policy["applicability_review_required"]:
            q["source_applicability_review_status"] = (
                "pending_preparatory_cycle_confirmation"
            )
        for kind, numbers in policy["dev_calibration_overlaps"].items():
            if n in numbers:
                q["overlap_review_class"] = kind
        if str(n) in policy["test_overlaps"]:
            overlap = policy["test_overlaps"][str(n)]
            q["overlap_review_class"] = "test_" + overlap["kind"]
            q["test_overlap_qids"] = [
                f"CAND-{lang}-{number:03d}"
                for number in overlap["candidate_numbers"]
                for lang in ("FR", "EN", "AR")
            ]
        if n in number_groups:
            name, group = number_groups[n]
            assert q["source_doc_ids"] == [group["doc_id"]]
            q["brochure_group"] = name
            q["split_group"] = "PILOT40-BROCHURE-" + group["doc_id"]
            q["overlap_review_class"] = (
                "no_dev_calibration_test_overlap_reported_by_wiem"
            )
            candidate = dict(q)
            candidate["semantic_intent_group"] = q["intent_group"]
            # The current M1 loader uses intent_group as its split grouping key.
            candidate["intent_group"] = q["split_group"]
            candidate["negative_source_policy"] = policy["negative_pool"]
            candidates.append(candidate)
        assert q["human_review_status"] == "pending"
        assert not any(
            q[k]
            for k in (
                "approved_for_training",
                "approved_for_calibration",
                "approved_for_final_test",
            )
        )
    assert len(candidates) == 12
    assert Counter(q["intent_group"] for q in candidates) == {
        "PILOT40-BROCHURE-" + doc: 3 for doc in allowed
    }
    # Concrete leakage regressions: held-out/test/unknown/positive sources are denied.
    assert negative_source_allowed("DOC010", ["DOC009", "DOC010"], ["DOC009"], policy)
    assert not negative_source_allowed(
        "DOC005", ["DOC009", "DOC005"], ["DOC009"], policy
    )
    assert not negative_source_allowed("DOC010", ["DOC009"], ["DOC009"], policy)
    assert not negative_source_allowed(
        "DOC009", ["DOC009", "DOC010"], ["DOC009"], policy
    )
    assert not negative_source_allowed(
        "UNKNOWN", ["DOC009", "DOC010"], ["DOC009"], policy
    )
    assert all(
        not negative_source_allowed(doc, allowed, ["DOC009"], policy)
        for doc in splits["test_reserved"]
    )
    return policy, candidates
