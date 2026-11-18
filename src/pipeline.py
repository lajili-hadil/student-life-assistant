"""Assemblage du pipeline RAG : recherche → reranking → refus ou génération."""

from __future__ import annotations

from src.common.interfaces import (
    Generator,
    MockGenerator,
    MockReranker,
    MockRetriever,
    Reranker,
    Retriever,
)
from src.common.schemas import Answer, Lang, Turn

REFUSAL = {
    "fr": "Je n'ai pas trouvé cette information dans les documents officiels. "
          "Contactez le service de scolarité.",
    "en": "I could not find this information in the official documents. "
          "Please contact the registrar's office.",
    "ar": "لم أجد هذه المعلومة في الوثائق الرسمية. يرجى الاتصال بمصلحة الشؤون الطلابية.",
}


class RAGPipeline:
    def __init__(self, retriever: Retriever, reranker: Reranker, generator: Generator,
                 k_retrieve: int = 20, k_rerank: int = 5):
        self.retriever = retriever
        self.reranker = reranker
        self.generator = generator
        self.k_retrieve = k_retrieve
        self.k_rerank = k_rerank

    def answer(self, query: str, language: Lang, history: list[Turn] | None = None) -> Answer:
        passages = self.retriever.retrieve(query, language, self.k_retrieve)
        passages = self.reranker.rerank(query, passages, self.k_rerank)
        if self.reranker.should_refuse(passages):
            return Answer(answer=REFUSAL[language], language=language, refused=True)
        return self.generator.generate(query, language, passages, history or [])


def build_demo_pipeline() -> RAGPipeline:
    """Pipeline entièrement simulé, pour développer l'API et l'interface dès la semaine 1."""
    return RAGPipeline(MockRetriever(), MockReranker(), MockGenerator())
