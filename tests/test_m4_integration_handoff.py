import json
from pathlib import Path

import pytest

from scripts.run_followup_eval import run
from src.evaluation.m4_eval import readl
from src.ingestion.chunking import build_chunks
from src.ingestion.loader import load_corpus
from src.retrieval.embedders import HashingEmbedder
from src.retrieval.retriever import DenseRetriever

ROOT = Path(__file__).resolve().parents[1]


def test_followup_ablation_gate_and_independent_controls():
    rows = readl(ROOT / "data/evaluation/conversation/dev_followup_v1/conversations_18_A_RELIRE.jsonl")
    assert len(rows) == 18 and sum(not q["should_use_history"] for q in rows) == 6
    assert sum(not q["answerable"] for q in rows) == 3
    assert all(not q["approved_for_final_test"] and not q["approved_for_calibration"] for q in rows)
    corpus = load_corpus(ROOT / "data", snapshot="core")
    retriever = DenseRetriever(HashingEmbedder(), build_chunks(corpus.pages, 300, 50))
    with pytest.raises(ValueError, match="Human review pending"):
        run(rows, retriever, corpus.corpus_id)
    result = run(rows, retriever, corpus.corpus_id, allow_provisional=True)
    assert result["kind"] == "provisional_conversational_DEV_diagnostic"
    assert len(result["query_audit"]) == 18
    assert result["independent_queries_modified"] == sum(q["changed"] and not q["should_use_history"] for q in result["query_audit"])
    assert result["reports"]["raw"]["all"]["metrics"]["all"]["n_answerable"] == 15
    with pytest.raises(ValueError, match="corpus mismatch"):
        run(rows, retriever, "wrong", allow_provisional=True)


def test_document_registry_does_not_invent_official_urls_or_permissions():
    path = ROOT / "docs/membre4/integration_2026-12-09/document_access_registry.json"
    records = json.loads(path.read_text(encoding="utf-8"))["documents"]
    assert {r["doc_id"] for r in records} == {"DOC004", "DOC005", "DOC006", "DOC008", "CAP001", "CAP002"}
    for r in records:
        assert r["official_source_url"] is None and r["public_download_route"] is None
        assert r["public_serving_authorization"] != "authorized"
        assert (ROOT / "data" / r["file"]).is_file()
