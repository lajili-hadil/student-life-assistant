"""Tests de l'API (M5) avec les mocks : disponibilité, validation, erreurs, timeout."""

import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager

import pytest
from fastapi.testclient import TestClient

import src.api.main as api
from src.common.interfaces import MockGenerator, MockReranker, MockRetriever
from src.common.refusal import refusal_message
from src.pipeline import RAGPipeline

QUESTION = {"question": "Comment s'inscrire ?", "language": "fr"}


@pytest.fixture(autouse=True)
def mock_env(monkeypatch):
    monkeypatch.delenv("RETRIEVER", raising=False)
    monkeypatch.delenv("API_TIMEOUT_S", raising=False)
    monkeypatch.delenv("RERANKER", raising=False)
    monkeypatch.delenv("RERANK_THRESHOLD", raising=False)
    monkeypatch.setenv("GENERATOR", "fake")


@contextmanager
def started_client():
    with TestClient(api.app) as client:
        api.app.state.runtime.loading.result(timeout=10)
        yield client


def use_pipeline(monkeypatch, generator=None, reranker=None):
    pipeline = RAGPipeline(MockRetriever(), reranker or MockReranker(), generator or MockGenerator())
    monkeypatch.setattr(api, "build_pipeline", lambda: pipeline)


class SlowGenerator(MockGenerator):
    """Lent seulement après le préchauffage ; compte les appels simultanés."""

    def __init__(self, delay: float):
        self.delay, self.calls, self.active, self.max_active = delay, 0, 0, 0
        self.lock = threading.Lock()

    def generate(self, *args):
        with self.lock:
            self.calls += 1
            self.active += 1
            self.max_active = max(self.max_active, self.active)
        if self.calls > 1:
            time.sleep(self.delay)
        with self.lock:
            self.active -= 1
        return super().generate(*args)


def test_health_and_ready_during_and_after_loading(monkeypatch):
    release = threading.Event()
    build = api.build_pipeline

    def slow_build():
        release.wait(timeout=10)
        return build()

    monkeypatch.setattr(api, "build_pipeline", slow_build)
    with TestClient(api.app) as client:
        assert client.get("/health").status_code == 200
        assert client.get("/ready").status_code == 503
        assert client.post("/api/chat", json=QUESTION).status_code == 503
        release.set()
        api.app.state.runtime.loading.result(timeout=10)
        assert client.get("/ready").status_code == 200


def test_loading_failure_keeps_api_alive(monkeypatch):
    monkeypatch.setenv("GENERATOR", "inconnu")
    with started_client() as client:
        assert client.get("/health").status_code == 200
        assert client.get("/ready").status_code == 503
        assert client.post("/api/chat", json=QUESTION).status_code == 503


def test_chat_returns_markers_and_logs_stage_times(caplog):
    caplog.set_level(logging.INFO, logger="src")
    with started_client() as client:
        res = client.post("/api/chat", json=QUESTION)
    assert res.status_code == 200
    assert "[p1]" in res.json()["answer"] and res.json()["sources"]
    for stage in ("retrieve", "rerank", "generate"):
        assert f"stage={stage} duration_ms=" in caplog.text
    assert QUESTION["question"] not in caplog.text


@pytest.mark.parametrize("language", ["fr", "en", "ar"])
def test_chat_refusal(monkeypatch, language):
    use_pipeline(monkeypatch, reranker=MockReranker(threshold=2.0))
    with started_client() as client:
        body = client.post("/api/chat", json={**QUESTION, "language": language}).json()
    assert body["refused"] and body["answer"] == refusal_message(language)
    assert body["sources"] == []


@pytest.mark.parametrize("change", [
    {"question": ""},
    {"question": "   "},
    {"question": "a" * 1001},
    {"language": "de"},
    {"history": [{"role": "user", "content": "x"}] * 11},
    {"history": [{"role": "user", "content": "x" * 4001}]},
])
def test_chat_invalid_request(change):
    with started_client() as client:
        assert client.post("/api/chat", json={**QUESTION, **change}).status_code == 422


def test_chat_accepts_limits():
    body = {**QUESTION, "question": "a" * 1000,
            "history": [{"role": "user", "content": "x" * 4000}] * 10}
    with started_client() as client:
        assert client.post("/api/chat", json=body).status_code == 200


def test_chat_timeout(monkeypatch):
    monkeypatch.setenv("API_TIMEOUT_S", "0.05")
    use_pipeline(monkeypatch, generator=SlowGenerator(delay=0.5))
    with started_client() as client:
        assert client.post("/api/chat", json=QUESTION).status_code == 504


def test_chat_internal_error_hides_details(monkeypatch):
    class BrokenGenerator(MockGenerator):
        calls = 0

        def generate(self, *args):
            self.calls += 1
            if self.calls > 1:  # le préchauffage réussit
                raise RuntimeError("détail secret")
            return super().generate(*args)

    use_pipeline(monkeypatch, generator=BrokenGenerator())
    with started_client() as client:
        res = client.post("/api/chat", json=QUESTION)
    assert res.status_code == 500 and res.json() == {"detail": "erreur interne"}


def test_one_generation_at_a_time(monkeypatch):
    generator = SlowGenerator(delay=0.05)
    use_pipeline(monkeypatch, generator=generator)
    with started_client() as client, ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda _: client.post("/api/chat", json=QUESTION), range(4)))
    assert [r.status_code for r in results] == [200] * 4
    assert generator.max_active == 1
