"""Record the reported school approval and the assistant's distinct 90-question review."""

import csv
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
DATE = "2026-11-23"


def readl(path):
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def write_json(path, value):
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def write_jsonl(path, rows):
    path.write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows),
        encoding="utf-8",
    )


def write_csv(path, rows):
    fields = list(dict.fromkeys(key for row in rows for key in row))
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {
                    key: json.dumps(value, ensure_ascii=False)
                    if isinstance(value, (dict, list))
                    else value
                    for key, value in row.items()
                }
            )


def main():
    approval = json.loads(
        (DATA / "provenance/validation_ecole_2026-11-23.json").read_text(
            encoding="utf-8"
        )
    )
    sources = json.loads((DATA / "corpus/manifest.json").read_text(encoding="utf-8"))
    expected_hashes = approval["source_sha256"]
    for source in sources:
        if (
            source["doc_id"] in expected_hashes
            and source["sha256"] != expected_hashes[source["doc_id"]]
        ):
            raise ValueError(
                "Source changed since school confirmation: " + source["doc_id"]
            )
    for source in sources:
        if source["doc_id"] == "FORM001":
            continue
        source["status"] = "validated"
        source["school_validation_status"] = "school_confirmation_reported_by_user"
        source["school_validation_reported_by"] = approval["reported_by"]
        source["school_validation_reported_on"] = approval["reported_on"]
        source["school_validation_evidence"] = (
            "provenance/validation_ecole_2026-11-23.json"
        )
        source["verification_basis"] = (
            "Validation de l'école confirmée par Achref le 2026-11-23; dates et réserves textuelles de l'édition conservées."
        )
        source["written_school_validation_available"] = False
        if source["doc_id"] == "DOC006":
            source["warning"] = (
                "Présentation ESPRIT du 23 octobre 2024; périmètre ESPRIM validé par l'école selon Achref. Les offres et modalités indicatives de l'édition ne sont pas redatées automatiquement."
            )
        if source["doc_id"] in {"DOC007", "DOC008"}:
            source["warning"] = (
                "Source clubs validée par l'école selon Achref. Conserver la période imprimée 2025-2026 et ne pas transformer les événements historiques en événements futurs."
            )
        # No automatic change to index_default: that would silently change Wiem's indexed corpus.
    write_json(DATA / "corpus/manifest.json", sources)
    write_csv(DATA / "registre_sources.csv", sources)
    by_id = {source["doc_id"]: source for source in sources}
    for name in ("pages.jsonl", "pages_core.jsonl", "pages_review.jsonl"):
        path = DATA / "corpus" / name
        rows = readl(path)
        for row in rows:
            source = by_id[row["doc_id"]]
            if "school_validation_status" in source:
                row["status"] = source["status"]
                row["verification_status"] = source["verification_basis"]
                row["school_validation_status"] = source["school_validation_status"]
                row["warning"] = source["warning"]
        write_jsonl(path, rows)
    review_path = DATA / "provenance/validation_sources_A_COMPLETER.csv"
    with review_path.open(encoding="utf-8-sig", newline="") as stream:
        reviews = list(csv.DictReader(stream))
    for row in reviews:
        if row["doc_id"] != "FORM001":
            row["source_review_status"] = "school_confirmation_reported_by_Achref"
            row["reviewer"] = "École, confirmation rapportée par Achref"
            row["reviewed_on"] = DATE
    write_csv(review_path, reviews)
    write_csv(DATA / "provenance/validation_sources.csv", reviews)
    snapshot_path = DATA / "corpus/corpus_snapshot.json"
    snapshot = json.loads(snapshot_path.read_text(encoding="utf-8"))
    snapshot["school_validation_status"] = "confirmed_as_reported_by_Achref_2026-11-23"
    snapshot["production_status"] = (
        "source_approval_reported; expanded_index_and_refusal_threshold_not_yet_frozen"
    )
    write_json(snapshot_path, snapshot)

    procedures_path = DATA / "content/procedures.json"
    procedures = json.loads(procedures_path.read_text(encoding="utf-8"))
    for procedure in procedures:
        procedure["school_validation_status"] = (
            "confirmed_as_reported_by_Achref_2026-11-23"
        )
        procedure["status"] = "school_validation_reported"
        if procedure["procedure_id"] == "PROC004":
            procedure["scope"] = (
                "Présentation ESPRIT du 23 octobre 2024; usage ESPRIM confirmé par l'école selon Achref; modalités et dates de l'édition conservées."
            )
    write_json(procedures_path, procedures)
    markdown = [
        "# Procédures documentées",
        "",
        "Validation de l'école confirmée par Achref le 23 novembre 2026. Les étapes restent celles des sources citées; les informations absentes ne sont pas inventées.",
        "",
    ]
    for procedure in procedures:
        markdown += [
            "## " + procedure["title"],
            "",
            "Périmètre : " + procedure["scope"],
            "",
            "Pièces : " + "; ".join(procedure["pieces"]),
            "",
        ]
        markdown += [
            f"{step['order']}. {step['action']} ({step['source']['doc_id']}, page {step['source']['page']})"
            for step in procedure["steps"]
        ]
        markdown += [
            "",
            "Informations non précisées dans les fichiers : "
            + "; ".join(procedure["unknown"]),
            "",
        ]
    (DATA / "content/procedures.md").write_text("\n".join(markdown), encoding="utf-8")
    clubs_path = DATA / "content/clubs.json"
    clubs = json.loads(clubs_path.read_text(encoding="utf-8"))
    for club in clubs:
        club["school_validation_status"] = "confirmed_as_reported_by_Achref_2026-11-23"
        club["current_status"] = (
            "source_validated_by_school_as_reported; original_period_2025_2026_preserved"
        )
    write_json(clubs_path, clubs)
    write_csv(DATA / "content/clubs_a_confirmer.csv", clubs)

    folder = DATA / "evaluation/test/candidats_90_validation_humaine"
    rows = readl(folder / "questions_90_A_VALIDER.jsonl")
    replacements = {
        "CAND-AR-005": "تتم المصادقة على الوحدة بمعدل لا يقل عن 8 من 20 عندما يكون المعدل العام 10 من 20 على الأقل. أما المشاريع فتتطلب 10 من 20 على الأقل.",
        "CAND-FR-011": "Non. La sortie n'est pas autorisée pendant les 30 premières minutes de l'épreuve.",
        "CAND-EN-011": "No. You must wait at least 30 minutes after the exam starts before leaving the room.",
        "CAND-FR-019": "Le tableau indique une durée de 7 heures pour cette épreuve.",
        "CAND-EN-019": "The table lists a duration of 7 hours for this examination.",
        "CAND-AR-019": "يذكر الجدول مدة 7 ساعات لهذا الاختبار.",
    }
    pages = {
        (row["doc_id"], row["page"]): row for row in readl(DATA / "corpus/pages.jsonl")
    }
    for row in rows:
        if row["qid"] in replacements:
            row["reference_answer"] = replacements[row["qid"]]
        row["assistant_review_status"] = (
            "reviewed_against_sources_and_trilingual_meaning"
        )
        row["assistant_review_date"] = DATE
        row["assistant_reviewer"] = "AI assistant, not a human reviewer"
        for proof in row["evidence"]:
            assert (
                proof["quote"]
                in re.sub(
                    r"\s+", " ", pages[proof["doc_id"], proof["page"]]["text"]
                ).strip()
            )
        assert (
            row["origin"] == "ai_assisted" and row["human_review_status"] == "pending"
        )
    assert len(rows) == 90 and sum(not row["answerable"] for row in rows) == 18
    content_keys = (
        "qid",
        "question",
        "language",
        "answerable",
        "gold_pages",
        "reference_answer",
        "evidence",
        "intent_group",
    )
    content_hash = hashlib.sha256(
        json.dumps(
            [{key: row[key] for key in content_keys} for row in rows],
            ensure_ascii=False,
            sort_keys=True,
        ).encode()
    ).hexdigest()
    previous_report = folder / "revue_assistant_90.json"
    if previous_report.exists():
        previous = json.loads(previous_report.read_text(encoding="utf-8"))
        if previous.get("question_content_sha256") not in {None, content_hash}:
            raise ValueError(
                "Questions changed after the recorded assistant review; a fresh review is required."
            )
    write_jsonl(folder / "questions_90_A_VALIDER.jsonl", rows)
    write_csv(folder / "questions_90_A_VALIDER.csv", rows)
    text = [
        "# 90 questions revues par l'assistant",
        "",
        "Les 90 formulations, réponses et traductions ont fait l'objet d'une revue assistée par IA. Les sources sont validées par l'école selon la confirmation d'Achref. Cette revue ne constitue pas une validation humaine des questions. Les 30 intentions sont traduites dans trois langues; les refus restent à confirmer sur le corpus effectivement indexé.",
        "",
    ]
    for language in ("fr", "en", "ar"):
        text += ["## " + language.upper(), ""]
        for row in rows:
            if row["language"] == language:
                text += [
                    "### " + row["qid"],
                    row["question"],
                    "",
                    "Réponse : "
                    + (
                        row["reference_answer"]
                        or "Information non documentée dans ce corpus; refus attendu."
                    ),
                    "",
                    "Preuves : " + json.dumps(row["gold_pages"], ensure_ascii=False),
                    "",
                    "Revue assistant effectuée. Validation humaine en attente.",
                    "",
                ]
    (folder / "QUESTIONS_90_A_RELIRE.md").write_text("\n".join(text), encoding="utf-8")
    report = {
        "reviewed_on": DATE,
        "review_type": "assistant_semantic_and_translation_review",
        "questions_reviewed": 90,
        "unique_intents_reviewed": 30,
        "positive_questions": 72,
        "provisional_refusals": 18,
        "corrected_reference_answers": sorted(replacements),
        "all_positive_quotes_present": True,
        "source_corpus_id": snapshot["review_corpus_id"],
        "reviewed_dataset_sha256": hashlib.sha256(
            (folder / "questions_90_A_VALIDER.jsonl")
            .read_text(encoding="utf-8")
            .encode("utf-8")
        ).hexdigest(),
        "dataset_hash_normalization": "UTF-8 text with universal newlines normalized to LF",
        "question_content_sha256": content_hash,
        "human_review_completed": False,
        "refusal_review": "No explicit answer identified for the six negative intents in the extracted corpus. No claim of a human corpus-wide absence audit.",
        "school_approval_is_distinct_from_question_approval": True,
    }
    write_json(folder / "revue_assistant_90.json", report)
    control_path = folder / "controle_qualite.json"
    control = json.loads(control_path.read_text(encoding="utf-8"))
    control["assistant_review_completed"] = True
    control["assistant_review_report"] = "revue_assistant_90.json"
    write_json(control_path, control)
    print(
        "School confirmation recorded; 90 questions reviewed by the assistant; human validation not fabricated."
    )


if __name__ == "__main__":
    main()
