"""Prepare the source policy registry and a separate provisional multilingual follow-up DEV set."""

from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path
from urllib.parse import quote

from src.evaluation.m4_eval import readl, validate_question

ROOT = Path(__file__).resolve().parents[2]
OUT = Path("data/evaluation/conversation/dev_followup_v1")
DOCS = Path("docs/membre4/integration_2026-12-09")
LANGS = ["fr", "en", "ar"]
BASE_COMMIT = "b3afc51"
APPROVED_CALIBRATION_PATH = Path("evaluation/calibration/v1_r2/calibration_annotations.jsonl")
CALIBRATION_SOURCE_IDS = frozenset({"DOC002", "DOC003"})


def load_approved_calibration(data_dir: str | Path) -> list[dict]:
    """Lot de calibration approuvé (v1_r2 core) uniquement, jamais les brouillons v2."""
    path = Path(data_dir).resolve() / APPROVED_CALIBRATION_PATH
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


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


def norm(text):
    return " ".join(text.split()).casefold()


def build(root=ROOT):
    out = root / OUT
    out.mkdir(parents=True, exist_ok=True)
    table = out / "RELECTURE_18_A_COMPLETER.csv"
    if table.exists():
        with table.open(encoding="utf-8-sig", newline="") as f:
            if any(any(r.get(k) for k in ["decision", "reviewer", "date", "comment"]) for r in csv.DictReader(f)):
                raise ValueError("Human annotations present: refusing to overwrite")
    manifest = {s["doc_id"]: s for s in json.loads((root / "data/corpus/manifest.json").read_text(encoding="utf-8"))}
    pages = {(p["doc_id"], p["page"]): p for p in readl(root / "data/corpus/pages_core.jsonl")}
    snapshot = json.loads((root / "data/corpus/corpus_snapshot.json").read_text(encoding="utf-8"))
    dev = {q["qid"]: q for q in readl(root / "data/evaluation/dev/questions_dev.jsonl")}
    cases = []

    def add(case_id, kind, first, initial_answers, followups, standalone, target_dev=None, pfe=False, refuse=False):
        evidence = dev[target_dev]["evidence"] if target_dev else []
        gold = dev[target_dev]["gold_pages"] if target_dev else []
        answer = dev[target_dev]["reference_answer"] if target_dev else None
        answers = {
            "DEV003": ("L'étudiant remplit la partie Identification Étudiant avant de présenter la demande à l'entreprise.",
                       "The student fills in the student-identification section before presenting the request to the company.",
                       "يملأ الطالب قسم بيانات الطالب قبل تقديم المطلب إلى المؤسسة."),
            "DEV009": ("Une attestation de stage, un journal et un rapport de stage.",
                       "An internship certificate, an internship log and an internship report.",
                       "شهادة تربص ودفتر متابعة وتقرير تربص."),
        }.get(target_dev)
        if pfe and not refuse:
            gold = [{"doc_id": "DOC003", "page": 1}]
            evidence = [{"doc_id": "DOC003", "page": 1,
                         "quote": "Transmettre la Demande de PFE et la Fiche d’Accord à l’entreprise d’accueil."}]
            answer = "La demande de PFE et la fiche d'accord de PFE."
            answers = (answer, "The final-year project request and agreement form.", "مطلب مشروع ختم الدراسة واستمارة الموافقة عليه.")
        history_evidence = dev["DEV007" if case_id == "002" else "DEV002"]["evidence"]
        if case_id in {"004", "005", "006"}:
            history_evidence = [{"doc_id": "DOC003", "page": 1,
                                 "quote": "cette lettre n’est délivrée qu’une seule fois." if case_id == "004" else "Transmettre la Demande de PFE et la Fiche d’Accord à l’entreprise d’accueil."}]
        for i, lang in enumerate(LANGS):
            q = {"qid": f"FOLLOWUP-{lang.upper()}-{case_id}", "language": lang,
                 "history": [{"role": "user", "content": first[i]}, {"role": "assistant", "content": initial_answers[i]}],
                 "question": followups[i], "reference_standalone_query": standalone[i], "history_evidence": history_evidence,
                 "case_kind": kind, "should_use_history": kind == "followup",
                 "answerable": not refuse, "gold_pages": gold, "evidence": evidence,
                 "reference_answer": answers[i] if answers else None,
                 "reference_answer_language": lang if answers else None,
                 "expected_answer_action": "refuse_or_clarify" if refuse else "answer",
                 "corpus_id": snapshot["core_corpus_id"], "intent_group": "DEV-FOLLOWUP-" + case_id,
                 "source_doc_ids": ["DOC003"] if pfe else ["DOC002"],
                 "annotation_reason": "Replacement of a lost PFE letter is not described in approved core; recheck corpus-wide before extending scope." if refuse else "Page-level reference from existing core; context and multilingual meaning require human review.",
                 "origin": "ai_assisted", "human_review_status": "pending", "split": "dev_followup",
                 "approved_for_training": False, "approved_for_calibration": False, "approved_for_final_test": False,
                 "approved_for_evaluation": False}
            validate_question(q)
            for e in evidence + history_evidence:
                if norm(e["quote"]) not in norm(pages[e["doc_id"], e["page"]]["text"]):
                    raise ValueError("Unsupported follow-up evidence")
            cases.append(q)

    stage_q = ("Quels documents faut-il transmettre à l'entreprise pour demander un stage d'été ?",
               "Which documents should I send to a company to request a summer internship?",
               "ما الوثائق التي أرسلها إلى المؤسسة لطلب تربص صيفي؟")
    stage_a = ("La demande de stage et la fiche d'accord.", "The internship request and agreement form.", "مطلب التربص واستمارة الموافقة.")
    pfe_q = ("Quels documents transmettre à l'entreprise pour demander un PFE ?",
             "Which documents should I send to a company to request a final-year project?",
             "ما الوثائق التي أرسلها إلى المؤسسة لطلب مشروع ختم الدراسة؟")
    pfe_a = ("La demande de PFE et la fiche d'accord de PFE.", "The final-year project request and agreement form.", "مطلب مشروع ختم الدراسة واستمارة الموافقة عليه.")
    add("001", "followup", stage_q, stage_a,
        ("Et qui remplit mes informations ?", "And who fills in my student details?", "ماذا عن بيانات الطالب، من يملؤها؟"),
        ("Qui remplit la partie Identification Étudiant de la fiche d'accord de stage d'été ?",
         "Who fills in the student-identification section of the summer-internship agreement form?",
         "من يملأ قسم بيانات الطالب في استمارة الموافقة على التربص الصيفي؟"), "DEV003")
    add("002", "followup", ("Quand remettre la fiche d'affectation du stage d'été ?", "When should I give the summer-internship assignment letter to the company?", "متى أسلم رسالة تعيين التربص الصيفي للمؤسسة؟"),
        ("Avant le début du stage.", "Before the internship starts.", "قبل بداية التربص."),
        ("Et après sa fin, que dois-je remettre ?", "And after it ends, what should I submit?", "ماذا عن نهايته، ما الوثائق التي أقدمها؟"),
        ("Quels documents remettre à l'administration après le stage d'été ?", "Which documents must I submit to the administration after my summer internship?", "ما الوثائق التي أقدمها للإدارة بعد انتهاء التربص الصيفي؟"), "DEV009")
    add("003", "followup", stage_q, stage_a,
        ("Et pour le PFE ?", "What about a final-year project?", "ماذا عن مشروع ختم الدراسة؟"), pfe_q, pfe=True)
    add("004", "followup", ("Combien de lettres d'affectation de PFE peut-on obtenir ?", "How many final-year-project assignment letters can I obtain?", "كم رسالة تعيين لمشروع ختم الدراسة يمكنني الحصول عليها؟"),
        ("Le document précise que la lettre n'est délivrée qu'une seule fois.", "The document says the letter is issued only once.", "تنص الوثيقة على أن الرسالة لا تسلّم إلا مرة واحدة."),
        ("Et si je la perds, comment la remplacer ?", "And if I lose it, how can I replace it?", "ماذا عن ضياعها، كيف أعوضها؟"),
        ("Quelle procédure permet de remplacer une lettre d'affectation de PFE perdue ?", "What procedure replaces a lost final-year-project assignment letter?", "ما إجراء تعويض رسالة تعيين مشروع ختم الدراسة عند ضياعها؟"), pfe=True, refuse=True)
    independent = ("Qui remplit la partie Identification Étudiant de la fiche d'accord de stage d'été ?", "Who fills in the student-identification section of the summer-internship agreement form?", "من يملأ قسم بيانات الطالب في استمارة الموافقة على التربص الصيفي؟")
    add("005", "independent_control", pfe_q, pfe_a, independent, independent, "DEV003")
    standalone = ("Pour un stage d'été, quels documents remettre à l'administration après la fin du stage ?", "For a summer internship, which documents should I submit to the administration after the internship ends?", "بالنسبة إلى نهاية التربص الصيفي، ما الوثائق التي أقدمها للإدارة؟")
    add("006", "independent_control", pfe_q, pfe_a, standalone, standalone, "DEV009")
    (out / "conversations_18_A_RELIRE.jsonl").write_text("".join(json.dumps(q, ensure_ascii=False) + "\n" for q in cases), encoding="utf-8", newline="\n")
    fields = ["qid", "language", "history", "question", "reference_standalone_query", "should_use_history", "answerable", "gold_pages", "evidence", "decision", "reviewer", "date", "comment"]
    with table.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
        w.writeheader()
        w.writerows({key: json.dumps(q[key], ensure_ascii=False) if isinstance(q.get(key), (list, dict)) else q.get(key, "") for key in fields} for q in cases)
    approved_cal = load_approved_calibration(root / "data")
    registry = []
    for doc in ["DOC004", "DOC005", "DOC006", "DOC008", "CAP001", "CAP002"]:
        s = manifest[doc]
        registry.append({"doc_id": doc, "title": s["title"], "file": s["file"], "sha256": s["sha256"],
                         "source_status": s["status"], "official_source_url": s.get("source_url"),
                         "repository_reference_url": "https://github.com/lajili-hadil/student-life-assistant/blob/" + BASE_COMMIT + "/data/" + quote(s["file"], safe="/"),
                         "repository_reference_is_official_source": False, "repository_access": "depends_on_repository_permissions",
                         "public_serving_authorization": "not_recorded", "public_download_route": None,
                         "application_route_template": "/api/documents/{doc_id}",
                         "currently_publicly_servable": False,
                         "permission_evidence": s.get("permission_status"), "warning": s.get("warning")})
    docs = root / DOCS
    docs.mkdir(parents=True, exist_ok=True)
    write_json(docs / "document_access_registry.json", {"date": "2026-12-09", "documents": registry})
    write_json(docs / "integration_policy.json", {"source_status_field": "manifest.status / pgvector.source_status",
               "accepted_values": ["validated"], "known_rejected_values": ["draft", "expired"], "unknown_or_missing": "reject",
               "verification_status": "human-readable provenance only; never substring-match as validation",
               "public_download": "separate explicit authorization required; source validation does not establish redistribution permission",
               "approved_calibration_path": "data/evaluation/calibration/v1_r2/calibration_annotations.jsonl",
               "approved_calibration_rows": len(approved_cal), "approved_calibration_scope": ["DOC002", "DOC003"],
               "approved_calibration_snapshot": "core", "blocked_for_calibration": ["data/evaluation/calibration/v2/calibration_a_revalider.jsonl", "data/evaluation/calibration/v2/revue_refus_proches.jsonl"],
               "legacy_v2_use": "historical draft and overlap checks only; never threshold fitting or model selection",
               "followup_dataset": (OUT / "conversations_18_A_RELIRE.jsonl").as_posix()})
    write_json(out / "manifest.json", {"origin": "ai_assisted", "human_review_status": "pending", "n": len(cases),
               "languages": dict(Counter(q["language"] for q in cases)), "n_followups": 12, "n_independent_controls": 6,
               "n_answerable": 15, "n_unanswerable_provisional": 3, "n_intents": 6,
               "corpus_id": snapshot["core_corpus_id"], "purpose": "separate conversational DEV diagnostic; overlaps existing DEV/calibration intents intentionally",
               "approved_for_final_test": False, "source_hashes": {doc: manifest[doc]["sha256"] for doc in ["DOC002", "DOC003"]}})
    return {"conversations": len(cases), "calibration_approved_rows": len(approved_cal), "public_document_urls_confirmed": 0}


if __name__ == "__main__":
    print(json.dumps(build()))
