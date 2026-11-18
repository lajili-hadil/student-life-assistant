"""Métriques de recherche et de refus (M4)."""

from __future__ import annotations


def recall_at_k(retrieved_ids: list[str], gold_ids: list[str], k: int) -> float:
    """Part des passages pertinents présents dans les k premiers résultats."""
    if not gold_ids:
        return 0.0
    top = set(retrieved_ids[:k])
    return sum(g in top for g in gold_ids) / len(gold_ids)


def mrr_at_k(retrieved_ids: list[str], gold_ids: list[str], k: int) -> float:
    """Inverse du rang du premier passage pertinent dans les k premiers résultats."""
    gold = set(gold_ids)
    for rank, cid in enumerate(retrieved_ids[:k], start=1):
        if cid in gold:
            return 1.0 / rank
    return 0.0


def refusal_scores(refused: list[bool], answerable: list[bool]) -> dict[str, float]:
    """Précision et rappel du refus : la classe positive est « question sans réponse »."""
    tp = sum(r and not a for r, a in zip(refused, answerable))
    fp = sum(r and a for r, a in zip(refused, answerable))
    fn = sum((not r) and (not a) for r, a in zip(refused, answerable))
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    return {"precision": precision, "recall": recall}
