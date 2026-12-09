"""Cycle de vie du pipeline dans l'API : chargement, préchauffage, exécution avec timeout.

Un seul thread exécute le chargement puis les questions, une à la fois : le LLM n'est pas
thread-safe.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from functools import partial

from src.common.schemas import Answer, Lang, Turn
from src.pipeline import RAGPipeline

logger = logging.getLogger(__name__)

WARMUP_QUERY = "Comment s'inscrire ?"


class NotReadyError(RuntimeError):
    """Le pipeline n'est pas (encore) chargé."""


def warm_up(pipeline: RAGPipeline) -> None:
    """Appelle les trois étages, sans le seuil de refus, pour que le LLM soit bien chargé."""
    passages = pipeline.retriever.retrieve(WARMUP_QUERY, "fr", pipeline.k_retrieve)
    passages = pipeline.reranker.rerank(WARMUP_QUERY, passages, pipeline.k_rerank)
    pipeline.generator.generate(WARMUP_QUERY, "fr", passages, [])


class PipelineRuntime:
    def __init__(self, builder: Callable[[], RAGPipeline], timeout_s: float):
        self.timeout_s = timeout_s
        self.pipeline: RAGPipeline | None = None
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="pipeline")
        # Chargement en arrière-plan : /health répond pendant ce temps.
        self.loading = self._executor.submit(self._load, builder)

    def _load(self, builder: Callable[[], RAGPipeline]) -> None:
        try:
            pipeline = builder()
            warm_up(pipeline)
        except Exception:
            logger.exception("échec du chargement du pipeline")
            return
        self.pipeline = pipeline
        logger.info("pipeline prêt")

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
