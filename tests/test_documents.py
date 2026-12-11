"""Tests de GET /api/documents (M5) : manifest, sélection, accès public, traversée de chemin."""

import json
from contextlib import contextmanager
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import src.api.main as api
from src.app import logic
from src.ingestion.loader import load_manifest

NOT_FOUND = {"detail": "document introuvable"}


def entry(doc_id: str, file: str, scope: str = "public_site", index_default: bool = False) -> dict:
    return {"source_id": doc_id, "doc_id": doc_id, "file": file, "access_scope": scope,
            "index_default": index_default}


@pytest.fixture
def pack(tmp_path, monkeypatch):
    """Corpus de test : un public, un fourni (xlsx), et des entrées piégées du manifest."""
    root = tmp_path / "pack"
    (root / "corpus").mkdir(parents=True)
    (root / "raw").mkdir()
    (root / "raw" / "pub.pdf").write_bytes(b"%PDF-1.4 public")
    (root / "raw" / "Plan été.xlsx").write_bytes(b"PK xlsx")
    (root / "raw" / "autre.pdf").write_bytes(b"%PDF-1.4 hors snapshot")
    (root / "raw" / "prog.exe").write_bytes(b"MZ")
    (tmp_path / "secret.txt").write_text("secret")  # hors du corpus
    manifest = [entry("PUB", "raw/pub.pdf"), entry("PRIV", "raw/Plan été.xlsx", "user_provided"),
                entry("ARCH", "raw/autre.pdf", index_default=True),
                entry("TRAP", "../secret.txt"), entry("MISSING", "raw/absent.pdf"),
                entry("EXE", "raw/prog.exe")]
    (root / "corpus" / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    review = [{"doc_id": doc_id} for doc_id in ("PUB", "PRIV", "TRAP", "MISSING", "EXE")]
    (root / "corpus" / "corpus_snapshot.json").write_text(
        json.dumps({"review_corpus_id": "test", "review_sources": review}), encoding="utf-8")
    monkeypatch.setenv("CORPUS_DIR", str(root))
    monkeypatch.setenv("CORPUS_SNAPSHOT", "review")
    monkeypatch.delenv("DOCUMENTS_PUBLIC_ONLY", raising=False)
    return root


@pytest.fixture(autouse=True)
def mock_env(monkeypatch):
    monkeypatch.delenv("RETRIEVER", raising=False)
    monkeypatch.setenv("GENERATOR", "fake")


@contextmanager
def started():
    with TestClient(api.app) as client:
        api.app.state.runtime.loading.result(timeout=10)
        yield client


def test_only_public_documents_are_served_by_default(pack):
    with started() as client:
        assert client.get("/api/documents").json() == {"documents": ["PUB"]}
        response = client.get("/api/documents/PUB")
    assert response.status_code == 200 and response.content == b"%PDF-1.4 public"
    assert response.headers["content-type"] == "application/pdf"
    assert response.headers["content-disposition"].startswith("inline")
    assert response.headers["x-content-type-options"] == "nosniff"


@pytest.mark.parametrize("value", ["0", "false", "OFF"])
def test_public_only_off_serves_the_whole_snapshot(pack, monkeypatch, value):
    monkeypatch.setenv("DOCUMENTS_PUBLIC_ONLY", value)
    with started() as client:
        # exclus : TRAP (hors corpus), MISSING (absent), EXE (type inconnu) ; ARCH : hors snapshot
        assert client.get("/api/documents").json() == {"documents": ["PRIV", "PUB"]}
        response = client.get("/api/documents/PRIV")
    assert response.headers["content-type"].startswith("application/vnd.openxmlformats")
    assert "filename*=utf-8''Plan%20%C3%A9t%C3%A9.xlsx" in response.headers["content-disposition"]


@pytest.mark.parametrize("value", ["1", "", "peut-être"])
def test_public_only_stays_on_for_any_other_value(pack, monkeypatch, value):
    monkeypatch.setenv("DOCUMENTS_PUBLIC_ONLY", value)
    with started() as client:
        assert client.get("/api/documents").json() == {"documents": ["PUB"]}


def test_every_refusal_is_the_same_404(pack, monkeypatch):
    with started() as client:
        for doc_id in ("PRIV", "ARCH", "TRAP", "MISSING", "EXE", "INCONNU"):
            response = client.get(f"/api/documents/{doc_id}")
            assert (response.status_code, response.json()) == (404, NOT_FOUND), doc_id
        monkeypatch.setenv("DOCUMENTS_PUBLIC_ONLY", "0")
        for doc_id in ("ARCH", "TRAP", "MISSING", "EXE"):
            assert client.get(f"/api/documents/{doc_id}").status_code == 404, doc_id


@pytest.mark.parametrize("path", [
    "/api/documents/..%2Fsecret.txt", "/api/documents/%2e%2e%2fsecret.txt",
    "/api/documents/../secret.txt", "/api/documents//etc/passwd", "/api/documents/raw%2Fpub.pdf",
    "/api/documents/C:%5Cwindows%5Cwin.ini", "/api/documents/PUB%00", "/api/documents/pub.pdf"])
def test_path_traversal_never_serves_a_file(pack, monkeypatch, path):
    monkeypatch.setenv("DOCUMENTS_PUBLIC_ONLY", "0")
    with started() as client:
        response = client.get(path)
    assert response.status_code == 404 and b"secret" not in response.content


def test_without_corpus_dir_the_404_is_clean(monkeypatch):
    monkeypatch.delenv("CORPUS_DIR", raising=False)
    with started() as client:
        assert client.get("/api/documents").json() == {"documents": []}
        response = client.get("/api/documents/DOC002")
    assert (response.status_code, response.json()) == (404, NOT_FOUND)


def test_unreadable_manifest_serves_nothing(pack):
    (pack / "corpus" / "manifest.json").write_text("pas du json", encoding="utf-8")
    with started() as client:
        assert client.get("/api/documents").json() == {"documents": []}
        assert client.get("/api/documents/PUB").status_code == 404


def test_selection_follows_corpus_snapshot(pack, monkeypatch):
    monkeypatch.setenv("CORPUS_SNAPSHOT", "")  # vide : sources index_default, comme le retriever
    with started() as client:
        assert client.get("/api/documents").json() == {"documents": ["ARCH"]}
        monkeypatch.setenv("CORPUS_SNAPSHOT", "inconnu")
        assert client.get("/api/documents").json() == {"documents": []}


def test_interface_reads_the_real_list(pack):
    with started() as client:
        ids = logic.fetch_servable_documents(client=client, base_url="http://testserver")
    assert ids == frozenset({"PUB"})


def test_real_manifest_exposes_only_public_sources_by_default(monkeypatch):
    data = Path(__file__).resolve().parent.parent / "data"
    for name in ("CORPUS_SNAPSHOT", "DOCUMENTS_PUBLIC_ONLY"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("CORPUS_DIR", str(data))
    manifest = load_manifest(data)
    with started() as client:
        ids = client.get("/api/documents").json()["documents"]
        assert ids and all(manifest[i]["access_scope"] == "public_site" for i in ids)
        assert all(client.get(f"/api/documents/{i}").status_code == 200 for i in ids)
