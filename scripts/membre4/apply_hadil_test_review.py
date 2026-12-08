"""Apply Hadil's scoped M1 feedback in a new revision, preserving the original review."""

from __future__ import annotations

import csv
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

from scripts.membre4.prepare_final_test_review import audit, readl, write_json

ROOT = Path(__file__).resolve().parents[2]
BASE = Path("data/evaluation/test/review_2026-12-08")
OUTPUT = BASE / "r3_apres_hadil"
CSV = BASE / "reviews/REVUE_90_Hadil_original.csv"
JS = BASE / "reviews/esprim_prepa_13.d156c09d.chunk.js"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def confirm_web_context(js):
    """Check the module/variable/section links in the saved official public component."""
    for fragment in ['154:function(e,a,t){e.exports=t.p+"static/media/physique2.06273440.png"}',
                     '155:function(e,a,t){e.exports=t.p+"static/media/chimie1.58cefff8.png"}',
                     'f=t(154),N=t.n(f)', 'g=t(155),h=t.n(g)']:
        if fragment not in js:
            raise ValueError("Official component mapping changed")
    mp = js.index('FILI\\xc8RE : MATH\\xc9MATIQUES PHYSIQUE (MP)')
    pc = js.index('FILI\\xc8RE : PHYSIQUE CHIMIE (PC)')
    mp_fragment = js[mp:pc]
    pc_fragment = js[pc:pc + 2200]
    if not (mp_fragment.index('2\\xe8me ann\\xe9e') < mp_fragment.index('src:N.a')):
        raise ValueError("MP second-year image link not established")
    if not (pc_fragment.index('1\\xe8re ann\\xe9e') < pc_fragment.index('src:h.a')
            < pc_fragment.index('2\\xe8me ann\\xe9e')):
        raise ValueError("PC first-year image link not established")
    return {"page_url": "https://www.esprim.tn/formation/cycle-preparatoire",
            "component_url": "https://www.esprim.tn/static/js/13.d156c09d.chunk.js",
            "checked_on": "2026-12-08", "method": "official published React component; module-to-image and section/year references",
            "mappings": [{"doc_id": "IMG004", "image": "physique2.06273440.png", "section": "MP", "year": 2,
                          "module": 154, "variable": "N.a", "context_excerpt": mp_fragment},
                         {"doc_id": "IMG005", "image": "chimie1.58cefff8.png", "section": "PC", "year": 1,
                          "module": 155, "variable": "h.a", "context_excerpt": pc_fragment}],
            "limitation": "Context corroboration only; corpus snapshot and indexed texts are unchanged."}


def build(root=ROOT):
    original = root / BASE / "candidates_90_review_r2.jsonl"
    rows = readl(original)
    with (root / CSV).open(encoding="utf-8-sig", newline="") as f:
        review_rows = list(csv.DictReader(f))
    by_id = {r["qid"]: r for r in review_rows}
    if len(review_rows) != 90 or set(by_id) != {q["qid"] for q in rows}:
        raise ValueError("Review IDs do not match the R2 revision")
    for q in rows:
        r = by_id[q["qid"]]
        for field in ["question", "reference_answer", "language", "intent_group"]:
            if (q[field] or "") != r[field]:
                raise ValueError(q["qid"] + ": review does not bind to R2")
        for field in ["gold_pages", "evidence"]:
            if q[field] != json.loads(r[field]):
                raise ValueError(q["qid"] + ": reviewed proofs changed")
    pages = {(p["doc_id"], p["page"]): p for p in readl(root / "data/corpus/pages_review.jsonl")}
    reserved = set(json.loads((root / "data/evaluation/split_manifest.json").read_text(encoding="utf-8"))["test_reserved"])
    web = confirm_web_context((root / JS).read_text(encoding="utf-8"))
    web["saved_component_sha256"] = sha(root / JS)
    output = root / OUTPUT
    if output.exists() and (output / "REVUE_90_R3_A_COMPLETER.csv").exists():
        with (output / "REVUE_90_R3_A_COMPLETER.csv").open(encoding="utf-8-sig", newline="") as f:
            if any(any(r.get(k) for k in ["decision", "reviewer", "reviewed_on", "corrections", "comment"]) for r in csv.DictReader(f)):
                raise ValueError("R3 human annotations present: no overwrite")
    output.mkdir(parents=True, exist_ok=True)
    changes = []
    new_questions = {
        "fr": "Si ma moyenne générale est inférieure à 10/20, quelle moyenne faut-il obtenir dans une unité d’enseignement pour la valider ?",
        "en": "If my overall average is below 10/20, what unit average is needed to validate a course unit?",
        "ar": "إذا كان معدلي العام أقل من 10 من 20، فما معدل الوحدة المطلوب للمصادقة عليها؟",
    }
    export = []
    for q in rows:
        r = by_id[q["qid"]]
        before = json.loads(json.dumps(q))
        number = q["qid"].split("-")[-1]
        if number == "001":
            text = pages["DOC004", 1]["text"]
            start = text.index("Le taux d’absence autorisé")
            end = text.index("(UE).", start) + len("(UE).")
            q["evidence"][0]["quote"] = text[start:end]
        if number == "006":
            q["question"] = new_questions[q["language"]]
            q["gold_pages_semantics"] = "all_required"
        if number == "011":
            q["evidence"].insert(0, {"doc_id": "DOC004", "page": 3, "quote": "L’étudiant ne doit pas :"})
        q["technical_review_status"] = "corrected_after_scoped_M1_review_global_human_approval_pending"
        changed = [k for k in ["question", "gold_pages", "evidence", "gold_pages_semantics"] if q.get(k) != before.get(k)]
        context_checked = number in {"019", "020"}
        q["m1_review"] = {"reviewer": r["reviewer"], "reviewed_on": r["reviewed_on"],
                          "decision_on_r2": r["decision"], "comment_on_r2": r["comment"],
                          "scope": "M1 proofs, context and evaluator compatibility only; not refusal absence, translation or final release approval",
                          "input_review_sha256": sha(root / CSV), "reviewed_r2_sha256": sha(original),
                          "r3_changed_fields": changed,
                          "r3_confirmation_required": bool(changed or context_checked)}
        if context_checked:
            q["web_context_confirmation"] = {"reference": "CONFIRMATION_CONTEXTE_WEB.json", "doc_id": q["gold_pages"][0]["doc_id"],
                                             "status": "official_component_mapping_checked_awaiting_Hadil_confirmation"}
        if changed or context_checked:
            changes.append({"qid": q["qid"], "changed_fields": changed, "web_context_confirmed": context_checked,
                            "r2_question": before["question"], "r3_question": q["question"], "human_confirmation_pending": True})
        row = {k: q.get(k) for k in ["qid", "language", "question", "reference_answer", "answerable", "gold_pages", "gold_pages_semantics", "evidence", "origin"]}
        row.update({"m1_decision_on_r2": r["decision"], "m1_reviewer_on_r2": r["reviewer"],
                    "m1_comment_on_r2": r["comment"], "r3_confirmation_required": bool(changed or context_checked),
                    "decision": "", "reviewer": "", "reviewed_on": "", "corrections": "", "comment": ""})
        export.append(row)
    audit(rows, pages, reserved)
    (output / "candidates_90_review_r3.jsonl").write_text("".join(json.dumps(q, ensure_ascii=False) + "\n" for q in rows), encoding="utf-8", newline="\n")
    with (output / "REVUE_90_R3_A_COMPLETER.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(export[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows({k: json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else v for k, v in row.items()} for row in export)
    write_json(output / "CONFIRMATION_CONTEXTE_WEB.json", web)
    write_json(output / "CHANGEMENTS_R2_R3.json", changes)
    grouped = defaultdict(list)
    for q in rows:
        grouped[q["intent_group"]].append(q)
    md = ["# R3 après revue M1 de Hadil", "", "Provenance IA conservée. Revue globale et publication du test toujours en attente.", ""]
    for intent, group in grouped.items():
        md += ["## " + intent, ""]
        for q in group:
            md += [f"### {q['qid']}", "", q["question"], "", q["reference_answer"] or "Refus provisoire à vérifier par Wiem.", ""]
        md += ["Sémantique des pages : " + group[0].get("gold_pages_semantics", "single page or unspecified; no new metric assumption"), ""]
        for e in group[0]["evidence"]:
            md += [f"- {e['doc_id']} repère {e['page']} : {e['quote']}"]
        md += [""]
    (output / "QUESTIONS_REPONSES_PREUVES_R3.md").write_text("\n".join(md), encoding="utf-8", newline="\n")
    report = {"date": "2026-12-08", "review_scope": "M1_only", "input_review_sha256": sha(root / CSV),
              "reviewed_r2_sha256": sha(original), "decisions_on_r2": dict(Counter(r["decision"] or "deferred" for r in review_rows)),
              "r3_rows_to_reconfirm": len(changes), "n": 90, "human_review_complete": False, "approved_for_final_test": False,
              "web_context_019_020": "confirmed_by_official_component; no corpus mutation",
              "semantics_006": "all_required; Hit/MRR alone are insufficient to establish complete evidence",
              "remaining": ["Hadil confirmation of corrected/context-corroborated rows", "Wiem refusal/overlap review", "translation/global review and origin contract decision"]}
    write_json(output / "BILAN_REVUE_HADIL.json", report)
    write_json(output / "SHA256SUMS.json", {p.name: sha(p) for p in sorted(output.iterdir()) if p.is_file() and p.name != "SHA256SUMS.json"})
    return report


if __name__ == "__main__":
    print(json.dumps(build(), ensure_ascii=False))
