"""Tests de scripts/smoke_pipeline.py : contre l'API mock (TestClient) et contre de fausses réponses."""

import json
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

import src.api.main as api
from scripts import smoke_pipeline as smoke
from src.common.interfaces import MockGenerator, MockReranker, MockRetriever
from src.pipeline import RAGPipeline

DEV = Path("data/evaluation/dev/questions_dev.jsonl")
ANSWER = {"answer": "Texte [1].", "language": "fr", "refused": False,
          "sources": [{"doc_id": "DOC002", "title": "t", "page": 1, "source_url": ""}]}


@pytest.fixture
def api_client(monkeypatch):
    for name in ("RETRIEVER", "RERANKER", "RERANK_THRESHOLD", "API_TIMEOUT_S"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("GENERATOR", "fake")
    monkeypatch.setenv("API_DEBUG_TIMINGS", "1")
    with TestClient(api.app) as client:
        api.app.state.runtime.loading.result(timeout=10)
        yield client


def fake_api(handler) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler), base_url="http://api")


def test_cases_are_dev_questions_three_per_language():
    dev = {row["qid"]: row for row in map(json.loads, DEV.read_text(encoding="utf-8-sig").splitlines())}
    for qid, language, question, expect_answer in smoke.CASES:
        assert (dev[qid]["language"], dev[qid]["question"], dev[qid]["answerable"]) == (
            language, question, expect_answer)
    for language in ("fr", "en", "ar"):
        assert [c[3] for c in smoke.CASES if c[1] == language].count(False) == 1
        assert len([c for c in smoke.CASES if c[1] == language]) == 3


def test_mock_api_passes_with_warnings_and_shows_server_timing(api_client, capsys):
    assert smoke.main([], client=api_client) == 0
    out = capsys.readouterr().out
    assert out.count("AVERTISSEMENT") == 3 and "non refusée" in out  # le mock ne refuse jamais
    assert "0 échec(s)" in out and "marqueurs=[p1]" in out and "retrieve;dur=" in out


def test_strict_fails_when_an_unanswerable_question_is_answered(api_client):
    assert smoke.main(["--strict"], client=api_client) == 1


def test_refused_answerable_questions_fail(api_client, capsys):
    pipeline = RAGPipeline(MockRetriever(), MockReranker(threshold=2.0), MockGenerator())
    api.app.state.runtime.pipeline = pipeline
    assert smoke.main([], client=api_client) == 1
    assert capsys.readouterr().out.count("ECHEC") == 6  # les trois questions sans réponse sont refusées


def test_http_error_fails(monkeypatch, capsys):
    monkeypatch.setenv("GENERATOR", "inconnu")  # le chargement échoue : /api/chat répond 503
    with TestClient(api.app) as client:
        api.app.state.runtime.loading.result(timeout=10)
        assert smoke.main([], client=client) == 1
    assert capsys.readouterr().out.count("HTTP 503") == 2 * len(smoke.CASES)  # ligne + échec


def test_unusable_answers_are_reported():
    def handler(request):
        if "boom" in request.read().decode():
            raise httpx.ReadTimeout("lent", request=request)
        return httpx.Response(200, json={**ANSWER, "answer": "Texte [3].", "language": "en"})

    line, problems, warnings = smoke.ask(fake_api(handler), "Q1", "fr", "x", True)
    assert problems == [] and "marqueur [3] sans source" in warnings and "langue reçue : en" in warnings
    assert "marqueurs=[3]" in line
    assert smoke.ask(fake_api(handler), "Q2", "fr", "boom", True)[1] == ["erreur HTTP"]
    bad = fake_api(lambda request: httpx.Response(200, json={"answer": "x"}))
    assert smoke.ask(bad, "Q3", "fr", "x", True)[1] == ["réponse invalide"]
