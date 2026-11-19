"""Tests des changements de contrat proposés pour le module de génération."""

from __future__ import annotations

from src.common.interfaces import MockGenerator, MockReranker, MockRetriever
from src.common.refusal import refusal_message
from src.common.schemas import GenerationExample, Turn
from src.pipeline import RAGPipeline


class RecordingRewriter:
    """Rewriter deterministe qui enregistre les appels du pipeline."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, str, list[Turn]]] = []

    def rewrite(self, query: str, language: str, history: list[Turn]) -> str:
        self.calls.append((query, language, history))
        return "question reformulee : " + query


class AlwaysRefuse:
    def rerank(self, query, passages, k=5):
        return passages

    def should_refuse(self, passages) -> bool:
        return True


def test_pipeline_uses_shared_refusal_message() -> None:
    pipeline = RAGPipeline(MockRetriever(), AlwaysRefuse(), MockGenerator())
    for language in ("fr", "en", "ar"):
        answer = pipeline.answer("hors corpus", language)
        assert answer.refused
        assert answer.answer == refusal_message(language)


def test_pipeline_without_rewriter_keeps_previous_behaviour() -> None:
    pipeline = RAGPipeline(MockRetriever(), MockReranker(), MockGenerator())
    assert pipeline.rewriter is None
    answer = pipeline.answer("Comment s'inscrire ?", "fr")
    assert not answer.refused
    assert answer.sources


def test_pipeline_calls_rewriter_before_retrieval() -> None:
    rewriter = RecordingRewriter()
    pipeline = RAGPipeline(
        MockRetriever(), MockReranker(), MockGenerator(), rewriter=rewriter
    )
    history = [Turn(role="user", content="Comment demander une bourse ?")]
    answer = pipeline.answer("Et pour les etrangers ?", "fr", history)

    assert len(rewriter.calls) == 1
    assert rewriter.calls[0][1] == "fr"
    assert rewriter.calls[0][2] == history
    assert answer.sources


def test_generation_example_schema() -> None:
    example = GenerationExample(
        example_id="G-001",
        question="Comment s'inscrire ?",
        language="fr",
        chunk_ids=["DOC002:p3:c01"],
        answer="L'inscription se fait en ligne [p1].",
        source_chunk_ids=["DOC002:p3:c01"],
    )
    assert example.synthetic is True
    assert example.refused is False

    refusal = GenerationExample(
        example_id="G-002",
        question="Question hors corpus",
        language="ar",
        chunk_ids=[],
        refused=True,
    )
    assert refusal.answer is None
    assert refusal.refused is True
