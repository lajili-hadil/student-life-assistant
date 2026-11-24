"""Interfaces des étages du pipeline.

Chaque membre implémente son étage en respectant ces signatures.
Les classes Mock* permettent de travailler avant que les autres étages soient prêts.
"""

from __future__ import annotations

from typing import Protocol

from src.common.schemas import Answer, Chunk, Citation, Lang, Passage, Turn


class Retriever(Protocol):  # M1
    def retrieve(self, query: str, language: Lang, k: int = 20) -> list[Passage]: ...


class Reranker(Protocol):  # M2
    def rerank(self, query: str, passages: list[Passage], k: int = 5) -> list[Passage]: ...

    def should_refuse(self, passages: list[Passage]) -> bool: ...


class Generator(Protocol):  # M3
    def generate(
        self, query: str, language: Lang, passages: list[Passage], history: list[Turn]
    ) -> Answer: ...


# --- Mocks -----------------------------------------------------------------


class MockRetriever:
    def retrieve(self, query: str, language: Lang, k: int = 20) -> list[Passage]:
        chunk = Chunk(
            chunk_id="demo-1",
            doc_id="doc-demo",
            page=1,
            language="fr",
            text="L'inscription se fait en ligne avant le 15 septembre.",
        )
        return [Passage(chunk=chunk, score=0.9, stage="dense")]


class MockReranker:
    """Garde l'ordre de la recherche. Refuse si le meilleur score est sous `threshold`."""

    def __init__(self, threshold: float = 0.5):
        self.threshold = threshold

    def rerank(self, query: str, passages: list[Passage], k: int = 5) -> list[Passage]:
        return sorted(passages, key=lambda p: p.score, reverse=True)[:k]

    def should_refuse(self, passages: list[Passage]) -> bool:
        return not passages or passages[0].score < self.threshold


class MockGenerator:
    def generate(
        self, query: str, language: Lang, passages: list[Passage], history: list[Turn]
    ) -> Answer:
        sources = [
            Citation(doc_id=p.chunk.doc_id, title=p.chunk.title or p.chunk.context or p.chunk.doc_id,
                     page=p.chunk.page, source_url=p.chunk.source_url or "",
                     locator_kind=p.chunk.locator_kind, locator=p.chunk.locator)
            for p in passages
        ]
        return Answer(answer=f"[démo] {passages[0].chunk.text}", language=language,
                      sources=sources, confidence=passages[0].score)
