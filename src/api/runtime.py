"""Cycle de vie du pipeline dans l'API : chargement, préchauffage, exécution avec timeout.

Un seul thread exécute le chargement puis les questions, une à la fois : le LLM n'est pas
thread-safe.
"""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from functools import partial

from src.common.schemas import Answer, Lang, Turn
from src.pipeline import RAGPipeline

logger = logging.getLogger(__name__)

# Une question par langue : charge le traducteur (EN) et le LLM, et exerce le reranker dans chaque langue.
WARMUP_QUERIES: dict[Lang, str] = {
    "fr": "Comment s'inscrire ?",
    "en": "How do I register?",
    "ar": "كيف أسجل؟",
}


class NotReadyError(RuntimeError):
    """Le pipeline n'est pas (encore) chargé."""


def _timed_ms(durations: dict[str, float], stage: str, func, *args):
    start = time.perf_counter()
    try:
        return func(*args)
    finally:
        durations[stage] = (time.perf_counter() - start) * 1000


def warm_up(pipeline: RAGPipeline) -> None:
    """Une question par langue, sans le seuil de refus : le LLM (premier appel) et le traducteur
    du reranker sont chargés ici. Journalise la durée de chaque langue, par étage (sans la question)."""
    set_language = getattr(pipeline.reranker, "set_language", None)
    try:
        for language, query in WARMUP_QUERIES.items():
            if set_language is not None:
                set_language(language)
            ms: dict[str, float] = {}
            start = time.perf_counter()
            try:
                passages = _timed_ms(ms, "retrieve", pipeline.retriever.retrieve, query, language,
                                     pipeline.k_retrieve)
                passages = _timed_ms(ms, "rerank", pipeline.reranker.rerank, query, passages,
                                     pipeline.k_rerank)
                _timed_ms(ms, "generate", pipeline.generator.generate, query, language, passages, [])
            finally:
                logger.info("warmup lang=%s duration_ms=%.0f %s", language,
                            (time.perf_counter() - start) * 1000,
                            " ".join(f"{stage}_ms={value:.0f}" for stage, value in ms.items()))
    finally:
        if set_language is not None:
            set_language(None)  # chaque question de l'API fixe sa langue avant le reranking


class PipelineRuntime:
    def __init__(self, builder: Callable[[], RAGPipeline], timeout_s: float):
        self.timeout_s = timeout_s
        self.pipeline: RAGPipeline | None = None
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="pipeline")
        # Chargement en arrière-plan : /health répond pendant ce temps.
        self.loading = self._executor.submit(self._load, builder)

    def _load(self, builder: Callable[[], RAGPipeline]) -> None:
        start = time.perf_counter()
        try:
            pipeline = builder()
            logger.info("build duration_ms=%.0f", (time.perf_counter() - start) * 1000)
            warm_up(pipeline)
        except Exception:
            logger.exception("échec du chargement du pipeline")
            return
        self.pipeline = pipeline  # /ready passe à 200 seulement ici, après les trois préchauffages
        logger.info("pipeline prêt total_ms=%.0f", (time.perf_counter() - start) * 1000)

    @property
    def ready(self) -> bool:
        return self.pipeline is not None

    async def answer(self, query: str, language: Lang, history: list[Turn],
                     timings: dict[str, float] | None = None) -> Answer:
        """Lève NotReadyError, ou TimeoutError après `timeout_s` (attente comprise).

        À l'expiration, une question encore en file est annulée. Un calcul déjà commencé ne
        peut pas être interrompu : il se termine avant la question suivante.
        `timings`, optionnel, est rempli par le pipeline (durée en ms de chaque étage) ; il n'est
        complet qu'au retour sans erreur.
        """
        if self.pipeline is None:
            raise NotReadyError
        call = partial(self.pipeline.answer, query, language, history)
        if timings is not None:
            call = partial(call, timings=timings)
        future = asyncio.get_running_loop().run_in_executor(self._executor, call)
        return await asyncio.wait_for(future, self.timeout_s)

    def close(self) -> None:
        self._executor.shutdown(wait=False, cancel_futures=True)
