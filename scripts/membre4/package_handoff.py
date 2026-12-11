"""Create and verify a self-contained local M4 handoff, without publishing it."""

import csv, importlib.metadata, json, sys, unittest
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
from build_data import ROOT, DATA, dump, csvout
import test_evaluate


def main():
    snapshot = json.loads(
        (DATA / "corpus/corpus_snapshot.json").read_text(encoding="utf-8")
    )
    template = DATA / "evaluation/test/test_humain_90_A_COMPLETER.csv"
    rows = list(csv.DictReader(template.open(encoding="utf-8-sig", newline="")))
    if all(
        not r["question"] and r["human_review_status"] == "not_written" for r in rows
    ):
        for r in rows:
            r["corpus_id"] = snapshot["review_corpus_id"]
            r.setdefault("annotation_reason", "")
        csvout(template, rows)
    result = unittest.TextTestRunner(verbosity=1).run(
        unittest.defaultTestLoader.loadTestsFromModule(test_evaluate)
    )
    dump(
        DATA / "evaluation/results/evaluator_tests.json",
        {
            "tests_run": result.testsRun,
            "failures": len(result.failures),
            "errors": len(result.errors),
            "passed": result.wasSuccessful(),
        },
    )
    if not result.wasSuccessful():
        raise SystemExit(1)
    req = ROOT / "scripts/membre4/requirements_m4.txt"
    req.write_text(
        "".join(
            f"{name}=={importlib.metadata.version(name)}\n"
            for name in ["pypdf", "openpyxl", "pydantic", "numpy"]
        ),
        encoding="utf-8",
    )
    local = (
        ROOT
        if (ROOT / "src").is_dir()
        else ROOT / "repo_review/student-life-assistant-main"
    )
    compatibility = []
    for rel in [
        "src/__init__.py",
        "src/common/__init__.py",
        "src/common/schemas.py",
        "src/evaluation/__init__.py",
        "src/evaluation/m4_eval.py",
        "src/ingestion/__init__.py",
        "src/ingestion/loader.py",
        "src/ingestion/cleaning.py",
        "src/ingestion/chunking.py",
        "src/ingestion/tables.py",
        "src/retrieval/__init__.py",
        "src/retrieval/bm25.py",
        "src/retrieval/retriever.py",
        "src/retrieval/embedders.py",
        "training/__init__.py",
        "training/embeddings/__init__.py",
        "training/embeddings/data.py",
    ]:
        file = local / rel
        if file.is_file():
            compatibility.append(file)
    files = sorted(
        p
        for folder in [DATA, ROOT / "scripts/membre4", ROOT / "docs/membre4"]
        for p in folder.rglob("*")
        if p.is_file() and "__pycache__" not in p.parts
    )
    files += compatibility
    cdc = ROOT / "docs/cahier_des_charges.docx"
    if cdc.is_file():
        files.append(cdc)
    out = ROOT / "livrables/PACK_MEMBRE4_ESPRIM_2026-11-23.zip"
    out.parent.mkdir(exist_ok=True)
    with ZipFile(out, "w", ZIP_DEFLATED) as z:
        for p in files:
            z.write(p, p.relative_to(ROOT).as_posix())
    with ZipFile(out) as z:
        assert z.testzip() is None
        assert "data/raw/reglement/Reglement_interne_ESPRIM.pdf" in z.namelist()
        assert "data/evaluation/test/questions_test.jsonl" in z.namelist()
    print(
        json.dumps(
            {
                "pack": str(out),
                "file_count": len(files),
                "bytes": out.stat().st_size,
                "tests_passed": result.testsRun,
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
