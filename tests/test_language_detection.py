"""Détection automatique de la langue (F01) : règles de src/api/language.py et branchement dans l'API."""

import logging
from contextlib import contextmanager

import pytest
from fastapi.testclient import TestClient

import src.api.language as language_module
import src.api.main as api
from src.api.language import detect_language, resolve_language
from src.common.interfaces import MockGenerator, MockReranker, MockRetriever
from src.common.schemas import Turn
from src.pipeline import RAGPipeline

AMBIGUOUS = "Stage PFE ?"
ENGLISH_HISTORY = [
    Turn(role="user", content="How do I register for the internship?"),
    Turn(role="assistant", content="You register online before September 15 [p1]."),
]


@pytest.fixture(autouse=True)
def mock_env(monkeypatch):
    monkeypatch.delenv("API_TIMEOUT_S", raising=False)
    monkeypatch.delenv("API_DEBUG_TIMINGS", raising=False)


@pytest.mark.parametrize("text, expected", [
    ("Library opening hours?", "en"),
    ("Registration deadline?", "en"),
    ("Internship agreement?", "en"),
    ("How do I register?", "en"),
    ("Quand rendre la fiche d'accord ?", "fr"),
    ("Comment s'inscrire ?", "fr"),
    ("ما هي مواعيد فتح المكتبة؟", "ar"),
    ("كيف أسجل في الجامعة؟", "ar"),
    ("ما هي شروط تقديم PFE؟", "ar"),  # sigle latin dans une phrase arabe
    (AMBIGUOUS, None),
    ("???", None),
    ("", None),
])
def test_detect_language(text, expected):
    assert detect_language(text) == expected


def test_ambiguous_question_uses_history_then_defaults_to_french():
    assert resolve_language(AMBIGUOUS, ENGLISH_HISTORY) == ("en", "history")
    assert resolve_language(AMBIGUOUS, []) == ("fr", "default")


def test_clear_question_wins_over_history():
    assert resolve_language("Quand rendre la fiche d'accord ?", ENGLISH_HISTORY) == ("fr", "detected")


def test_explicit_language_wins_over_detection():
    assert resolve_language("Library opening hours?", [], "ar") == ("ar", "explicit")


def test_history_is_read_most_recent_first_within_its_limits():
    french = Turn(role="user", content="Quand rendre la fiche d'accord ?")
    assert resolve_language(AMBIGUOUS, [*ENGLISH_HISTORY, french]) == ("fr", "history")
    # au-delà des 10 derniers tours, ou des 500 premiers caractères d'un tour : ignoré
    assert resolve_language(AMBIGUOUS, [*ENGLISH_HISTORY[:1], *[Turn(role="user", content="PFE")] * 10]) == (
        "fr", "default")
    late_english = Turn(role="user", content="PFE " * 125 + "How do I register for the internship?")
    assert resolve_language(AMBIGUOUS, [late_english]) == ("fr", "default")


# --- API ---------------------------------------------------------------------


class LanguageReranker(MockReranker):
    def __init__(self):
        super().__init__()
        self.languages = []

    def set_language(self, language):
        self.languages.append(language)


class LanguageGenerator(MockGenerator):
    def __init__(self, reply_language=None):
        self.languages, self.reply_language = [], reply_language

    def generate(self, query, language, passages, history):
        self.languages.append(language)
        answer = super().generate(query, language, passages, history)
        if self.reply_language:
            answer = answer.model_copy(update={"language": self.reply_language})
        return answer


@contextmanager
def started_client(monkeypatch, generator=None, reranker=None):
    pipeline = RAGPipeline(MockRetriever(), reranker or LanguageReranker(), generator or LanguageGenerator())
    monkeypatch.setattr(api, "build_pipeline", lambda: pipeline)
    with TestClient(api.app) as client:
        api.app.state.runtime.loading.result(timeout=10)
        pipeline.reranker.languages = []  # sans le préchauffage
        pipeline.generator.languages = []
        yield client, pipeline


@pytest.mark.parametrize("body, expected", [
    ({"question": "Library opening hours?"}, "en"),
    ({"question": "Library opening hours?", "language": None}, "en"),  # null = absente
    ({"question": "Quand rendre la fiche d'accord ?"}, "fr"),
    ({"question": "ما هي مواعيد فتح المكتبة؟"}, "ar"),
    ({"question": "Library opening hours?", "language": "fr"}, "fr"),  # la langue explicite l'emporte
    ({"question": AMBIGUOUS}, "fr"),
    ({"question": AMBIGUOUS, "history": [t.model_dump() for t in ENGLISH_HISTORY]}, "en"),
])
def test_chat_uses_the_resolved_language(monkeypatch, body, expected):
    with started_client(monkeypatch) as (client, pipeline):
        res = client.post("/api/chat", json=body)
    assert res.status_code == 200
    assert pipeline.reranker.languages == [expected]  # set_language, avant le reranking
    assert pipeline.generator.languages == [expected]
    assert res.json()["language"] == expected


def test_chat_rejects_an_unsupported_explicit_language(monkeypatch):
    with started_client(monkeypatch) as (client, _):
        assert client.post("/api/chat", json={"question": "Hallo", "language": "de"}).status_code == 422


def test_explicit_language_does_not_run_the_detector(monkeypatch):
    def fail(text):
        raise AssertionError("détection inutile : la langue est fournie")

    monkeypatch.setattr(language_module, "detect_language", fail)
    with started_client(monkeypatch) as (client, _):
        res = client.post("/api/chat", json={"question": "Library opening hours?", "language": "en"})
    assert res.status_code == 200


def test_answer_language_is_forced_and_the_mismatch_is_logged_without_text(monkeypatch, caplog):
    caplog.set_level(logging.INFO, logger="src")
    question = "Library opening hours?"
    with started_client(monkeypatch, generator=LanguageGenerator(reply_language="fr")) as (client, _):
        res = client.post("/api/chat", json={"question": question})
    assert res.json()["language"] == "en"
    assert "language=en source=detected" in caplog.text
    assert "language_llm=fr language_resolved=en" in caplog.text
    assert question not in caplog.text


@pytest.mark.parametrize("body, source", [
    ({"question": "Library opening hours?", "language": "en"}, "explicit"),
    ({"question": "Library opening hours?"}, "detected"),
    ({"question": AMBIGUOUS, "history": [t.model_dump() for t in ENGLISH_HISTORY]}, "history"),
    ({"question": AMBIGUOUS}, "default"),
])
def test_resolution_source_is_logged_without_text(monkeypatch, caplog, body, source):
    caplog.set_level(logging.INFO, logger="src")
    with started_client(monkeypatch) as (client, _):
        client.post("/api/chat", json=body)
    assert f"source={source}" in caplog.text
    assert body["question"] not in caplog.text
    assert "language_llm=" not in caplog.text
