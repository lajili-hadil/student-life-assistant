"""Validate provenance, annotation references, source splits and preserved originals."""

import csv, hashlib, json, re
from collections import Counter
from pathlib import Path
from build_data import DATA, ROOT, dump, readl, sha
from evaluate import validate_question


def norm(s):
    return re.sub(r"\s+", " ", s).casefold()


def check():
    manifest = json.loads((DATA / "corpus/manifest.json").read_text(encoding="utf-8"))
    sources = {s["doc_id"]: s for s in manifest}
    assert len(sources) == len(manifest)
    pages = readl(DATA / "corpus/pages.jsonl")
    lookup = {(p["doc_id"], p["page"]): p for p in pages}
    assert len(lookup) == len(pages)
    for s in manifest:
        path = DATA / s["file"]
        assert path.resolve().is_relative_to(DATA.resolve())
        assert path.is_file()
        assert sha(path) == s["sha256"], s["doc_id"]
    for p in pages:
        assert p["doc_id"] in sources
        assert p["source_sha256"] == sources[p["doc_id"]]["sha256"]
        assert p["text_sha256"] == hashlib.sha256(p["text"].encode()).hexdigest()
        assert p["page"] >= 1 and p["page"] <= sources[p["doc_id"]]["page_count"]
    sets = {
        "dev": readl(DATA / "evaluation/dev/questions_dev.jsonl"),
        "calibration": readl(
            DATA / "evaluation/calibration/v2/calibration_a_revalider.jsonl"
        ),
        "train": readl(DATA / "training/train_synthetic_DRAFT.jsonl"),
        "validation": readl(DATA / "training/validation_synthetic_DRAFT.jsonl"),
    }
    all_ids = []
    for split, rows in sets.items():
        for q in rows:
            validate_question(q)
            all_ids.append(q["qid"])
            for g in q["gold_pages"]:
                assert (g["doc_id"], g["page"]) in lookup
            for evidence in q.get("evidence", []):
                assert norm(evidence["quote"]) in norm(
                    lookup[evidence["doc_id"], evidence["page"]]["text"]
                ), (q["qid"], "unsupported literal quote")
    assert len(all_ids) == len(set(all_ids))
    assert (
        len(sets["calibration"]) == 30
        and sum(not q["answerable"] for q in sets["calibration"]) == 15
    )
    assert Counter(q["language"] for q in sets["calibration"]) == {
        "fr": 10,
        "en": 10,
        "ar": 10,
    }
    split = json.loads(
        (DATA / "evaluation/split_manifest.json").read_text(encoding="utf-8")
    )
    groups = [
        set(split[k])
        for k in ["train", "validation", "dev_calibration", "test_reserved"]
    ]
    for i, a in enumerate(groups):
        for b in groups[i + 1 :]:
            assert not a & b
    for name in ["train", "validation"]:
        assert all(set(q["source_doc_ids"]) <= set(split[name]) for q in sets[name])
        assert all(not q["approved_for_training"] for q in sets[name])
    with (DATA / "evaluation/test/test_humain_90_A_COMPLETER.csv").open(
        encoding="utf-8-sig", newline=""
    ) as f:
        slots = list(csv.DictReader(f))
    assert len(slots) == 90 and Counter(q["language"] for q in slots) == {
        "fr": 30,
        "en": 30,
        "ar": 30,
    }
    assert sum(x["target_answerable"] == "False" for x in slots) == 18
    assert not readl(DATA / "evaluation/test/questions_test.jsonl")
    assert not any(x["question"] for x in slots)

    # Reconcile every preparatory transcription total, preserving any source inconsistency as an issue.
    def mins(v):
        if v in {"", ".", "-"}:
            return 0
        h, m = v.split("h")
        return 60 * int(h) + int(m)

    with (DATA / "processed/plans_preparatoire_transcription.csv").open(
        encoding="utf-8-sig", newline=""
    ) as f:
        prepa = list(csv.DictReader(f))
    table_issues = []
    for sid in sorted({r["doc_id"] for r in prepa}):
        rows = [r for r in prepa if r["doc_id"] == sid]
        total = rows[-1]
        assert total["matiere"] == "Total"
        for field in ["volume_hebdo", "cours", "td", "tp"]:
            calculated = sum(mins(r[field]) for r in rows[:-1])
            printed = mins(total[field])
            if calculated != printed:
                table_issues.append(
                    {
                        "doc_id": sid,
                        "field": field,
                        "sum_minutes": calculated,
                        "printed_minutes": printed,
                        "decision": "Preserve literal source, do not silently correct.",
                    }
                )
        assert sum(int(r["coefficient"]) for r in rows[:-1]) == int(
            total["coefficient"]
        )
    # Local core is byte-identical to the initial Wiem PDF snapshot.
    old = json.loads(
        (DATA / "evaluation/calibration/v1/corpus_snapshot.json").read_text(
            encoding="utf-8"
        )
    )
    oldtext = json.dumps(old)
    for sid in ["DOC002", "DOC003"]:
        assert sources[sid]["sha256"] in oldtext
    chunks = {r["chunk_id"]: r for r in readl(DATA / "training/chunks_snapshot.jsonl")}
    for name in ["train", "validation"]:
        for row in readl(DATA / f"training/{name}_pairs_mapped_DRAFT.jsonl"):
            pair = row["pair"]
            assert chunks[pair["positive_chunk_id"]]["doc_id"] in split[name]
            for cid in pair["hard_negative_chunk_ids"]:
                assert chunks[cid]["doc_id"] in split[name]
    report = {
        "checks_passed": True,
        "sources": len(sources),
        "physical_pdf_sources": sum(s["file"].endswith(".pdf") for s in manifest),
        "page_records_including_typed_sheet_image_web_locators": len(pages),
        "calibration_v1_pdf_hashes_unchanged": True,
        "source_disjoint_train_validation_test_proposal": True,
        "literal_evidence_checks": "passed for all positive DEV, calibration and synthetic rows",
        "prepa_total_discrepancies": table_issues,
        "human_validation_completed": False,
        "final_test_ready": False,
        "raw_files_modified": False,
    }
    dump(DATA / "evaluation/results/data_quality_check.json", report)
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    check()
