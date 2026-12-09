"""Bind Wiem's R2/R3 scoped reviews and replace the three overlapping 025 candidates in R4."""

from __future__ import annotations

import csv
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

from scripts.membre4.prepare_final_test_review import audit, readl, write_json

ROOT = Path(__file__).resolve().parents[2]
BASE = Path("data/evaluation/test/review_2026-12-08")
OUT = BASE / "r4_apres_wiem"
REVIEW_R2 = BASE / "reviews/REVUE_90_R2_Wiem_original.csv"
REVIEW_R3 = BASE / "reviews/REVUE_90_R3_Wiem_original.csv"
R3 = BASE / "r3_apres_hadil/candidates_90_review_r3.jsonl"
REPLACEMENTS = {
    "fr": "À quelles dates exactes se déroule la session de rattrapage de l’année universitaire 2026–2027 ?",
    "en": "On which exact dates will the resit examination session for the 2026–2027 academic year take place?",
    "ar": "ما التواريخ الدقيقة لإجراء دورة التدارك للسنة الجامعية 2026–2027؟",
}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def csv_rows(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def bind_review(candidates, reviews):
    by_id = {r["qid"]: r for r in reviews}
    if len(reviews) != 90 or len(by_id) != 90 or set(by_id) != {q["qid"] for q in candidates}:
        raise ValueError("Review IDs mismatch")
    for q in candidates:
        r = by_id[q["qid"]]
        for key in ["question", "reference_answer", "language"]:
            if (q[key] or "") != r[key]:
                raise ValueError(q["qid"] + ": reviewed text mismatch")
        for key in ["gold_pages", "evidence"]:
            if q[key] != json.loads(r[key]):
                raise ValueError(q["qid"] + ": reviewed evidence mismatch")
        if "gold_pages_semantics" in r and r["gold_pages_semantics"] != (q.get("gold_pages_semantics") or ""):
            raise ValueError(q["qid"] + ": reviewed page semantics mismatch")
        if (r["answerable"].lower() == "true") != q["answerable"]:
            raise ValueError(q["qid"] + ": reviewed label mismatch")
        expected = "correction_required" if q["qid"].endswith("-025") else "approved"
        if r["decision"] != expected or not r["reviewer"].startswith("Wiem Saafi") or r["reviewed_on"] != "2026-12-09":
            raise ValueError(q["qid"] + ": unexpected scoped review decision")
    return by_id


def build(root=ROOT):
    r3 = readl(root / R3)
    old_r2 = readl(root / BASE / "candidates_90_review_r2.jsonl")
    bind_review(old_r2, csv_rows(root / REVIEW_R2))
    reviewed = bind_review(r3, csv_rows(root / REVIEW_R3))
    pages = {(p["doc_id"], p["page"]): p for p in readl(root / "data/corpus/pages_review.jsonl")}
    reserved = set(json.loads((root / "data/evaluation/split_manifest.json").read_text(encoding="utf-8"))["test_reserved"])
    out = root / OUT
    table = out / "CONFIRMATION_025_R4_A_COMPLETER.csv"
    if table.exists() and any(any(r.get(k) for k in ["decision", "reviewer", "reviewed_on", "comment"]) for r in csv_rows(table)):
        raise ValueError("R4 human annotations present: no overwrite")
    out.mkdir(parents=True, exist_ok=True)
    result = []
    changed = []
    for original in r3:
        q = json.loads(json.dumps(original))
        review = reviewed[q["qid"]]
        replacing = q["qid"].endswith("-025")
        q["dataset_revision"] = "test-candidates-r4-after-wiem-2026-12-09"
        q["m2_review"] = {"scope": "M2 refusal absence and split/intent overlaps only; not global release approval",
                          "decision_on_r3": review["decision"], "reviewer": review["reviewer"],
                          "reviewed_on": review["reviewed_on"], "comment_on_r3": review["comment"],
                          "reviewed_r3_sha256": digest(root / R3), "input_csv_sha256": digest(root / REVIEW_R3),
                          "applies_to_r4_content": not replacing, "r4_confirmation_required": replacing}
        if replacing:
            q["question"] = REPLACEMENTS[q["language"]]
            q["intent_group"] = "TEST-CAND-resit_exact_dates_2026_2027"
            q["annotation_reason"] = "Les textes donnent une session de rattrapage en fin d’année et un calendrier fixé par l’administration, pas les dates exactes 2026–2027. Refus proposé par Wiem, formulation trilingue R4 à confirmer."
            q["source_doc_ids"] = ["DOC004", "DOC014"]
            q["related_pages"] = [{"doc_id": "DOC004", "page": 1}, {"doc_id": "DOC014", "page": 1}]
            q["source_locators"] = [{"doc_id": p["doc_id"], "page": p["page"],
                                     "locator_kind": pages[p["doc_id"], p["page"]].get("locator_kind"),
                                     "locator": pages[p["doc_id"], p["page"]].get("source_locator"),
                                     "file": pages[p["doc_id"], p["page"]]["file"]} for p in q["related_pages"]]
            q["replacement_history"] = {"replaces_r3_question": original["question"],
                                         "replaces_r3_intent": original["intent_group"],
                                         "reason": "Semantic overlap with DEV024 noted by Wiem; replacement is not an approval transfer"}
            q["technical_review_status"] = "replacement_proposed_pending_Wiem_confirmation"
            changed.append({"qid": q["qid"], "language": q["language"], "old_question": original["question"],
                            "new_question": q["question"], "old_intent": original["intent_group"],
                            "new_intent": q["intent_group"], "approved": False})
        result.append(q)
    audit(result, pages, reserved)
    (out / "candidates_90_review_r4.jsonl").write_text("".join(json.dumps(q, ensure_ascii=False) + "\n" for q in result), encoding="utf-8", newline="\n")
    with table.open("w", encoding="utf-8-sig", newline="") as f:
        fields = ["qid", "language", "question", "answerable", "reference_answer", "gold_pages", "evidence", "annotation_reason", "decision", "reviewer", "reviewed_on", "comment"]
        writer = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows({key: json.dumps(q[key], ensure_ascii=False) if isinstance(q.get(key), (list, dict)) else q.get(key, "") for key in fields} for q in result if q["qid"].endswith("-025"))
    write_json(out / "CHANGEMENTS_R3_R4.json", changed)
    intent_groups = defaultdict(list)
    for q in result:
        intent_groups[q["intent_group"]].append(q["qid"])
    pairs = []
    for positive, negative in [("016", "027"), ("021", "028"), ("023", "029"), ("024", "026")]:
        pairs.append({"positive_intent_number": positive, "refusal_intent_number": negative,
                      "positive_qids": [q["qid"] for q in result if q["qid"].endswith("-" + positive)],
                      "refusal_qids": [q["qid"] for q in result if q["qid"].endswith("-" + negative)],
                      "interpretation": "Same/near source context is intentional; page relevance is not evidence that the requested detail exists."})
    write_json(out / "REPORTING_INTENTIONS.json", {"intent_groups": dict(intent_groups), "paired_source_contexts": pairs,
               "reporting_requirements": ["Separate languages and intent groups; six formulations in a paired context are not independent facts.",
                                         "Retrieval metrics use only answerable questions; refusal quality is separate.",
                                         "Do not run final-test models before the release/approval contract is satisfied."]})
    search = []
    terms = ["rattrapage", "resit", "calendrier", "2026", "2027", "تدارك"]
    for (doc, page), p in pages.items():
        matched = [term for term in terms if term in p["text"].casefold()]
        if matched:
            search.append({"doc_id": doc, "page": page, "terms": matched})
    write_json(out / "RECHERCHE_025_A_CONFIRMER.json", {"pages_in_review": len(pages), "terms": terms,
               "pages_to_examine": search, "status": "search aid, not a new human corpus-wide absence approval"})
    report = {"date": "2026-12-09", "scope": "M2 refusal absence and overlaps",
              "reviews": {"r2_sha256": digest(root / REVIEW_R2), "r3_sha256": digest(root / REVIEW_R3)},
              "reviewed_r3_sha256": digest(root / R3), "decisions_on_r3": dict(Counter(r["decision"] for r in reviewed.values())),
              "m2_approvals_carried_to_unchanged_r4_qids": sorted(q["qid"] for q in result if not q["qid"].endswith("-025")),
              "n_m2_approved_unchanged": 87, "n_r4_pending_reconfirmation": 3,
              "n_positive": 72, "n_provisional_refusals": 18, "n_intents": len(intent_groups),
              "global_human_review_complete": False, "approved_for_final_test": False,
              "remaining": ["Wiem confirmation of replacement 025 FR/EN/AR", "translation/global independent review", "supervisor decision on AI-assisted origin"]}
    write_json(out / "BILAN_REVUE_WIEM.json", report)
    md = ["# R4 : après revue M2 de Wiem", "", "Les 87 avis M2 de R3 s'appliquent au contenu inchangé ; les trois nouvelles formulations 025 ne sont pas approuvées.", ""]
    for q in result:
        md += ["## " + q["qid"], "", q["question"], "", q["reference_answer"] or "Refus : aucune réponse proposée.", ""]
        for e in q["evidence"]:
            md += [f"- {e['doc_id']} repère {e['page']} : {e['quote']}"]
        md += [""]
    (out / "QUESTIONS_REPONSES_PREUVES_R4.md").write_text("\n".join(md), encoding="utf-8", newline="\n")
    write_json(out / "SHA256SUMS.json", {p.name: digest(p) for p in sorted(out.iterdir()) if p.is_file() and p.name != "SHA256SUMS.json"})
    return report


if __name__ == "__main__":
    print(json.dumps(build(), ensure_ascii=False))
