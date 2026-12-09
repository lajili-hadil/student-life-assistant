"""Tests de GET /api/procedures et GET /api/clubs (F04, F05, F07)."""

import json
from contextlib import contextmanager
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import src.api.main as api

REPO_DATA = Path(__file__).resolve().parents[1] / "data"


@pytest.fixture(autouse=True)
def mock_env(monkeypatch):
    monkeypatch.delenv("RETRIEVER", raising=False)
    monkeypatch.setenv("GENERATOR", "fake")


@contextmanager
def started():
    with TestClient(api.app) as client:
        api.app.state.runtime.loading.result(timeout=10)
        yield client


@pytest.fixture
def pack(tmp_path, monkeypatch):
    root = tmp_path / "pack"
    (root / "corpus").mkdir(parents=True)
    (root / "content").mkdir()
    manifest = [{"source_id": "DOC002", "doc_id": "DOC002", "title": "Stage de perfectionnement"},
                {"source_id": "DOC008", "doc_id": "DOC008", "title": "Clubs et activités"}]
    (root / "corpus" / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    procedures = [{
        "procedure_id": "PROC001", "title": "Demander un stage", "scope": "Stage d'été",
        "pieces": ["Fiche d'accord"], "sources": [{"doc_id": "DOC002", "page": 3}],
        "steps": [{"order": 2, "action": "Deuxième", "source": {"doc_id": "DOC002", "page": 3}},
                  {"order": 1, "action": "Première", "source": {"doc_id": "DOC002", "page": 3}}],
        "contact": {"service": "Administration", "email": None, "status": "à confirmer"},
        "unknown": ["Délai"], "status": "school_validation_reported",
    }]
    clubs = [{"club_id": "CLUB001", "name": "IEEE", "responsable_as_printed": "Nom Personnel",
              "approved_in_source": True, "period": "2025-2026", "source": {"doc_id": "DOC008", "page": 1}},
             {"club_id": "CLUB099", "name": "Non approuvé", "approved_in_source": False}]
    events = [{"event_id": "EVT001", "title": "Hackathon", "date_as_printed": "2025-11-29",
               "upcoming": False, "warning": "Historique.", "source": {"doc_id": "DOC008", "page": 6}}]
    for name, data in (("procedures.json", procedures), ("clubs.json", clubs),
                       ("evenements_historique.json", events)):
        (root / "content" / name).write_text(json.dumps(data), encoding="utf-8")
    monkeypatch.setenv("CORPUS_DIR", str(root))
    return root


def test_procedures_keep_steps_in_order_with_sources_and_titles(pack):
    with started() as client:
        body = client.get("/api/procedures").json()
    assert body["content_language"] == "fr"
    (proc,) = body["procedures"]
    assert proc["id"] == "PROC001" and proc["pieces"] == ["Fiche d'accord"]
    assert [s["action"] for s in proc["steps"]] == ["Première", "Deuxième"]
    assert proc["steps"][0]["source"] == {"doc_id": "DOC002", "page": 3, "title": "Stage de perfectionnement"}
    assert proc["contact"] == {"service": "Administration", "email": None, "note": "à confirmer"}
    assert proc["unknown"] == ["Délai"]


def test_clubs_hide_personal_names_and_unapproved_clubs(pack):
    with started() as client:
        body = client.get("/api/clubs").json()
    assert [c["name"] for c in body["clubs"]] == ["IEEE"]
    assert "Nom Personnel" not in json.dumps(body)
    assert body["clubs"][0]["source"]["title"] == "Clubs et activités"
    assert body["events"][0]["upcoming"] is False and body["events"][0]["warning"] == "Historique."


def test_missing_content_gives_empty_lists(tmp_path, monkeypatch):
    monkeypatch.setenv("CORPUS_DIR", str(tmp_path))
    with started() as client:
        assert client.get("/api/procedures").json()["procedures"] == []
        assert client.get("/api/clubs").json() == {"content_language": "fr", "clubs": [], "events": []}


def test_repository_content_is_served(monkeypatch):
    """Les vrais fichiers de M4 : 4 procédures, 9 clubs approuvés dans la source sur 11, étapes sourcées."""
    monkeypatch.setenv("CORPUS_DIR", str(REPO_DATA))
    with started() as client:
        procs = client.get("/api/procedures").json()["procedures"]
        clubs = client.get("/api/clubs").json()
    assert len(procs) == 4 and all(p["steps"] for p in procs)
    assert all(s["source"] and s["source"]["page"] for p in procs for s in p["steps"])
    names = {c["name"] for c in clubs["clubs"]}
    assert len(names) == 9 and not names & {"MecaEsprim", "Sport"} and not any(e["upcoming"] for e in clubs["events"])
