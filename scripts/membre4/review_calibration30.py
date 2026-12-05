"""Prepare an AI technical review and a blank joint-human sign-off worksheet."""

import csv
import hashlib
import json
import re
import subprocess
import unicodedata
from collections import Counter
from pathlib import Path

from calibration_integrity import verify_joint_approval
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[2]
LOT = ROOT / "data/evaluation/calibration/v1_r2"
OUT = ROOT / "docs/membre4/calibration_review_2026-12-05"
REFUSALS = {
    "CAL-FR-006": "Les instructions décrivent le dépôt de la fiche et la récupération de l’affectation, mais aucun délai de délivrance en jours n’est indiqué. Ce délai doit être confirmé par l’administration.",
    "CAL-FR-007": "Les documents prévoient les dates de début et de fin du stage, mais ne fixent aucune durée minimale obligatoire pour le stage technicien. Je ne peux pas donner une durée minimale à partir de ce corpus.",
    "CAL-FR-008": "Le document précise que la lettre est délivrée une seule fois, mais ne décrit pas la procédure en cas de perte. Il faut demander à l’administration la démarche de remplacement ; cette absence de procédure ne prouve pas qu’un remplacement est impossible.",
    "CAL-FR-009": "Le formulaire comporte le nom de la société, mais les documents ne décrivent pas de correction après émission de l’affectation. La démarche doit être confirmée par l’administration.",
    "CAL-FR-010": "Les instructions demandent de présenter la fiche à ESPRIM, sans préciser si un dépôt exclusivement par e-mail est accepté. Je ne peux donc ni confirmer ni exclure cette possibilité à partir des documents fournis.",
    "CAL-EN-006": "The documents require an internship report but do not specify a maximum page count. The permitted length must be confirmed with the administration.",
    "CAL-EN-007": "The documents require an internship journal but do not supply a journal template or formatting requirements. I cannot identify a required template from this corpus.",
    "CAL-EN-008": "The form provides for a signature and company stamp, but the documents do not say whether electronic signatures are accepted or rejected. This needs confirmation from the administration.",
    "CAL-EN-009": "The documents describe the internship procedure but do not specify whether a fully remote internship is permitted. I cannot confirm eligibility for remote work from this corpus.",
    "CAL-EN-010": "The PFE document includes a topic-proposal form but does not identify the person or body giving final academic approval. A company representative named on the form is not evidence of the academic approval authority.",
    "CAL-AR-006": "الوثائق تشرح الإجراءات العامة لمشروع ختم الدراسة، لكنها لا تحدد شروط إنجازه في فرنسا. يلزم تأكيد هذه الشروط من الإدارة، ولا يمكن استنتاجها من هذا الملف وحده.",
    "CAL-AR-007": "الاستمارة تطلب تاريخي البداية والنهاية المتوقعين للمشروع، لكنها لا تحدد آخر مهلة لإيداع الموضوع لسنة 2027. يلزم الحصول على رزنامة رسمية تخص تلك السنة.",
    "CAL-AR-008": "وثائق التربص لا توضح تغطية تأمين الطالب أو الجهة التي تتكفل بها. لا يمكنني تأكيد وجود هذه التغطية أو نفيها انطلاقاً من هذا الملف.",
    "CAL-AR-009": "تطلب الوثيقة تسليم تقرير التربص بعد انتهاء التربص، لكنها لا تحدد آخر أجل دقيق للإيداع. يلزم تأكيد هذا الأجل من الإدارة.",
    "CAL-AR-010": "لا تحدد الوثائق مبلغاً أدنى لمنحة التربص ولا تفرض فيها أجراً معيناً. لذلك لا يمكنني إعطاء مبلغ أو استنتاج وجود إلزام بالدفع من هذا الملف.",
}
CONTEXTS = {
    "CAL-FR-006": [("DOC002", 3, "Présenter la Fiche d’Accord de Stage l’ESPRIM")],
    "CAL-FR-007": [
        ("DOC002", 2, "Période du stage Du"),
        ("DOC002", 3, "stages de perfectionnement (Ouvrier ou technicien)."),
    ],
    "CAL-FR-008": [
        ("DOC002", 3, "Noter que cette lettre n’est délivrée qu’une seule fois.")
    ],
    "CAL-FR-009": [("DOC002", 2, "Nom de l’entreprise")],
    "CAL-FR-010": [("DOC002", 3, "Présenter la Fiche d’Accord de Stage l’ESPRIM")],
    "CAL-EN-006": [
        ("DOC002", 3, "une Attestation de stage, un journal et un rapport de stage.")
    ],
    "CAL-EN-007": [
        ("DOC002", 3, "une Attestation de stage, un journal et un rapport de stage.")
    ],
    "CAL-EN-008": [("DOC002", 2, "Date, Signature et cachet de l’entreprise")],
    "CAL-EN-009": [("DOC002", 3, "INSTRUCTIONS POUR LES STAGES D’ETE")],
    "CAL-EN-010": [
        ("DOC003", 3, "FICHE DE PROPOSITION DE SUJET DE PROJET DE FIN D’ETUDES")
    ],
    "CAL-AR-006": [("DOC003", 1, "INSTRUCTIONS POUR LES PROJETS DE FIN D’ETUDES")],
    "CAL-AR-007": [
        ("DOC003", 3, "Date de début prévue"),
        ("DOC003", 3, "Date de fin prévue"),
    ],
    "CAL-AR-008": [("DOC002", 3, "INSTRUCTIONS POUR LES STAGES D’ETE")],
    "CAL-AR-009": [
        ("DOC002", 3, "une Attestation de stage, un journal et un rapport de stage.")
    ],
    "CAL-AR-010": [("DOC002", 2, "Période du stage Du")],
}


def norm(text):
    return " ".join(unicodedata.normalize("NFKC", text).split())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def frozen_files():
    return {
        p.relative_to(ROOT).as_posix(): sha(p)
        for folder in (
            ROOT / "data/corpus",
            ROOT / "data/evaluation",
            ROOT / "data/training",
        )
        for p in folder.rglob("*")
        if p.is_file()
    }


def main():
    snapshot_path = LOT / "corpus_snapshot.json"
    current_snapshot = json.loads(snapshot_path.read_text(encoding="utf-8"))
    if current_snapshot.get("approved_for_calibration") is True:
        approved_rows = [
            json.loads(s)
            for s in (LOT / "calibration_annotations.jsonl")
            .read_text(encoding="utf-8")
            .splitlines()
            if s.strip()
        ]
        verify_joint_approval(ROOT, approved_rows, current_snapshot)
        with (OUT / "PV_RELECTURE_COMMUNE_A_COMPLETER.csv").open(
            encoding="utf-8-sig", newline=""
        ) as f:
            signed_rows = list(csv.DictReader(f, delimiter=";"))
        assert len(signed_rows) == 30
        assert all(
            r["avis_achref"] == "Approuvé par Achref"
            and r["avis_wiem"] == "Approuvé par Wiem"
            and r["decision_commune"] == "Approuvé pour calibration"
            and r["date_validation"] == "2026-12-05"
            for r in signed_rows
        )
        print(
            "Joint approval and completed PV verified; approved review artifacts preserved without regeneration."
        )
        return
    before = frozen_files()
    OUT.mkdir(parents=True, exist_ok=True)
    approval_path = OUT / "APPROBATION_ACHREF.json"
    approval = (
        json.loads(approval_path.read_text(encoding="utf-8"))
        if approval_path.exists()
        else None
    )
    if approval:
        assert approval["status"] == "approved_individually"
        assert approval["annotation_sha256"] == sha(
            LOT / "calibration_annotations.jsonl"
        )
    worksheet = OUT / "PV_RELECTURE_COMMUNE_A_COMPLETER.csv"
    if worksheet.exists():
        with worksheet.open(encoding="utf-8-sig", newline="") as f:
            existing = list(csv.DictReader(f, delimiter=";"))
        if any(
            r.get(k)
            for r in existing
            for k in (
                "avis_wiem",
                "date_avis_wiem",
                "date_validation",
                "decision_commune",
            )
        ):
            raise RuntimeError(
                "Le procès-verbal a été rempli : archiver la version avant régénération."
            )
        if any(
            r.get("avis_achref")
            and (
                not approval
                or r["avis_achref"] != "Approuvé par Achref"
                or r.get("date_avis_achref") != approval["approved_on"]
            )
            for r in existing
        ):
            raise RuntimeError(
                "Avis Achref différent du registre signé par instruction : archiver avant régénération."
            )
    rows = [
        json.loads(s)
        for s in (LOT / "calibration_annotations.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
    ]
    snapshot = json.loads((LOT / "corpus_snapshot.json").read_text(encoding="utf-8"))
    assert len(rows) == len({q["qid"] for q in rows}) == 30
    if approval:
        assert approval["qids"] == [q["qid"] for q in rows]
    assert Counter((q["language"], q["answerable"]) for q in rows) == {
        (l, a): 5 for l in ("fr", "en", "ar") for a in (True, False)
    }
    assert all(
        q["approved_for_calibration"] is False and q["human_review_status"] == "pending"
        for q in rows
    )
    texts = {}
    documents = {}
    for entry in snapshot["documents"]:
        path = ROOT / entry["file"]
        assert sha(path) == entry["sha256"]
        assert (
            subprocess.check_output(
                ["git", "show", f"{snapshot['git_commit']}:{entry['file']}"], cwd=ROOT
            )
            == path.read_bytes()
        )
        texts[entry["source_id"]] = [
            page.extract_text() for page in PdfReader(path).pages
        ]
        documents[entry["source_id"]] = entry
    assert sum(map(len, texts.values())) == 6
    review = []
    for q in rows:
        qid = q["qid"]
        if q["answerable"]:
            assert q["reference_answer"] and q["evidence"]
            for e in q["evidence"]:
                assert norm(e["quote"]) in norm(texts[e["doc_id"]][e["page"] - 1])
            context = []
            suggested = q["reference_answer"]
            conclusion = "Réponse et portée soutenues par la source citée ; label proposé à conserver."
        else:
            assert (
                q["reference_answer"] is None
                and not q["gold_pages"]
                and not q["evidence"]
            )
            suggested = REFUSALS[qid]
            context = [
                {
                    "doc_id": d,
                    "page": p,
                    "quote": t,
                    "role": "related_context_not_gold_evidence",
                }
                for d, p, t in CONTEXTS[qid]
            ]
            for e in context:
                assert norm(e["quote"]) in norm(texts[e["doc_id"]][e["page"] - 1])
            conclusion = "Sujet présent mais information demandée absente des six pages relues ; label refus proposé à conserver."
        assert q["language"] != "ar" or not re.search("[A-Za-z]", suggested)
        review.append(
            {
                "qid": qid,
                "language": q["language"],
                "question": q["question"],
                "answerable": q["answerable"],
                "reference_answer": q["reference_answer"],
                "gold_pages": q["gold_pages"],
                "evidence": q["evidence"],
                "review_suggested_response": suggested,
                "annotation_reason": q["annotation_reason"],
                "context_snippets_not_gold": context,
                "technical_conclusion": conclusion,
                "technical_reviewer": "Codex (IA)",
                "technical_review_date": "2026-12-05",
                "human_joint_review_status": "pending",
                "achref_individual_approval": {
                    "status": "approved_individually",
                    "date": approval["approved_on"],
                    "record": "APPROBATION_ACHREF.json",
                }
                if approval
                else None,
                "changes_to_canonical_annotation": False,
            }
        )
    (OUT / "REVUE_TECHNIQUE_30.jsonl").write_text(
        "".join(json.dumps(q, ensure_ascii=False) + "\n" for q in review),
        encoding="utf-8",
        newline="\n",
    )
    columns = [
        "qid",
        "language",
        "question",
        "answerable",
        "reponse_ou_refus_propose_pour_relecture",
        "gold_pages",
        "preuves_positives",
        "contexte_non_gold",
        "motif",
        "avis_technique_IA",
        "avis_achref",
        "date_avis_achref",
        "avis_wiem",
        "date_avis_wiem",
        "decision_commune",
        "date_validation",
    ]
    with worksheet.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, columns, delimiter=";", lineterminator="\n")
        writer.writeheader()
        for q in review:
            writer.writerow(
                {
                    "qid": q["qid"],
                    "language": q["language"],
                    "question": q["question"],
                    "answerable": q["answerable"],
                    "reponse_ou_refus_propose_pour_relecture": q[
                        "review_suggested_response"
                    ],
                    "gold_pages": json.dumps(q["gold_pages"], ensure_ascii=False),
                    "preuves_positives": json.dumps(q["evidence"], ensure_ascii=False),
                    "contexte_non_gold": json.dumps(
                        q["context_snippets_not_gold"], ensure_ascii=False
                    ),
                    "motif": q["annotation_reason"],
                    "avis_technique_IA": q["technical_conclusion"],
                    "avis_achref": "Approuvé par Achref" if approval else "",
                    "date_avis_achref": approval["approved_on"] if approval else "",
                }
            )
    lines = [
        "# Les 30 questions : réponses, preuves et refus proposés",
        "",
        "Relecture technique par Codex (IA), 5 décembre 2026. Aucun label, réponse, citation ou statut du lot canonique n’a été modifié. La décision commune reste à consigner dans le CSV.",
        "",
        "Les 15 réponses positives reprennent la référence. Pour les 15 refus, le texte ci-dessous est seulement une proposition de formulation pour la discussion : reference_answer reste null, gold_pages et evidence restent vides dans le lot canonique. Un extrait de contexte n’est pas une preuve positive de réponse.",
        "",
    ]
    for i, q in enumerate(review, 1):
        lines.extend(
            [
                f"## {i:02d} — {q['qid']} — {q['language'].upper()}",
                "",
                q["question"],
                "",
                "**Réponse attendue / refus proposé pour discussion :** "
                + q["review_suggested_response"],
                "",
                "**Conclusion technique IA :** " + q["technical_conclusion"],
                "",
                "**Motif :** " + q["annotation_reason"],
                "",
            ]
        )
        for e in q["evidence"] + q["context_snippets_not_gold"]:
            role = (
                "preuve positive" if q["answerable"] else "contexte seulement, non gold"
            )
            file = documents[e["doc_id"]]["file"]
            lines.extend(
                [
                    f"**{e['doc_id']} p{e['page']} — {role}** — [{Path(file).name}](../../../{file})",
                    "",
                    "> " + e["quote"],
                    "",
                ]
            )
        lines.extend(
            [
                (
                    f"**Avis Achref :** approuvé sur instruction explicite le {approval['approved_on']}. Avis final Wiem et décision commune à compléter."
                    if approval
                    else "**Avis Achref / Wiem et décision commune :** à compléter dans le procès-verbal."
                ),
                "",
            ]
        )
    (OUT / "QUESTIONS_REPONSES_PREUVES_30.md").write_text(
        "\n".join(lines), encoding="utf-8", newline="\n"
    )
    for target in re.findall(r"\]\(([^)]+)\)", "\n".join(lines)):
        assert (OUT / target).resolve().is_file(), target
    assert before == frozen_files()
    summary = {
        "date": "2026-12-05",
        "reviewer": "Codex (IA)",
        "reviewed_questions": 30,
        "answerable": 15,
        "near_refusals": 15,
        "verified_positive_citations": sum(len(q["evidence"]) for q in rows),
        "physical_pages_reviewed": 6,
        "annotation_file_sha256": sha(LOT / "calibration_annotations.jsonl"),
        "source_reference_commit": snapshot["git_commit"],
        "review_basis_develop_commit": "54ed1746f6fdd2967442646cc0e6105ee25f95a1",
        "labels_changed": 0,
        "canonical_files_changed": 0,
        "approved_for_calibration": False,
        "joint_human_review_complete": False,
        "achref_individual_approval_recorded": bool(approval),
        "achref_approval_date": approval["approved_on"] if approval else None,
        "wiem_final_approval_recorded": False,
        "index_status": snapshot["calibration_index"]["status"],
        "protected_file_sha256": before,
        "points_to_confirm_with_humans": [
            "Absence d’information ne signifie pas interdiction (perte, signature électronique, e-mail, télétravail, assurance).",
            "Délais et durée minimale non documentés : DEV019/DEV020 restent prioritaires si le corpus change.",
            "Conserver la distinction entre l’autorité académique validant un sujet et le responsable entreprise / jury de soutenance.",
            "DOC003 p1 nomme fiche d’accord ce que la p3 intitule fiche de proposition ; ne pas déduire une procédure non écrite.",
        ],
        "limitations": [
            "Corpus limité à DOC002/DOC003, indépendamment du reste des documents du projet.",
            "12 mentions été dans les positives et 11 dans les refus ; intentions non appariées entre langues.",
            "Cette relecture IA ne remplace pas la validation commune Achref/Wiem.",
        ],
    }
    (OUT / "BILAN_TECHNIQUE.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    with worksheet.open(encoding="utf-8-sig", newline="") as f:
        exported = list(csv.DictReader(f, delimiter=";"))
    assert len(exported) == 30 and all(
        not r[k]
        for r in exported
        for k in ("avis_wiem", "date_avis_wiem", "decision_commune", "date_validation")
    )
    assert all(
        r["avis_achref"] == ("Approuvé par Achref" if approval else "")
        and r["date_avis_achref"] == (approval["approved_on"] if approval else "")
        for r in exported
    )
    print(
        f"Reviewed 30 questions and 18 citations; canonical annotations unchanged. Achref approval recorded: {bool(approval)}; Wiem final sign-off pending."
    )


if __name__ == "__main__":
    main()
