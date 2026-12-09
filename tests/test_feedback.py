"""Tests de POST /api/feedback (M5) : validation, stockage simulé, base indisponible."""

import logging
import os
import uuid
from contextlib import contextmanager

import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg import sql

import src.api.main as api
from src.api.feedback import FeedbackRequest, FeedbackStore, FeedbackUnavailable
from src.app import logic
from src.common.schemas import Answer, Citation

PG_URL = os.getenv("DATABASE_URL")  # lu avant tout test : seul le test PostgreSQL s'en sert
VALID = {"question": "Comment s'inscrire ?", "language": "fr", "answer": "Réponse secrète",
         "sources": ["DOC002"], "refused": False, "rating": 1}


class FakeStore:
    def __init__(self, error: Exception | None = None):
        self.saved, self.error = [], error

    def save(self, feedback: FeedbackRequest) -> None:
        if self.error:
            raise self.error
        self.saved.append(feedback)


@pytest.fixture(autouse=True)
def mock_env(monkeypatch):
    monkeypatch.delenv("RETRIEVER", raising=False)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("GENERATOR", "fake")


@contextmanager
def started(store=None):
    with TestClient(api.app) as client:
        api.app.state.runtime.loading.result(timeout=10)
        if store is not None:
            api.app.state.feedback_store = store
        yield client


def test_valid_feedback_is_stored():
    store = FakeStore()
    with started(store) as client:
        response = client.post("/api/feedback", json=VALID)
    assert response.status_code == 201
    saved = store.saved[0]
    assert saved.rating == 1 and saved.sources == ["DOC002"] and saved.comment is None


def test_comment_is_optional_and_trimmed():
    store = FakeStore()
    with started(store) as client:
        client.post("/api/feedback", json={**VALID, "rating": -1, "comment": "  réponse fausse  "})
    assert store.saved[0].rating == -1 and store.saved[0].comment == "réponse fausse"


@pytest.mark.parametrize("change", [
    {"rating": 0}, {"rating": 2}, {"rating": "oui"}, {"rating": None}, {"language": "de"},
    {"question": "  "}, {"question": "x" * 1001}, {"comment": "x" * 501}, {"refused": "peut-être"},
    {"sources": "DOC002"}, {"sources": ["DOC"] * 21}, {"answer": "x" * 10_001},
])
def test_invalid_feedback_is_rejected(change):
    store = FakeStore()
    with started(store) as client:
        assert client.post("/api/feedback", json={**VALID, **change}).status_code == 422
    assert store.saved == []


def test_missing_field_is_rejected():
    with started(FakeStore()) as client:
        assert client.post("/api/feedback", json={"question": "Q", "rating": 1}).status_code == 422


def test_unavailable_database_gives_503_and_leaves_chat_and_ready_working(caplog):
    with started(FakeStore(FeedbackUnavailable("OperationalError"))) as client:
        with caplog.at_level(logging.INFO):
            assert client.post("/api/feedback", json=VALID).status_code == 503
        assert client.get("/ready").status_code == 200
        chat = client.post("/api/chat", json={"question": "Comment s'inscrire ?", "language": "fr"})
        assert chat.status_code == 200
    assert "Comment s'inscrire" not in caplog.text and "Réponse secrète" not in caplog.text


def test_missing_database_url_gives_503():
    with started() as client:  # store réel, DATABASE_URL absente
        assert client.post("/api/feedback", json=VALID).status_code == 503
        assert client.get("/health").status_code == 200


def test_psycopg_errors_become_feedback_unavailable(monkeypatch):
    def refuse(*args, **kwargs):
        raise psycopg.OperationalError("connexion refusée à db:5432 pour assistant")

    monkeypatch.setattr(psycopg, "connect", refuse)
    store = FeedbackStore("postgresql://u:p@db:5432/assistant")
    with pytest.raises(FeedbackUnavailable) as error:
        store.save(FeedbackRequest(**VALID))
    assert str(error.value) == "OperationalError"  # ni hôte, ni utilisateur, ni texte
    store.try_init()  # au démarrage : journalise, ne lève pas


def test_interface_payload_matches_the_api_contract():
    answer = Answer(answer="Réponse", language="ar", refused=False,
                    sources=[Citation(doc_id="DOC002", title="T", page=1, source_url="")])
    payload = {**logic.feedback_record("Question ?", answer), "rating": 1}
    assert FeedbackRequest.model_validate(payload).sources == ["DOC002"]


def test_interface_gets_201_from_the_real_api_and_false_on_503():
    record = logic.feedback_record("Question ?", Answer(answer="Réponse", language="fr"))
    with started(FakeStore()) as client:
        assert logic.send_feedback(record, 1, client=client, base_url="http://testserver") is True
    with started(FakeStore(FeedbackUnavailable("x"))) as client:
        assert logic.send_feedback(record, 1, client=client, base_url="http://testserver") is False


@pytest.mark.skipif(not PG_URL, reason="DATABASE_URL absente : pas de base PostgreSQL")
def test_postgres_roundtrip_on_a_throwaway_table():
    table = f"feedback_test_{uuid.uuid4().hex[:8]}"
    store = FeedbackStore(PG_URL, table=table)
    try:
        store.try_init()
        store.save(FeedbackRequest(**VALID, comment="ok"))
        store.save(FeedbackRequest(**{**VALID, "sources": [], "refused": True, "rating": -1}))
        with psycopg.connect(PG_URL) as conn:
            rows = conn.execute(sql.SQL("SELECT question, sources, refused, rating, comment, created_at "
                                        "FROM {} ORDER BY id").format(sql.Identifier(table))).fetchall()
        assert [row[:5] for row in rows] == [
            ("Comment s'inscrire ?", ["DOC002"], False, 1, "ok"),
            ("Comment s'inscrire ?", [], True, -1, None)]
        assert rows[0][5] is not None
    finally:
        with psycopg.connect(PG_URL) as conn:
            conn.execute(sql.SQL("DROP TABLE IF EXISTS {}").format(sql.Identifier(table)))
