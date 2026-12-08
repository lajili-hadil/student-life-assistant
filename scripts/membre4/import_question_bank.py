"""Import a separately reviewed question pool; never change active splits or labels.

Usage: python scripts/membre4/import_question_bank.py --input-dir <source directory>
The XLSX files are read only. Original files are preserved byte for byte.
"""

import argparse
import csv
import hashlib
import json
import re
import shutil
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import urlsplit

import openpyxl

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
RELEASE = "esprim_web_2026-12-04"
FIELDS = [
    "ID",
    "Language",
    "Category",
    "Question",
    "Intent",
    "Sub_intent",
    "Keywords",
    "Expected_information",
    "Source_URL",
    "Answerability",
]
FILES = [
    "ESPRIM_Questions_Dataset.xlsx",
    "ESPRIM_Questions_Dataset.csv",
    "ESPRIM_Questions_Dataset (1).xlsx",
    "ESPRIM_Questions_Dataset (1).csv",
    "ESPRIM_Questions_Dataset_Part2.xlsx",
    "ESPRIM_Questions_Dataset_Lot2.xlsx",
    "ESPRIM_Questions_Dataset_600.csv",
]


def digest(data):
    return hashlib.sha256(data).hexdigest()


def norm(text):
    return re.sub(
        r"[^\w]+", " ", unicodedata.normalize("NFKC", text).casefold()
    ).strip()


def json_file(path, value):
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def protect():
    """Fingerprint existing active data, including all final-test/calibration files."""
    return {
        p.relative_to(ROOT).as_posix(): digest(p.read_bytes())
        for directory in (DATA / "evaluation", DATA / "training", DATA / "corpus")
        for p in directory.rglob("*")
        if p.is_file()
    }


def read_rows(path):
    if path.suffix == ".csv":
        with path.open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream)
            assert reader.fieldnames == FIELDS, path.name
            return [(n, dict(row)) for n, row in enumerate(reader, 2)], None, None
    workbook = openpyxl.load_workbook(path, read_only=True, data_only=True)
    try:
        values = list(workbook["All_Questions"].values)
        assert list(values[0]) == FIELDS, path.name
        rows = [
            (n, dict(zip(FIELDS, ["" if v is None else v for v in row])))
            for n, row in enumerate(values[1:], 2)
            if any(v is not None for v in row)
        ]
        # Language tabs mirror All_Questions. Do not ingest them a second time.
        for sheet, language in (("French", "FR"), ("English", "EN"), ("Arabic", "AR")):
            tab = list(workbook[sheet].values)
            assert list(tab[0]) == FIELDS
            actual = [
                dict(zip(FIELDS, ["" if v is None else v for v in row]))
                for row in tab[1:]
                if any(v is not None for v in row)
            ]
            assert actual == [r for _, r in rows if r["Language"] == language], (
                path.name,
                sheet,
            )
        return rows, "All_Questions", {s.title: s.max_row for s in workbook}
    finally:
        workbook.close()


def tokens(text):
    stop = {
        "the",
        "is",
        "a",
        "an",
        "to",
        "for",
        "of",
        "in",
        "do",
        "does",
        "i",
        "can",
        "what",
        "how",
        "my",
        "at",
        "and",
        "with",
        "on",
        "le",
        "la",
        "les",
        "de",
        "du",
        "des",
        "un",
        "une",
        "et",
        "en",
        "pour",
        "je",
        "est",
        "que",
        "qui",
        "quel",
        "quelle",
        "quels",
        "quelles",
        "comment",
        "mon",
        "ma",
        "mes",
        "il",
        "elle",
        "au",
        "aux",
        "à",
    }
    return {t for t in norm(text).split() if len(t) > 2 and t not in stop}


def main(input_dir):
    before = protect()
    raw_dir = DATA / "raw/question_bank" / RELEASE
    output = DATA / "question_bank" / RELEASE
    raw_dir.mkdir(parents=True, exist_ok=True)
    output.mkdir(parents=True, exist_ok=True)
    groups = defaultdict(list)
    identifiers = defaultdict(set)
    inventory = []
    full_sets = {}
    for name in FILES:
        path = input_dir / name
        records, sheet, tab_rows = read_rows(path)
        assert len(records) == (600 if name.endswith("600.csv") else 300), name
        source_sha = digest(path.read_bytes())
        target = raw_dir / name
        if path.resolve() != target.resolve():
            shutil.copy2(path, target)
        assert digest(target.read_bytes()) == source_sha
        full_sets[name] = {
            json.dumps(r, sort_keys=True, ensure_ascii=False) for _, r in records
        }
        inventory.append(
            {
                "file": target.relative_to(ROOT).as_posix(),
                "sha256": source_sha,
                "rows_imported": len(records),
                "sheet_imported": sheet,
                "sheet_rows_including_headers": tab_rows,
                "languages": dict(Counter(r["Language"] for _, r in records)),
            }
        )
        for number, record in records:
            assert set(record) == set(FIELDS) and all(
                isinstance(v, str) for v in record.values()
            )
            language = record["Language"].lower()
            assert language in {"fr", "en", "ar"} and record["Question"].strip()
            assert record["Answerability"] in {
                "Answerable",
                "Not_Documented",
                "Requires_Administration",
            }
            key = language, norm(record["Question"])
            groups[key].append(
                {
                    "record": record,
                    "file": target.relative_to(ROOT).as_posix(),
                    "row": number,
                    "sheet": sheet,
                    "file_sha256": source_sha,
                }
            )
            identifiers[record["ID"]].add(key)

    equivalents = {
        "generic_csv_equals_xlsx": full_sets[FILES[0]] == full_sets[FILES[1]],
        "specific_csv_equals_xlsx": full_sets[FILES[2]] == full_sets[FILES[3]],
        "600_csv_equals_specific_lots": full_sets[FILES[6]]
        == full_sets[FILES[3]] | full_sets[FILES[5]],
    }
    assert all(equivalents.values())
    existing = []
    for directory in (DATA / "evaluation", DATA / "training"):
        for path in directory.rglob("*.jsonl"):
            for line in path.read_text(encoding="utf-8-sig").splitlines():
                if not line.strip():
                    continue
                q = json.loads(line)
                if q.get("question") and q.get("language") in {"fr", "en", "ar"}:
                    existing.append(
                        {
                            "qid": q.get("qid"),
                            "language": q["language"],
                            "question": q["question"],
                            "file": path.relative_to(ROOT).as_posix(),
                        }
                    )
    existing_tokens = [(q, tokens(q["question"])) for q in existing]
    candidates = []
    for (language, question_key), references in sorted(groups.items()):
        first = references[0]["record"]
        qid = (
            "WEB-"
            + language.upper()
            + "-"
            + digest((language + "\n" + question_key).encode())[:12]
        )
        urls = sorted(
            {r["record"]["Source_URL"] for r in references if r["record"]["Source_URL"]}
        )
        labels = sorted({r["record"]["Answerability"] for r in references})
        exact = [
            q
            for q in existing
            if q["language"] == language and norm(q["question"]) == question_key
        ]
        qt = tokens(first["Question"])
        approximate = []
        for q, ts in existing_tokens:
            if q["language"] != language or not qt or not ts:
                continue
            union = qt | ts
            similarity = len(qt & ts) / len(union)
            if similarity >= 0.35 and len(qt & ts) >= 3:
                approximate.append(
                    {
                        "qid": q["qid"],
                        "file": q["file"],
                        "question": q["question"],
                        "token_jaccard": round(similarity, 4),
                    }
                )
        approximate = sorted(approximate, key=lambda q: -q["token_jaccard"])
        dedup_hints = {(q["qid"], q["file"]): q for q in approximate}
        flags = [
            "reference_answer_missing",
            "gold_pages_unmapped",
            "answerability_unverified",
            "split_and_intent_overlap_review_required",
        ]
        if not urls:
            flags.append("source_url_missing")
        if urls and all(urlsplit(u).path in ("", "/", "/index.html") for u in urls):
            flags.append("homepage_only_not_evidence")
        if language == "ar" and re.search(r"[A-Za-z]", first["Question"]):
            flags.append("arabic_contains_latin_review_if_fully_arabic_required")
        if exact:
            flags.append("exact_overlap_with_existing_split")
        if approximate:
            flags.append("possible_lexical_overlap_with_existing_split")
        variants = {
            json.dumps(r["record"], sort_keys=True, ensure_ascii=False): r["record"]
            for r in references
        }
        candidate = {
            "qid": qid,
            "question": first["Question"],
            "language": language,
            "category": first["Category"],
            "intent": first["Intent"],
            "sub_intent": first["Sub_intent"],
            "intent_group": None,
            "keywords": first["Keywords"],
            "expected_information": first["Expected_information"],
            "source_urls": urls,
            "submitted_answerability": labels,
            "answerable": None,
            "reference_answer": None,
            "gold_pages": [],
            "evidence": [],
            "corpus_id": None,
            "split": "unassigned_question_pool",
            "origin": "user_supplied_website_inspired_generation_method_unverified",
            "human_review_status": "pending",
            "source_verification_status": "not_checked_against_website",
            "approved_for_training": False,
            "approved_for_calibration": False,
            "approved_for_final_test": False,
            "quality_flags": flags,
            "existing_exact_matches": exact,
            "existing_lexical_matches": list(dedup_hints.values())[:3],
            "source_records": [
                {k: v for k, v in r.items() if k != "record"}
                | {"original_id": r["record"]["ID"]}
                for r in references
            ],
        }
        if len(variants) > 1:
            candidate["submitted_record_variants"] = list(variants.values())
        candidates.append(candidate)

    jsonl = output / "questions_candidates.jsonl"
    jsonl.write_text(
        "".join(json.dumps(q, ensure_ascii=False) + "\n" for q in candidates),
        encoding="utf-8",
    )
    assert len(candidates) == 1200 and len({q["qid"] for q in candidates}) == 1200
    assert Counter(q["language"] for q in candidates) == {
        "fr": 400,
        "en": 400,
        "ar": 400,
    }
    assert sum(len(q["source_records"]) for q in candidates) == 2400
    saved = [
        json.loads(line) for line in jsonl.read_text(encoding="utf-8").splitlines()
    ]
    assert saved == candidates
    assert all(
        q["answerable"] is None
        and not q["approved_for_training"]
        and not q["approved_for_calibration"]
        and not q["approved_for_final_test"]
        for q in saved
    )
    assert before == protect(), "An existing corpus or split was unexpectedly changed"
    stats = {
        "release": RELEASE,
        "rows_from_primary_tables": 2400,
        "unique_questions_normalized": len(candidates),
        "duplicate_occurrences_removed": 1200,
        "original_ids_reused_for_different_questions": sum(
            len(v) > 1 for v in identifiers.values()
        ),
        "by_language": dict(Counter(q["language"] for q in candidates)),
        "by_category": dict(Counter(q["category"] for q in candidates)),
        "submitted_labels_not_verified": dict(
            Counter(label for q in candidates for label in q["submitted_answerability"])
        ),
        "missing_source_url": sum(not q["source_urls"] for q in candidates),
        "homepage_only": sum(
            "homepage_only_not_evidence" in q["quality_flags"] for q in candidates
        ),
        "arabic_with_latin": sum(
            "arabic_contains_latin_review_if_fully_arabic_required"
            in q["quality_flags"]
            for q in candidates
        ),
        "exact_existing_overlap_questions": sum(
            bool(q["existing_exact_matches"]) for q in candidates
        ),
        "possible_lexical_overlap_questions": sum(
            bool(q["existing_lexical_matches"]) for q in candidates
        ),
        "label_conflicts_among_duplicate_questions": sum(
            len(q["submitted_answerability"]) > 1 for q in candidates
        ),
        "equivalent_exports_verified": equivalents,
        "corpus_and_active_splits_unchanged": True,
        "protected_file_count": len(before),
        "protected_sha256": before,
        "candidate_file_sha256": digest(jsonl.read_bytes()),
        "limitations": [
            "No reference answers or page evidence supplied",
            "No website claims or submitted labels validated",
            "Lexical overlap hints are incomplete; translations and semantic paraphrases require human split review",
            "A URL and an expected information description do not constitute answer evidence",
        ],
    }
    json_file(output / "audit.json", stats)
    json_file(
        output / "source_files.json",
        {
            "files": inventory,
            "rules": "Read All_Questions once; language tabs reconciled, not counted again; normalize question + language, preserve provenance and original bytes.",
        },
    )
    (output / "duplicate_groups.jsonl").write_text(
        "".join(
            json.dumps(
                {"qid": q["qid"], "source_records": q["source_records"]},
                ensure_ascii=False,
            )
            + "\n"
            for q in candidates
            if len(q["source_records"]) > 1
        ),
        encoding="utf-8",
    )
    print(
        json.dumps(
            {
                k: v
                for k, v in stats.items()
                if k not in {"protected_sha256", "by_category", "limitations"}
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input-dir", type=Path, default=DATA / "raw/question_bank" / RELEASE
    )
    main(parser.parse_args().input_dir)
