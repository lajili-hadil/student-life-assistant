"""Reranking par cross-encoder (membre 2).

Le cross-encoder lit la question et le passage ensemble et produit un logit de
pertinence ; on le passe dans une sigmoïde pour obtenir un score dans [0, 1].
Ce score sert à la fois à réordonner les passages et à décider du refus.

torch et transformers ne sont importés qu'au premier appel du modèle : les tests
et la CI tournent sans eux (reranker factice, voir tests/test_reranking.py).
"""

from __future__ import annotations

import random
import time
from dataclasses import dataclass

import numpy as np

from src.common.schemas import Passage

SEED = 42


@dataclass(frozen=True)
class RerankerSpec:
    hf_id: str
    note: str = ""


RERANKER_CANDIDATES: dict[str, RerankerSpec] = {
    # Compagnon de bge-m3 (retriever du membre 1), ~568 M paramètres.
    "bge-v2-m3": RerankerSpec("BAAI/bge-reranker-v2-m3", "multilingue, base bge-m3"),
    # ~118 M paramètres, plus réaliste sur CPU. Entraîné sur mMARCO (traduction
    # automatique de MS MARCO) : couverture de l'arabe à vérifier, cf. docs/m2_reranking.md.
    "mmarco-minilm": RerankerSpec("cross-encoder/mmarco-mMiniLMv2-L12-H384-v1",
                                  "multilingue mMARCO, arabe non documenté"),
}


def set_seed(seed: int = SEED) -> None:
    random.seed(seed)
    np.random.seed(seed)
    try:
        import torch

        torch.manual_seed(seed)
    except ImportError:
        pass


class CrossEncoderReranker:
    """Implémente le Protocol `Reranker` de src/common/interfaces.py."""

    def __init__(self, model: str = "bge-v2-m3", threshold: float = 0.5, batch_size: int = 8,
                 max_length: int = 512, device: str = "cpu"):
        spec = RERANKER_CANDIDATES.get(model, RerankerSpec(model))
        self.name = spec.hf_id
        self.threshold = threshold
        self.batch_size = batch_size
        self.max_length = max_length
        self.device = device
        self._model = None
        self._tokenizer = None

    # --- modèle ---------------------------------------------------------------

    def _load(self) -> None:
        import torch
        from transformers import AutoModelForSequenceClassification, AutoTokenizer

        set_seed()
        self._tokenizer = AutoTokenizer.from_pretrained(self.name)
        self._model = AutoModelForSequenceClassification.from_pretrained(self.name)
        self._model.to(torch.device(self.device)).eval()

    def _score_pairs(self, query: str, texts: list[str]) -> list[float]:
        """Score sigmoïde de chaque couple (question, passage). Seul point qui touche au modèle."""
        import torch

        if self._model is None:
            self._load()
        scores: list[float] = []
        with torch.no_grad():
            for start in range(0, len(texts), self.batch_size):
                batch = texts[start:start + self.batch_size]
                enc = self._tokenizer([query] * len(batch), batch, padding=True, truncation=True,
                                      max_length=self.max_length, return_tensors="pt").to(self.device)
                logits = self._model(**enc).logits.view(-1).float()
                scores.extend(torch.sigmoid(logits).tolist())
        return scores

    # --- interface Reranker ---------------------------------------------------

    def rerank(self, query: str, passages: list[Passage], k: int = 5) -> list[Passage]:
        if not passages:
            return []
        scores = self._score_pairs(query, [p.chunk.text for p in passages])
        # Le score dense est perdu ici : Passage n'a qu'un champ score (cf. docs/m2_reranking.md).
        reranked = [Passage(chunk=p.chunk, score=float(s), stage="rerank")
                    for p, s in zip(passages, scores)]
        reranked.sort(key=lambda p: p.score, reverse=True)  # tri stable : ex aequo dans l'ordre dense
        return reranked[:k]

    def should_refuse(self, passages: list[Passage]) -> bool:
        return not passages or max(p.score for p in passages) < self.threshold

    def rerank_timed(self, query: str, passages: list[Passage], k: int = 5
                     ) -> tuple[list[Passage], float]:
        """Comme rerank(), et renvoie aussi la latence en millisecondes."""
        t0 = time.perf_counter()
        out = self.rerank(query, passages, k)
        return out, (time.perf_counter() - t0) * 1000


class LexicalTestReranker(CrossEncoderReranker):
    """Faux reranker déterministe (part des mots de la question présents dans le passage),
    pour tester le script sans téléchargement. Ne pas l'utiliser pour des résultats."""

    def __init__(self, threshold: float = 0.5, **_: object):
        super().__init__(model="lexical-test", threshold=threshold)

    def _score_pairs(self, query: str, texts: list[str]) -> list[float]:
        q = set(query.lower().split())
        return [len(q & set(t.lower().split())) / len(q) if q else 0.0 for t in texts]


def load_reranker(key: str, **kwargs: object) -> CrossEncoderReranker:
    if key == "lexical-test":
        return LexicalTestReranker(**kwargs)
    return CrossEncoderReranker(key, **kwargs)
