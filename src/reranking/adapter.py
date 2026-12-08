"""Adaptateur : reranker cross-encoder (Membre 2) vers le contrat Reranker de src/common/interfaces.py."""

from __future__ import annotations

from src.common.schemas import Passage

# Seuil global calibré sur le lot v1_r2 (sans traduction), voir docs/rapport_membre2.md
DEFAULT_THRESHOLD = 0.062


class CrossEncoderReranker:
    def __init__(self, model_name: str = "BAAI/bge-reranker-v2-m3",
                 threshold: float = DEFAULT_THRESHOLD, max_length: int = 256, model=None):
        if model is None:
            from sentence_transformers import CrossEncoder

            model = CrossEncoder(model_name, max_length=max_length)
        self.model = model
        self.threshold = threshold

    def rerank(self, query: str, passages: list[Passage], k: int = 5) -> list[Passage]:
        if not passages:
            return []
        pairs = [(query, f"{p.chunk.title or ''}\n{p.chunk.text}".strip()) for p in passages]
        scores = self.model.predict(pairs)
        out = [
            p.model_copy(update={
                "score": float(s),
                "stage": "rerank",
                "dense_score": p.dense_score if p.dense_score is not None else p.score,
            })
            for p, s in zip(passages, scores)
        ]
        out.sort(key=lambda p: p.score, reverse=True)
        return out[:k]

    def should_refuse(self, passages: list[Passage]) -> bool:
        return not passages or passages[0].score < self.threshold
