"""Assemblage du pipeline RAG : recherche → reranking → refus ou génération."""

from __future__ import annotations

import logging
import os
import time

from src.common.clarification import (
    clarification_answer,
    is_vague,
    short_refusal_message,
)
from src.common.interfaces import (
    Generator,
    MockGenerator,
    MockReranker,
    MockRetriever,
    Reranker,
    Retriever,
)
from src.common.refusal import refusal_message
from src.common.schemas import Answer, Lang, Turn

logger = logging.getLogger(__name__)
# CLARIFY_SHORT_QUESTIONS=0 désactive la demande de clarification (refus habituel pour toutes les questions)
CLARIFY = os.getenv("CLARIFY_SHORT_QUESTIONS", "1").strip().lower() not in ("0", "false", "no", "off")


def _timed(stage: str, func, *args, timings: dict[str, float] | None = None):
    """Exécute un étage et journalise sa durée (sans le texte de la question).

    `timings`, s'il est fourni, reçoit aussi la durée en ms sous le nom de l'étage."""
    start = time.perf_counter()
    try:
        return func(*args)
    finally:
        duration_ms = (time.perf_counter() - start) * 1000
        logger.info("stage=%s duration_ms=%.1f", stage, duration_ms)
        if timings is not None:
            timings[stage] = duration_ms


class RAGPipeline:
    def __init__(self, retriever: Retriever, reranker: Reranker, generator: Generator,
                 k_retrieve: int = 20, k_rerank: int = 5):
        self.retriever = retriever
        self.reranker = reranker
        self.generator = generator
        self.k_retrieve = k_retrieve
        self.k_rerank = k_rerank

    def answer(self, query: str, language: Lang, history: list[Turn] | None = None,
               timings: dict[str, float] | None = None) -> Answer:
        """`timings`, optionnel, reçoit la durée en ms de chaque étage exécuté (pas de generate si refus)."""
        passages = _timed("retrieve", self.retriever.retrieve, query, language, self.k_retrieve,
                          timings=timings)
        set_language = getattr(self.reranker, "set_language", None)
        if set_language is not None:  # reranker qui traduit et choisit son seuil selon la langue
            set_language(language)
        passages = _timed("rerank", self.reranker.rerank, query, passages, self.k_rerank,
                          timings=timings)
        if self.reranker.should_refuse(passages):
            # question très courte (« plan d'étude ») : documents retrouvés + demande de précision (F03)
            if CLARIFY and is_vague(query):
                clarification = clarification_answer(language, passages)
                if clarification is not None:
                    logger.info("clarification documents=%d", len(clarification.sources))
                    return clarification
                # aucun document assez proche (« paiement ») : refus + invitation à reformuler
                return Answer(answer=short_refusal_message(language), language=language, refused=True)
            return Answer(answer=refusal_message(language), language=language, refused=True)
        return _timed("generate", self.generator.generate, query, language, passages,
                      history or [], timings=timings)


def build_demo_pipeline() -> RAGPipeline:
    """Pipeline entièrement simulé, pour développer l'API et l'interface dès la semaine 1."""
    return RAGPipeline(MockRetriever(), MockReranker(), MockGenerator())


def build_pipeline() -> RAGPipeline:
    """Pipeline configuré par variables d'environnement (voir .env.example).

    RETRIEVER=mock (défaut) : recherche simulée, aucun modèle à télécharger (CI, développement UI) ;
    RERANKER et RERANK_THRESHOLD s'appliquent comme en mode dense (voir build_reranker).
    RETRIEVER=dense : vraie recherche du membre 1 sur CORPUS_DIR (snapshot CORPUS_SNAPSHOT :
    review par défaut, choix de l'équipe ; core ; vide = sources index_default), avec EMBEDDING_MODEL
    (défaut bge-m3) ; index mis en cache dans INDEX_DIR. Le reranker reste
    simulé tant que le membre 2 n'a pas branché le sien ; le générateur est choisi par
    GENERATOR (voir build_generator) ; le refus du reranker
    simulé est désactivé (RERANK_THRESHOLD=0) car un seuil sur le score de recherche
    ne sépare pas les questions sans réponse.
    """
    if os.getenv("RETRIEVER") == "pgvector":  # index importé dans PostgreSQL (README), mêmes réglages que dense
        from src.retrieval.pg_retriever import build_pgvector_retriever

        default_k = "6" if os.getenv("RERANKER", "mock") == "cross" else "20"
        generator = build_generator()
        return RAGPipeline(build_pgvector_retriever(), build_reranker(generator), generator,
                           k_retrieve=int(os.getenv("K_RETRIEVE") or default_k))
    if os.getenv("RETRIEVER", "mock") != "dense":
        generator = build_generator()
        return RAGPipeline(MockRetriever(), build_reranker(generator), generator)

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
    # 20 passages au cross-encoder = p95 ~17 s sur CPU ; 6 recommandé (rapport M2, p95 ~3,6 s)
    default_k = "6" if os.getenv("RERANKER", "mock") == "cross" else "20"
    k_retrieve = int(os.getenv("K_RETRIEVE") or default_k)
    generator = build_generator()
    return RAGPipeline(retriever, build_reranker(generator), generator, k_retrieve=k_retrieve)


def build_reranker(generator: Generator | None = None) -> Reranker:
    """Reranker choisi par RERANKER (voir .env.example).

    mock (défaut) : MockReranker, aucun modèle (CI) ; seuil RERANK_THRESHOLD (défaut 0).
    cross : cross-encoder du membre 2 (RERANKER_MODEL, défaut bge-reranker-v2-m3, max_length 256),
    refus si le meilleur score est sous RERANK_THRESHOLD (défaut 0.062, calibré sur v1_r2).
    RERANK_LLM_TRANSLATE_LANGS (ex. "ar") : ces langues sont traduites en français par le LLM du générateur
    (GENERATOR=hf) avant le reranker, avec leur seuil mesuré (LLM_LANG_THRESHOLDS, sauf RERANK_THRESHOLD_xx) ;
    sans générateur capable de traduire, opus-mt et les seuils habituels restent utilisés.
    """
    kind = os.getenv("RERANKER", "mock")
    if kind == "mock":
        return MockReranker(float(os.getenv("RERANK_THRESHOLD") or "0"))
    if kind == "cross":
        from src.reranking.adapter import (
            DEFAULT_THRESHOLD,
            LANG_THRESHOLDS,
            LLM_LANG_THRESHOLDS,
            LLM_TRANSLATE_LANGS,
            TRANSLATE_LANGS,
            CrossEncoderReranker,
        )

        llm_translator = getattr(generator, "translate_to_french", None) if LLM_TRANSLATE_LANGS else None
        thresholds = dict(LANG_THRESHOLDS)
        if llm_translator is not None:
            for lang in LLM_TRANSLATE_LANGS:
                if lang in LLM_LANG_THRESHOLDS and not os.getenv(f"RERANK_THRESHOLD_{lang.upper()}"):
                    thresholds[lang] = LLM_LANG_THRESHOLDS[lang]
        # RERANK_THRESHOLD renseigné = seuil unique ; vide = seuils par langue (FR/EN/AR)
        unique = os.getenv("RERANK_THRESHOLD")
        return CrossEncoderReranker(
            model_name=os.getenv("RERANKER_MODEL") or "BAAI/bge-reranker-v2-m3",
            threshold=float(unique or DEFAULT_THRESHOLD),
            thresholds=None if unique else thresholds,
            translate=True,
            translate_langs=TRANSLATE_LANGS,
            llm_translator=llm_translator,
            llm_langs=LLM_TRANSLATE_LANGS,
        )
    raise RuntimeError(f"RERANKER inconnu : {kind} (mock ou cross)")


def build_generator() -> Generator:
    """Générateur choisi par GENERATOR (voir .env.example).

    mock (défaut) : MockGenerator ; fake : générateur déterministe du membre 3,
    sans modèle ; hf : LLM local quantifié (LLM_MODEL, LLM_QUANT = 4bit, 8bit ou fp16).
    Les dépendances lourdes ne sont importées qu'en mode hf.
    """
    kind = os.getenv("GENERATOR", "mock")
    if kind == "mock":
        return MockGenerator()
    if kind == "fake":
        from src.generation.fake import FakeGenerator

        return FakeGenerator()
    if kind == "hf":
        from src.generation.generator import HFGenerator

        return HFGenerator(model_id=os.getenv("LLM_MODEL") or None,
                           quant=os.getenv("LLM_QUANT") or "4bit")
    raise RuntimeError(f"GENERATOR inconnu : {kind} (mock, fake ou hf)")
