"""Reproduce the M4 review package without running a model or approving annotations."""

from __future__ import annotations

import csv
import hashlib
import json
from collections import Counter
from pathlib import Path

from src.evaluation.m4_eval import evaluate, readl

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs/membre4/hadil_followup_2026-12-07"


def dump(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


def normalized_text_sha256(path):
    """Strict UTF-8, only CRLF -> LF; content edits remain detectable."""
    return hashlib.sha256(path.read_bytes().decode("utf-8").replace("\r\n", "\n").encode("utf-8")).hexdigest()


def select_priority_rows(rows):
    selected = sorted([r for r in rows if r["submitted_answerability"] == "Not_Documented" and r["band"] == "haut"],
                      key=lambda r: (-float(r["top_score"]), r["qid"]))
    if len(selected) != 33:
        raise ValueError("Le scan de référence doit contenir 33 Not_Documented en tranche haute.")
    taken = {r["qid"] for r in selected}
    remaining = [r for r in rows if r["qid"] not in taken
                 and r["submitted_answerability"] in {"Answerable", "Requires_Administration"}]
    chosen_intents = {(r["intent"], r["sub_intent"]) for r in selected}
    practical = ("vie", "pratique", "emploi", "inscription", "financ")
    while len(selected) < 40:
        languages = Counter(r["language"] for r in selected)
        categories = Counter(r["category"] for r in selected)
        options = [r for r in remaining if (r["intent"], r["sub_intent"]) not in chosen_intents]
        if not options:
            raise ValueError("Pas assez de compléments distincts admissibles.")
        r = min(options, key=lambda r: (
            not any(x in r["category"].lower() for x in practical),
            languages[r["language"]], categories[r["category"]], -float(r["top_score"]), r["qid"]))
        selected.append(r)
        remaining.remove(r)
        chosen_intents.add((r["intent"], r["sub_intent"]))
    return selected


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    existing_csv = OUT / "LOT_40_A_ANNOTER.csv"
    if existing_csv.exists():
        with existing_csv.open(encoding="utf-8-sig", newline="") as f:
            if any(any(row.get(k) for k in ["decision_annotateur", "gold_page_annotateur", "commentaire",
                                           "annotation_answer", "annotation_quote", "annotation_scope", "reviewer", "reviewed_on"])
                   for row in csv.DictReader(f)):
                raise ValueError("Annotations présentes : conserver cette revue avant de régénérer le lot.")
    core = readl(ROOT / "data/evaluation/dev/questions_dev.jsonl")
    path = ROOT / "data/evaluation/dev/review/questions_dev_review_v1.jsonl"
    review = readl(path)
    original = {q["qid"]: q for q in core}
    if len(review) != len(original) or {q["qid"] for q in review} != set(original):
        raise ValueError("DEV canonique différent : revue nécessaire, aucune réécriture automatique.")
    pages = {(p["doc_id"], p["page"]): p for p in readl(ROOT / "data/corpus/pages_review.jsonl")}
    for q in review:
        assert q["question"] == original[q["qid"]]["question"]
        assert q["human_review_status"] == original[q["qid"]]["human_review_status"]
        if q["qid"] in {"DEV001", "DEV004"}:
            assert q.get("gold_pages_semantics") == "any_accepted_page"
            for e in q["evidence"]:
                assert " ".join(e["quote"].split()) in " ".join(pages[e["doc_id"], e["page"]]["text"].split())
        elif q["qid"] not in {"DEV001", "DEV004"}:
            assert q["gold_pages"] == original[q["qid"]]["gold_pages"]
    predictions = readl(ROOT / "docs/results/dev_review_k20/bge-m3__cs300_ov50_ctx/predictions_m4.jsonl")
    before = [dict(q, corpus_id=review[0]["corpus_id"]) for q in core]
    reports = {"before": evaluate(before, predictions, allow_provisional=True),
               "after_without_CAP001": evaluate(review, predictions, allow_provisional=True)}
    dump(OUT / "dev_review_diagnostic.json", reports)

    scan = ROOT / "docs/results/question_bank_scan/scan_a_relire.csv"
    with scan.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    bank = {q["qid"]: q for q in readl(ROOT / "data/question_bank/esprim_web_2026-12-04/questions_candidates.jsonl")}
    selected = select_priority_rows(rows)
    exports = []
    for i, r in enumerate(selected, 1):
        q = bank[r["qid"]]
        page = pages.get((r["top1_doc"], int(r["top1_page"])))
        exports.append(dict(r, priority=i,
            selection_reason="Not_Documented / score haut : étiquette à vérifier" if i <= 33 else "Complément pratique, intention distincte",
            proposed_page_text=page["text"] if page else "",
            source_warning=(page or {}).get("warning", ""),
            existing_overlap_flags=json.dumps(q.get("existing_lexical_matches", []), ensure_ascii=False),
            answerable=None, reference_answer=None, gold_pages=[], evidence=[],
            approved_for_training=False, approved_for_calibration=False, approved_for_final_test=False,
            human_review_status="pending", split="unassigned_question_pool",
            annotation_answer="", annotation_quote="", annotation_scope="", reviewer="", reviewed_on=""))
    # This is a machine-readable annotation exchange, retaining the incoming CSV layout.
    with (OUT / "LOT_40_A_ANNOTER.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(exports[0]), lineterminator="\n")
        writer.writeheader()
        for row in exports:
            writer.writerow({k: json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else v for k, v in row.items()})
    (OUT / "lot_40_candidates.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in exports), encoding="utf-8", newline="\n")
    manifest = {"created_on": "2026-12-07", "selection_revision": 2,
                "scan_pr_head": "a2948aab31a4182a16bdd3afef9c18e2151109c2",
                "gold_pr_head": "cee25d9e6d9d537a39f8b7e19ef8eb37086f2e8a",
                "n_questions": 40, "n_high_not_documented": 33,
                "languages": dict(Counter(r["language"] for r in exports)),
                "top1_partitions": dict(Counter(r["top1_partition"] for r in exports)),
                "unique_intent_subintent": len({(r["intent"], r["sub_intent"]) for r in exports}),
                "complement_categories": dict(Counter(r["category"] for r in exports[33:])),
                "input_scan_hash_policy": "sha256_utf8_crlf_to_lf",
                "input_scan_sha256": normalized_text_sha256(scan),
                "files_sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(OUT.iterdir()) if p.suffix in {".csv", ".jsonl"}}}
    dump(OUT / "selection_manifest.json", manifest)
    print(json.dumps({"selection": manifest, "metrics": {k: v["metrics"]["all"] for k, v in reports.items()}}, ensure_ascii=False))


if __name__ == "__main__":
    main()
