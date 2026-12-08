"""Assemblage du pipeline RAG : recherche → reranking → refus ou génération."""

from __future__ import annotations

import os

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


def build_pipeline() -> RAGPipeline:
    """Pipeline configuré par variables d'environnement (voir .env.example).

    RETRIEVER=mock (défaut) : tout simulé, aucun modèle à télécharger (CI, développement UI).
    RETRIEVER=dense : vraie recherche du membre 1 sur CORPUS_DIR (snapshot CORPUS_SNAPSHOT :
    review par défaut, choix de l'équipe ; core ; vide = sources index_default), avec EMBEDDING_MODEL
    (défaut bge-m3) ; index mis en cache dans INDEX_DIR. Reranker et générateur restent
    simulés tant que les membres 2 et 3 n'ont pas branché les leurs ; le refus du reranker
    simulé est désactivé (RERANK_THRESHOLD=0) car un seuil sur le score de recherche
    ne sépare pas les questions sans réponse.
    """
    if os.getenv("RETRIEVER", "mock") != "dense":
        return build_demo_pipeline()

    from src.retrieval.service import DEFAULT_SNAPSHOT, build_retriever

    corpus = os.getenv("CORPUS_DIR")
    if not corpus:
        raise RuntimeError("RETRIEVER=dense demande CORPUS_DIR (dossier du pack du membre 4)")
    retriever = build_retriever(
        corpus,
        model=os.getenv("EMBEDDING_MODEL") or "bge-m3",
        index_dir=os.getenv("INDEX_DIR") or None,
        model_path=os.getenv("EMBEDDING_MODEL_PATH") or None,
        snapshot=os.getenv("CORPUS_SNAPSHOT", DEFAULT_SNAPSHOT) or None,
    )
    threshold = float(os.getenv("RERANK_THRESHOLD", "0"))
    return RAGPipeline(retriever, MockReranker(threshold), MockGenerator())
