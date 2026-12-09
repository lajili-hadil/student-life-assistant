import pytest
from fastapi.testclient import TestClient

from src.api.main import app
from src.common.interfaces import MockGenerator, MockRetriever
from src.common.schemas import Passage
from src.evaluation.metrics import mrr_at_k, recall_at_k, refusal_scores
from src.pipeline import RAGPipeline, build_demo_pipeline


@pytest.fixture(autouse=True)
def mock_reranker_env(monkeypatch):
    """build_pipeline() en mode mock ne doit jamais charger le vrai cross-encoder."""
    monkeypatch.delenv("RERANKER", raising=False)
    monkeypatch.delenv("RERANK_THRESHOLD", raising=False)


class AlwaysRefuse:
    def rerank(self, query, passages, k=5):
        return passages

    def should_refuse(self, passages: list[Passage]) -> bool:
        return True


def test_demo_pipeline_returns_sources():
    answer = build_demo_pipeline().answer("Comment s'inscrire ?", "fr")
    assert not answer.refused
    assert answer.sources


def test_refusal_in_each_language():
    pipe = RAGPipeline(MockRetriever(), AlwaysRefuse(), MockGenerator())
    for lang in ("fr", "en", "ar"):
        answer = pipe.answer("question hors corpus", lang)
        assert answer.refused and answer.language == lang and not answer.sources


def test_chat_endpoint():
    with TestClient(app) as client:
        app.state.runtime.loading.result(timeout=10)
        res = client.post("/api/chat", json={"question": "Inscription ?", "language": "fr"})
    assert res.status_code == 200
    assert "sources" in res.json()


def test_metrics():
    assert recall_at_k(["a", "b", "c"], ["b", "z"], k=2) == 0.5
    assert mrr_at_k(["a", "b", "c"], ["c"], k=3) == 1 / 3
    scores = refusal_scores(refused=[True, True, False], answerable=[False, True, False])
    assert scores == {"precision": 0.5, "recall": 0.5}


def test_generator_from_env(monkeypatch):
    from src.generation.fake import FakeGenerator
    from src.pipeline import build_generator, build_pipeline

    monkeypatch.setenv("GENERATOR", "mock")
    assert isinstance(build_generator(), MockGenerator)
    monkeypatch.setenv("GENERATOR", "fake")
    assert isinstance(build_generator(), FakeGenerator)
    answer = build_pipeline().answer("Comment s'inscrire ?", "fr")
    assert answer.sources and "[p1]" in answer.answer


def test_mock_retriever_follows_rerank_threshold(monkeypatch):
    from src.pipeline import build_pipeline

    monkeypatch.setenv("RETRIEVER", "mock")
    monkeypatch.setenv("GENERATOR", "mock")
    monkeypatch.setenv("RERANK_THRESHOLD", "0.95")  # score du MockRetriever : 0,9
    for lang in ("fr", "en", "ar"):
        answer = build_pipeline().answer("Comment s'inscrire ?", lang)
        assert answer.refused and answer.language == lang and not answer.sources
    monkeypatch.delenv("RERANK_THRESHOLD")
    assert not build_pipeline().answer("Comment s'inscrire ?", "fr").refused


def test_unknown_generator(monkeypatch):
    from src.pipeline import build_generator

    monkeypatch.setenv("GENERATOR", "inconnu")
    with pytest.raises(RuntimeError):
        build_generator()
