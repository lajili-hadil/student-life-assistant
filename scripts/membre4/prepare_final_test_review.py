"""Audit 90 candidates and prepare a human review packet; never release the final test."""

from __future__ import annotations

import csv
import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from src.evaluation.m4_eval import validate_question

ROOT = Path(__file__).resolve().parents[2]
INPUT = Path("data/evaluation/test/candidats_90_validation_humaine/questions_90_A_VALIDER.jsonl")
OUTPUT = Path("data/evaluation/test/review_2026-12-08")
KNOWN = ["data/evaluation/dev/questions_dev.jsonl",
         "data/evaluation/calibration/v1_r2/calibration_annotations.jsonl",
         "data/training/answer_terms_v1_2026-12-06/train_synthetic_DRAFT.jsonl",
         "data/training/answer_terms_v1_2026-12-06/validation_synthetic_DRAFT.jsonl"]
REFUSAL_TERMS = {
    "025": ["frais", "tarif", "scolarité", "2026", "2027", "tuition", "رسوم"],
    "026": ["certificat", "médical", "absence", "justifi", "شهادة"],
    "027": ["prérequis", "prerequis", "prerequisite", "deep learning", "pré-requis"],
    "028": ["ieee", "adhésion", "cotisation", "membership", "انخراط"],
    "029": ["concours", "moyenne", "scientifique", "seuil", "مناظرة"],
    "030": ["sci-data", "scidata", "hebdomadaire", "réunion", "weekly", "أسبوع"],
}


def readl(path):
    return [json.loads(x) for x in path.read_text(encoding="utf-8-sig").splitlines() if x.strip()]


def norm(text):
    return re.sub(r"\s+", " ", text).strip().casefold()


def text_hash(path):
    return hashlib.sha256(path.read_bytes().decode("utf-8").replace("\r\n", "\n").encode()).hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


def audit(rows, pages, reserved):
    if len(rows) != 90 or len({q["qid"] for q in rows}) != 90:
        raise ValueError("90 unique candidates required")
    if Counter(q["language"] for q in rows) != {"fr": 30, "en": 30, "ar": 30}:
        raise ValueError("30 questions per language required")
    if sum(q["answerable"] for q in rows) != 72:
        raise ValueError("Expected 72 positive / 18 provisional refusals")
    intents = defaultdict(list)
    for q in rows:
        intents[q["intent_group"]].append(q)
    if len(intents) != 30 or any(Counter(q["language"] for q in group) != {"fr": 1, "en": 1, "ar": 1}
                                 or len({q["answerable"] for q in group}) != 1 for group in intents.values()):
        raise ValueError("Expected 30 aligned trilingual intent groups")
    for q in rows:
        validate_question(q)
        if q["origin"] != "ai_assisted" or q["human_review_status"] != "pending" or q["approved_for_final_test"]:
            raise ValueError("Unexpected provenance/approval: stop rather than overwrite a human revision")
        if not q["source_doc_ids"] or not set(q["source_doc_ids"]) <= reserved:
            raise ValueError(q["qid"] + ": nonreserved source")
        if q["answerable"]:
            gold = {(g["doc_id"], g["page"]) for g in q["gold_pages"]}
            evidence_pages = {(e["doc_id"], e["page"]) for e in q["evidence"]}
            if gold != evidence_pages:
                raise ValueError(q["qid"] + ": gold/evidence mismatch")
            if not {doc for doc, _ in gold} <= set(q["source_doc_ids"]):
                raise ValueError(q["qid"] + ": gold outside declared sources")
        elif q["evidence"]:
            raise ValueError(q["qid"] + ": refusal with positive evidence")
        for e in q["evidence"]:
            key = e["doc_id"], e["page"]
            if key not in pages or norm(e["quote"]) not in norm(pages[key]["text"]):
                raise ValueError(q["qid"] + ": unsupported quote")


def build(root=ROOT):
    output = root / OUTPUT
    review_csv = output / "REVUE_90_A_COMPLETER.csv"
    human_fields = ["decision", "question_corrected", "answer_corrected", "gold_corrected",
                    "evidence_corrected", "answerable_corrected", "translation_checked", "scope_checked",
                    "absence_checked", "overlap_checked", "reviewer", "independent_reviewer", "reviewed_on", "comment"]
    if review_csv.exists():
        with review_csv.open(encoding="utf-8-sig", newline="") as f:
            if any(any(r.get(k) for k in human_fields) for r in csv.DictReader(f)):
                raise ValueError("Human review present: generation blocked, preserve the edited packet")
    candidates = readl(root / INPUT)
    pages = {(p["doc_id"], p["page"]): p for p in readl(root / "data/corpus/pages_review.jsonl")}
    partitions = json.loads((root / "data/evaluation/split_manifest.json").read_text(encoding="utf-8"))
    audit(candidates, pages, set(partitions["test_reserved"]))
    snapshot = json.loads((root / "data/corpus/corpus_snapshot.json").read_text(encoding="utf-8"))
    if any(q["corpus_id"] != snapshot["review_corpus_id"] for q in candidates):
        raise ValueError("Stale candidate corpus")
    sources = {s["doc_id"]: s for s in json.loads((root / "data/corpus/manifest.json").read_text(encoding="utf-8"))}
    source_docs = sorted({s for q in candidates for s in q["source_doc_ids"]})
    for doc in source_docs:
        source = sources[doc]
        if hashlib.sha256((root / "data" / source["file"]).read_bytes()).hexdigest() != source["sha256"]:
            raise ValueError(doc + ": raw source changed")
    known = []
    known_files = []
    for name in KNOWN:
        path = root / name
        if not path.exists():
            raise ValueError("Missing active reference: " + name)
        known_files.append(path.relative_to(root).as_posix())
        known.extend(readl(path))
    overlaps = []
    for q in candidates:
        tokens = set(re.findall(r"\w+", norm(q["question"])))
        ranked = []
        for other in known:
            ot = set(re.findall(r"\w+", norm(other["question"])))
            score = len(tokens & ot) / len(tokens | ot) if tokens | ot else 0
            if score >= .35:
                ranked.append({"qid": other.get("qid", other.get("id")), "question": other["question"],
                               "intent_group": other.get("intent_group"), "token_jaccard": round(score, 4),
                               "exact": norm(q["question"]) == norm(other["question"])})
        overlaps.append({"qid": q["qid"], "candidates_to_review": sorted(ranked, key=lambda r: -r["token_jaccard"])[:3]})
    output.mkdir(parents=True, exist_ok=True)
    # Revision is distinct from the original candidates and never becomes questions_test.jsonl.
    revised = []
    for q in candidates:
        q = json.loads(json.dumps(q))
        number = q["qid"].split("-")[-1]
        if number in {"013", "015", "017"}:
            page = q["gold_pages"][0]
            header = next(line for line in pages[page["doc_id"], page["page"]]["text"].splitlines()
                          if "ECTS" in line and "=" in line)
            e = dict(page, quote=header)
            if e not in q["evidence"]:
                q["evidence"].append(e)
        if number == "023":
            text = pages["DOC014", 1]["text"]
            quote = "Seuls les étudiants répondant à des conditions de niveau scientifique et d’assiduité dans les études, sont autorisés à s’inscrire à ces concours."
            if quote not in text:
                raise ValueError("Preparatory evidence changed")
            q["evidence"].append({"doc_id": "DOC014", "page": 1, "quote": quote})
        q["source_locators"] = [{"doc_id": g["doc_id"], "page": g["page"],
                                 "locator_kind": pages[g["doc_id"], g["page"]].get("locator_kind"),
                                 "locator": pages[g["doc_id"], g["page"]].get("source_locator") or pages[g["doc_id"], g["page"]].get("locator"),
                                 "file": sources[g["doc_id"]]["file"]} for g in q["gold_pages"] or q["related_pages"]]
        q["technical_review_date"] = "2026-12-08"
        q["technical_review_status"] = "literal_proofs_checked_human_decision_pending"
        q["approved_for_training"] = False
        q["approved_for_calibration"] = False
        revised.append(q)
    audit(revised, pages, set(partitions["test_reserved"]))
    (output / "candidates_90_review_r2.jsonl").write_text("".join(json.dumps(q, ensure_ascii=False) + "\n" for q in revised), encoding="utf-8", newline="\n")
    by_overlap = {r["qid"]: r["candidates_to_review"] for r in overlaps}
    export = []
    for q in revised:
        r = {k: q[k] for k in ["qid", "language", "question", "reference_answer", "answerable", "gold_pages", "evidence", "intent_group", "origin", "human_review_status"]}
        r["source_locators"] = q["source_locators"]
        r["annotation_reason"] = q["annotation_reason"]
        r["overlap_candidates"] = by_overlap[q["qid"]]
        r.update(dict.fromkeys(human_fields, ""))
        export.append(r)
    with review_csv.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(export[0]), lineterminator="\n")
        writer.writeheader()
        for row in export:
            writer.writerow({k: json.dumps(v, ensure_ascii=False) if isinstance(v, (list, dict)) else v for k, v in row.items()})
    grouped = defaultdict(list)
    for q in revised:
        grouped[q["qid"].split("-")[-1]].append(q)
    md = ["# Relecture des 90 candidats (30 intentions FR/EN/AR)", "",
          "Origine assistée par IA. Statuts pending. Aucune validation humaine ni publication du test final.", ""]
    for number, qs in sorted(grouped.items()):
        md += [f"## Intention {number} — {qs[0]['intent_group']}", ""]
        for q in qs:
            md += [f"### {q['qid']}", "", q["question"], "", "Réponse proposée : " + (q["reference_answer"] or "Refus provisoire : aucune réponse proposée."), ""]
        md += ["Motif : " + qs[0]["annotation_reason"], "", "Preuves communes (à vérifier pour les trois formulations) :", ""]
        for e in qs[0]["evidence"]:
            md += [f"- {e['doc_id']} / repère {e['page']} : {e['quote']}"]
        if not qs[0]["answerable"]:
            md += ["- Recherche d'absence à compléter dans tout le corpus. Les pages proches ne prouvent pas l'absence."]
        for loc in qs[0]["source_locators"]:
            md += [f"- Repère source : {json.dumps(loc, ensure_ascii=False)}"]
        md += ["", "Décision / corrections / relecteurs / date : à renseigner dans REVUE_90_A_COMPLETER.csv.", ""]
    (output / "QUESTIONS_REPONSES_PREUVES_30_GROUPES.md").write_text("\n".join(md), encoding="utf-8", newline="\n")
    context = ["# Pages de contexte pour la revue", "", "Repères Excel et web distincts de pages PDF. Dates et réserves du manifest conservées.", ""]
    keys = sorted({(loc["doc_id"], loc["page"]) for q in revised for loc in q["source_locators"]})
    for key in keys:
        p = pages[key]
        context += [f"## {key[0]} — repère {key[1]}", "", sources[key[0]]["title"], "", sources[key[0]].get("warning", ""), "", p["text"], ""]
    (output / "CONTEXTE_SOURCES.md").write_text("\n".join(context), encoding="utf-8", newline="\n")
    absence = []
    for number, terms in REFUSAL_TERMS.items():
        hits = []
        for (doc, page), p in pages.items():
            matched = [term for term in terms if norm(term) in norm(p["text"])]
            if matched:
                hits.append({"doc_id": doc, "page": page, "terms": matched,
                             "source_file": sources[doc]["file"], "warning": sources[doc].get("warning", "")})
        absence.append({"intent_number": number, "terms": terms, "pages_to_examine": hits,
                        "status": "not_a_proof_of_absence_human_corpus_wide_review_required"})
    write_json(output / "REFUS_18_RECHERCHE_A_COMPLETER.json", absence)
    write_json(output / "OVERLAPS_A_RELIRE.json", {"reference_files": known_files, "method": "token Jaccard >= .35, top3; no semantic independence claim", "rows": overlaps})
    report = {"date": "2026-12-08", "base_commit": "f374c1a", "corpus_id": snapshot["review_corpus_id"],
              "n": 90, "n_intents": 30, "n_answerable": 72, "n_refusals_provisional": 18,
              "languages": dict(Counter(q["language"] for q in revised)),
              "all_positive_quotes_present": True, "source_hashes_match": True,
              "gold_sources_reserved": True, "n_evidence_header_or_context_enriched": 12,
              "n_rows_with_lexical_overlap_to_review": sum(bool(r["candidates_to_review"]) for r in overlaps),
              "exact_question_overlaps": [r["qid"] for r in overlaps if any(x["exact"] for x in r["candidates_to_review"])],
              "human_review_complete": False, "release_ready": False,
              "blocking_items": ["human row-by-row review including translations and all 18 refusals",
                                 "independent review and semantic split check",
                                 "AI-assisted origin differs from current human-origin release contract: supervisor decision or genuinely human-authored test required"],
              "input_hash_policy": "UTF-8 CRLF->LF only",
              "input_sha256": text_hash(root / INPUT),
              "pages_review_sha256": text_hash(root / "data/corpus/pages_review.jsonl"),
              "source_sha256": {doc: sources[doc]["sha256"] for doc in source_docs}}
    write_json(output / "AUDIT_TECHNIQUE.json", report)
    generated = sorted(p for p in output.iterdir() if p.is_file() and p.name != "SHA256SUMS.json" and p.suffix in {".json", ".jsonl", ".csv", ".md"})
    write_json(output / "SHA256SUMS.json", {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in generated})
    return report


if __name__ == "__main__":
    print(json.dumps(build(), ensure_ascii=False))
