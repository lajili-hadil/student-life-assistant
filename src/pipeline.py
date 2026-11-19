"""Assemblage du pipeline RAG : recherche → reranking → refus ou génération."""

from __future__ import annotations

from src.common.interfaces import (
    Generator,
    MockGenerator,
    MockReranker,
    MockRetriever,
    QueryRewriter,
    Reranker,
    Retriever,
)
from src.common.refusal import refusal_message
from src.common.schemas import Answer, Lang, Turn


class RAGPipeline:
    def __init__(self, retriever: Retriever, reranker: Reranker, generator: Generator,
                 k_retrieve: int = 20, k_rerank: int = 5,
                 rewriter: QueryRewriter | None = None):
        self.retriever = retriever
        self.reranker = reranker
        self.generator = generator
        self.k_retrieve = k_retrieve
        self.k_rerank = k_rerank
        self.rewriter = rewriter

    def answer(self, query: str, language: Lang, history: list[Turn] | None = None) -> Answer:
        effective_query = query
        if self.rewriter is not None:
            effective_query = self.rewriter.rewrite(query, language, history or [])
        passages = self.retriever.retrieve(effective_query, language, self.k_retrieve)
        passages = self.reranker.rerank(effective_query, passages, self.k_rerank)
        if self.reranker.should_refuse(passages):
            return Answer(answer=refusal_message(language), language=language, refused=True)
        return self.generator.generate(effective_query, language, passages, history or [])


def build_demo_pipeline() -> RAGPipeline:
    """Pipeline entièrement simulé, pour développer l'API et l'interface dès la semaine 1."""
    return RAGPipeline(MockRetriever(), MockReranker(), MockGenerator())
