"""Tests du retriever de production et de son branchement dans le pipeline / l'API."""

import json

from fastapi.testclient import TestClient

from src.pipeline import build_pipeline
from src.retrieval.service import build_retriever

PAGES = [
    {"source_id": "DOC2", "page": 3, "text": "INSTRUCTIONS POUR LES STAGES\n6. Remettre une attestation, "
     "un journal et un rapport de stage."},
    {"source_id": "DOC2", "page": 2, "text": "FICHE D'ACCORD\nNom de l'entreprise …"},
]
MANIFEST = [{"source_id": "DOC2", "index_default": True, "family": "STAGE",
             "source_url": "https://esprim.tn/doc2.pdf", "file": "documents/doc2.pdf"}]


def make_pack(tmp_path):
    (tmp_path / "corpus").mkdir(parents=True)
    (tmp_path / "corpus" / "manifest.json").write_text(json.dumps(MANIFEST), encoding="utf-8")
    (tmp_path / "corpus" / "pages.jsonl").write_text(
        "\n".join(json.dumps(p, ensure_ascii=False) for p in PAGES), encoding="utf-8")
    return tmp_path


def test_index_is_saved_and_reloaded(tmp_path):
    pack = make_pack(tmp_path / "pack")
    index = tmp_path / "index"
    first = build_retriever(pack, model="hashing-test", index_dir=index)
    assert (index / "index.json").exists() and (index / "embeddings.npy").exists()
    second = build_retriever(pack, model="hashing-test", index_dir=index)
    q = "rapport de stage"
    assert [p.chunk.chunk_id for p in first.retrieve(q, k=2)] == [p.chunk.chunk_id for p in second.retrieve(q, k=2)]


def test_index_is_rebuilt_when_corpus_changes(tmp_path):
    pack = make_pack(tmp_path / "pack")
    index = tmp_path / "index"
    build_retriever(pack, model="hashing-test", index_dir=index)
    before = json.loads((index / "index.json").read_text())["fingerprint"]
    with open(pack / "corpus" / "pages.jsonl", "a", encoding="utf-8") as f:
        f.write("\n" + json.dumps({"source_id": "DOC2", "page": 1, "text": "Objet : Demande de stage"}))
    retriever = build_retriever(pack, model="hashing-test", index_dir=index)
    assert json.loads((index / "index.json").read_text())["fingerprint"] != before
    assert any(c.page == 1 for c in retriever.chunks)


def test_pipeline_defaults_to_mock(monkeypatch):
    monkeypatch.delenv("RETRIEVER", raising=False)
    monkeypatch.delenv("RERANKER", raising=False)
    monkeypatch.delenv("RERANK_THRESHOLD", raising=False)
    answer = build_pipeline().answer("Comment s'inscrire ?", "fr")
    assert answer.sources and answer.sources[0].doc_id == "doc-demo"


def test_api_returns_real_sources_with_dense_retriever(tmp_path, monkeypatch):
    pack = make_pack(tmp_path / "pack")
    monkeypatch.setenv("RETRIEVER", "dense")
    monkeypatch.setenv("RERANKER", "mock")
    monkeypatch.delenv("RERANK_THRESHOLD", raising=False)
    monkeypatch.setenv("CORPUS_DIR", str(pack))
    monkeypatch.setenv("CORPUS_SNAPSHOT", "")  # pack de test sans snapshots : sources index_default
    monkeypatch.setenv("EMBEDDING_MODEL", "hashing-test")
    monkeypatch.setenv("INDEX_DIR", str(tmp_path / "index"))
    import src.api.main as api

    with TestClient(api.app) as client:  # le pipeline est construit au démarrage
        api.app.state.runtime.loading.result(timeout=30)
        res = client.post("/api/chat", json={"question": "rapport de stage", "language": "fr"})
    body = res.json()
    assert res.status_code == 200 and not body["refused"]
    top = body["sources"][0]
    assert (top["doc_id"], top["page"]) == ("DOC2", 3)
    assert top["source_url"] == "https://esprim.tn/doc2.pdf"
    assert top["title"].startswith("Stage d'été")


def test_production_defaults_follow_team_choice():
    from src.retrieval.service import (
        DEFAULT_CHUNK_SIZE,
        DEFAULT_OVERLAP,
        DEFAULT_SNAPSHOT,
    )

    assert (DEFAULT_SNAPSHOT, DEFAULT_CHUNK_SIZE, DEFAULT_OVERLAP) == ("review", 300, 50)
