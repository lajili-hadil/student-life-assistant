"""Recherche hybride : dense (bge-m3) + lexicale (BM25), fusion par Reciprocal Rank Fusion.

RRF : score(chunk) = Σ_listes 1 / (k_rrf + rang). Il combine des rangs, pas des scores,
ce qui évite de normaliser deux échelles différentes (cosinus vs BM25).

Un passage que BM25 n'a pas du tout trouvé (score 0, aucun mot en commun) n'entre pas
dans la liste BM25. C'est le cas typique d'une question en arabe sur un document en
français : la fusion retombe alors sur le classement dense au lieu d'être brouillée par
un classement BM25 arbitraire.

Le score renvoyé est le score RRF : il sert à classer, il ne se compare pas aux scores
cosinus et n'est pas une probabilité.
"""

from __future__ import annotations

from src.common.schemas import Lang, Passage
from src.retrieval.retriever import BM25Retriever, DenseRetriever


class HybridRetriever:
    def __init__(self, dense: DenseRetriever, bm25: BM25Retriever, k_rrf: int = 60,
                 candidates: int = 20, bm25_weight: float = 1.0):
        self.dense = dense
        self.bm25 = bm25
        self.chunks = dense.chunks
        self.k_rrf = k_rrf
        self.candidates = candidates
        self.bm25_weight = bm25_weight

    def retrieve(self, query: str, language: Lang | None = None, k: int = 5) -> list[Passage]:
        dense = self.dense.retrieve(query, language, self.candidates)
        lexical = [p for p in self.bm25.retrieve(query, language, self.candidates) if p.score > 0]
        fused: dict[str, float] = {}
        by_id = {}
        for weight, ranking in ((1.0, dense), (self.bm25_weight, lexical)):
            for rank, p in enumerate(ranking, start=1):
                cid = p.chunk.chunk_id
                fused[cid] = fused.get(cid, 0.0) + weight / (self.k_rrf + rank)
                by_id[cid] = p.chunk
        top = sorted(fused, key=lambda cid: -fused[cid])[:k]
        return [Passage(chunk=by_id[cid], score=fused[cid], stage="hybrid") for cid in top]
