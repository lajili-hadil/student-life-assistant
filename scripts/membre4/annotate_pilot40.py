"""Build and verify the source-grounded 40-question pilot, without approving it."""

import csv
import hashlib
import json
import unicodedata
from collections import Counter
from pathlib import Path

from pilot40_usage_review import apply_review
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
LOT = DATA / "question_bank/annotated_pilot_40_2026-12-04"


def read_rows(path):
    return [
        json.loads(s)
        for s in path.read_text(encoding="utf-8-sig").splitlines()
        if s.strip()
    ]


def norm(text):
    return " ".join(unicodedata.normalize("NFKC", text).split())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def json_file(path, value):
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )


def frozen_data():
    return {
        p.relative_to(ROOT).as_posix(): digest(p)
        for folder in (DATA / "corpus", DATA / "evaluation", DATA / "training")
        for p in folder.rglob("*")
        if p.is_file()
    }


def main():
    existing_table = LOT / "TABLEAU_RELECTURE_40.csv"
    if existing_table.exists():
        with existing_table.open(encoding="utf-8-sig", newline="") as f:
            existing_reviews = list(csv.DictReader(f, delimiter=";"))
        if any(
            r.get("avis_reponse_humain")
            or r.get("relecteur_reponse")
            or r.get("date_relecture_reponse")
            for r in existing_reviews
        ):
            raise RuntimeError(
                "Archiver et intégrer la nouvelle relecture des réponses avant de régénérer le tableau."
            )
    unchanged = frozen_data()
    parents = {q["qid"]: q for q in read_rows(LOT / "parent_questions_40.jsonl")}
    decisions = read_rows(LOT / "annotation_decisions_40.jsonl")
    assert len(parents) == len(decisions) == len({q["qid"] for q in decisions}) == 40
    sources = {
        s["doc_id"]: s
        for s in json.loads((DATA / "corpus/manifest.json").read_text(encoding="utf-8"))
    }
    pages = {
        (p["doc_id"], p["page"]): p
        for p in read_rows(DATA / "corpus/pages_review.jsonl")
    }
    splits = json.loads(
        (DATA / "evaluation/split_manifest.json").read_text(encoding="utf-8")
    )
    snapshot = json.loads(
        (DATA / "corpus/corpus_snapshot.json").read_text(encoding="utf-8")
    )
    used = {e["doc_id"] for d in decisions for e in d["evidence"]}
    original_text = {}
    for doc in used:
        source = sources[doc]
        path = DATA / source["file"]
        assert digest(path) == source["sha256"], doc
        original_text[doc] = (
            [p.extract_text() for p in PdfReader(path).pages]
            if path.suffix.lower() == ".pdf"
            else [path.read_text(encoding="utf-8-sig")]
        )
    rows = []
    for number, decision in enumerate(decisions, 1):
        parent = parents[decision["qid"]]
        evidence = decision["evidence"]
        doc_ids = sorted({e["doc_id"] for e in evidence})
        roles = sorted(
            {
                role
                for role in ("train", "validation", "dev_calibration", "test_reserved")
                if set(doc_ids) & set(splits[role])
            }
        )
        if "test_reserved" in roles:
            route = "reserved_source_exploratory_only_no_training_or_calibration"
        elif "dev_calibration" in roles:
            route = (
                "dev_calibration_source_no_training_do_not_modify_frozen_calibration"
            )
        else:
            assert set(roles) == {"train"}
            route = "training_candidate_after_human_review_and_intent_group_check"
        proofs = []
        for item in evidence:
            page = pages[item["doc_id"], item["page"]]
            assert norm(item["quote"]) in norm(page["text"]), (
                decision["qid"],
                "corpus quote",
            )
            assert norm(item["quote"]) in norm(
                original_text[item["doc_id"]][item["page"] - 1]
            ), (decision["qid"], "original source quote")
            assert page["content_usable"] is True
            proofs.append(
                item
                | {
                    "source_sha256": sources[item["doc_id"]]["sha256"],
                    "source_file": "data/" + sources[item["doc_id"]]["file"],
                    "source_url": sources[item["doc_id"]]["source_url"],
                    "locator_kind": page["locator_kind"],
                    "source_locator": page["source_locator"],
                }
            )
        gold = [
            {"doc_id": d, "page": p}
            for d, p in sorted({(e["doc_id"], e["page"]) for e in evidence})
        ]
        rows.append(
            {
                "pilot_number": number,
                "qid": parent["qid"],
                "question": parent["question"],
                "language": parent["language"],
                "category": parent["category"],
                "intent_group": decision["intent_group"],
                "answerable": True,
                "reference_answer": decision["reference_answer"],
                "gold_pages": gold,
                "evidence": proofs,
                "source_doc_ids": doc_ids,
                "source_split_roles": roles,
                "recommended_route": route,
                "corpus_id": snapshot["review_corpus_id"],
                "snapshot": "review",
                "scope": "answer_supported_by_supplied_document_editions_not_live_website_validation",
                "annotation_reason": "Réponse proposée après lecture du corpus fourni ; citations retrouvées dans le corpus et les fichiers source originaux. La description Expected_information n’a pas été utilisée comme réponse.",
                "source_versions": {doc: sources[doc]["version"] for doc in doc_ids},
                "source_warnings": {
                    doc: sources[doc].get("warning") for doc in doc_ids
                },
                "submitted_answerability": parent["submitted_answerability"],
                "label_review_status": "proposed_after_source_review_not_human_approved",
                "origin": "user_supplied_question_ai_assisted_annotation",
                "annotation_date": "2026-12-04",
                "human_review_status": "pending",
                "reviewer": None,
                "review_date": None,
                "approved_for_training": False,
                "approved_for_calibration": False,
                "approved_for_final_test": False,
                "split": "annotation_pilot_not_assigned_to_training_or_evaluation",
                "existing_lexical_matches": parent["existing_lexical_matches"],
                "source_records": parent["source_records"],
                "review_actions": [
                    "Valider la réponse complète et sa langue",
                    "Confirmer le périmètre et la version documentaire",
                    "Grouper toutes les traductions/paraphrases d’intention dans un seul split",
                    "Respecter la route indiquée ; ne pas modifier les 90 du test ou la calibration figée",
                ],
            }
        )
    usage_policy, training_candidates = apply_review(LOT, rows, splits)
    if usage_policy:
        (LOT / "training_candidates_12_A_RELIRE.jsonl").write_text(
            "".join(
                json.dumps(q, ensure_ascii=False) + "\n" for q in training_candidates
            ),
            encoding="utf-8",
            newline="\n",
        )
    assert Counter(q["language"] for q in rows) == {"fr": 14, "en": 13, "ar": 13}
    assert all(q["question"] == parents[q["qid"]]["question"] for q in rows)
    assert all(
        q["reference_answer"].strip() and q["evidence"] and q["gold_pages"]
        for q in rows
    )
    assert all(
        not q["approved_for_training"]
        and not q["approved_for_calibration"]
        and not q["approved_for_final_test"]
        for q in rows
    )
    target = LOT / "questions_40_A_RELIRE.jsonl"
    target.write_text(
        "".join(json.dumps(q, ensure_ascii=False) + "\n" for q in rows),
        encoding="utf-8",
        newline="\n",
    )
    assert read_rows(target) == rows
    with (LOT / "TABLEAU_RELECTURE_40.csv").open(
        "w", encoding="utf-8-sig", newline=""
    ) as f:
        fields = [
            "pilot_number",
            "qid",
            "language",
            "category",
            "question",
            "reference_answer",
            "gold_pages",
            "preuves",
            "source_versions",
            "recommended_route",
            "avis_humain",
            "relecteur",
            "date_relecture",
            "portee_avis",
            "avis_reponse_humain",
            "relecteur_reponse",
            "date_relecture_reponse",
        ]
        writer = csv.DictWriter(f, fields, delimiter=";", lineterminator="\n")
        writer.writeheader()
        for q in rows:
            row = {k: q[k] for k in fields if k in q}
            for k in ("gold_pages", "source_versions"):
                row[k] = json.dumps(row[k], ensure_ascii=False)
            row["preuves"] = "\n".join(
                f"{e['doc_id']} emplacement {e['page']} ({e['locator_kind']}) : {e['quote']}"
                for e in q["evidence"]
            )
            if q.get("usage_review"):
                review = q["usage_review"]
                row.update(
                    avis_humain=review["comment"],
                    relecteur=review["reviewer"],
                    date_relecture=review["date"],
                    portee_avis=review["scope"],
                )
            writer.writerow(row)
    reader = [
        "# Relecture des 40 questions annotées",
        "",
        "Origine des annotations : assistance IA. Relecture humaine en attente. Réponses limitées aux éditions documentaires citées ; aucun usage training/calibration/test approuvé.",
        "",
    ]
    for q in rows:
        reader.extend(
            [
                f"## {q['pilot_number']:02d} — {q['language'].upper()} — {q['qid']}",
                "",
                q["question"],
                "",
                "**Réponse proposée :** " + q["reference_answer"],
                "",
                "**Usage à examiner :** `" + q["recommended_route"] + "`",
                "",
                "**Éditions :** "
                + json.dumps(q["source_versions"], ensure_ascii=False),
                "",
            ]
        )
        for e in q["evidence"]:
            reader.extend(
                [
                    f"**Preuve {e['doc_id']}, emplacement {e['page']} ({e['locator_kind']})** — [{Path(e['source_file']).name}](../../../{e['source_file']})",
                    "",
                    "> " + e["quote"],
                    "",
                ]
            )
        if q.get("usage_review"):
            review = q["usage_review"]
            reader.extend(
                [
                    f"**Avis Wiem — recoupements/usages ({review['date']}) :** "
                    + review["comment"],
                    "",
                ]
            )
        if q.get("source_applicability_review_status"):
            reader.extend(
                [
                    "**À confirmer :** l’application de l’article 14 du règlement général au cycle préparatoire (question 8).",
                    "",
                ]
            )
        reader.extend(
            [
                "**Relecture des réponses/langues :** à compléter dans les colonnes avis_reponse_humain / relecteur_reponse / date_relecture_reponse du CSV ; l’avis Wiem porte sur les recoupements et usages.",
                "",
            ]
        )
    (LOT / "RELECTURE_40.md").write_text(
        "\n".join(reader), encoding="utf-8", newline="\n"
    )
    with (LOT / "TABLEAU_RELECTURE_40.csv").open(encoding="utf-8-sig", newline="") as f:
        exported = list(csv.DictReader(f, delimiter=";"))
    assert len(exported) == 40
    assert [(q["qid"], q["question"], q["reference_answer"]) for q in rows] == [
        (q["qid"], q["question"], q["reference_answer"]) for q in exported
    ]
    assert unchanged == frozen_data(), "An active split or corpus was changed"
    report = {
        "total": 40,
        "by_language": dict(Counter(q["language"] for q in rows)),
        "by_category": dict(Counter(q["category"] for q in rows)),
        "intent_groups": len({q["intent_group"] for q in rows}),
        "by_route": dict(Counter(q["recommended_route"] for q in rows)),
        "source_count": len(used),
        "sources": {
            doc: {
                k: sources[doc][k] for k in ("file", "version", "sha256", "source_url")
            }
            for doc in sorted(used)
        },
        "verified_literal_quotes": sum(len(q["evidence"]) for q in rows),
        "pdf_visual_review": "Brochures DOC009-012 and clubs DOC008 p1 inspected in this task; DOC002/DOC003 and DOC004 relevant pages reviewed earlier in the same conversation; originals unchanged.",
        "original_questions_unchanged": True,
        "all_labels_positive_with_document_evidence": True,
        "all_approvals_false": True,
        "human_review_complete": False,
        "usage_review_complete": bool(usage_policy),
        "usage_review_source": usage_policy["review_source"] if usage_policy else None,
        "training_brochure_groups": usage_policy["training_source_groups"]
        if usage_policy
        else None,
        "dev_calibration_overlap_counts": {
            k: len(v) for k, v in usage_policy["dev_calibration_overlaps"].items()
        }
        if usage_policy
        else None,
        "test_overlap_pilot_numbers": sorted(
            int(n) for n in usage_policy["test_overlaps"]
        )
        if usage_policy
        else [],
        "source_applicability_review_pending": usage_policy[
            "applicability_review_required"
        ]
        if usage_policy
        else [],
        "negative_guard_available_but_m1_integration_pending": bool(usage_policy),
        "corpus_snapshot": snapshot["review_corpus_id"],
        "core_calibration_not_used_as_evaluation": True,
        "protected_file_sha256": unchanged,
        "annotations_sha256": digest(target),
        "limitations": [
            "Purposive documented selection, not a balanced benchmark or a refusal-calibration set",
            "No claim that all 40 are eligible for training; reserved-source and DEV/calibration routes are excluded",
            "Not 40 independent intents; translations and paraphrases share intent_group",
            "No live website verification; preserve document versions, especially clubs 2025-2026 and the 2018 regulation excerpt",
        ],
    }
    json_file(LOT / "AUDIT_40.json", report)
    print(
        json.dumps(
            {
                k: report[k]
                for k in (
                    "total",
                    "by_language",
                    "intent_groups",
                    "by_route",
                    "source_count",
                    "verified_literal_quotes",
                    "human_review_complete",
                )
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
