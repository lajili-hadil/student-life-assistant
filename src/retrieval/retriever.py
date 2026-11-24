"""Retrievers du membre 1 : dense (embeddings) et BM25.

Index en mémoire (numpy) : suffisant pour la baseline et le corpus actuel.
Le passage à pgvector se fera avec le membre 5 quand le corpus grandira.

Pas de filtre sur la langue de la question : une question AR/EN doit retrouver
des pages FR. Le paramètre `language` est conservé pour respecter l'interface.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from src.common.schemas import Chunk, Lang, Passage
from src.retrieval.bm25 import BM25
from src.retrieval.embedders import Embedder


def index_text(chunk: Chunk, use_context: bool) -> str:
    """Texte indexé : titre de contexte + passage. Le passage seul reste affiché et cité."""
    if use_context and chunk.context:
        return f"{chunk.context}\n{chunk.text}"
    return chunk.text


class DenseRetriever:
    def __init__(self, embedder: Embedder, chunks: list[Chunk], use_context: bool = True):
        self.embedder = embedder
        self.chunks = chunks
        texts = [index_text(c, use_context) for c in chunks]
        self.matrix = embedder.encode_passages(texts).astype(np.float32)

    def retrieve(self, query: str, language: Lang | None = None, k: int = 5) -> list[Passage]:
        q = self.embedder.encode_queries([query])[0]
        scores = self.matrix @ q
        top = np.argsort(-scores)[:k]
        return [Passage(chunk=self.chunks[i], score=float(scores[i]), stage="dense") for i in top]

    def save(self, out_dir: str | Path) -> None:
        """Sauvegarde l'index (vecteurs + chunks) pour éviter de réencoder."""
        out = Path(out_dir)
        out.mkdir(parents=True, exist_ok=True)
        np.save(out / "embeddings.npy", self.matrix)
        with open(out / "chunks.jsonl", "w", encoding="utf-8") as f:
            f.writelines(c.model_dump_json() + "\n" for c in self.chunks)
        (out / "model.json").write_text(json.dumps({"model": self.embedder.name}), encoding="utf-8")


class BM25Retriever:
    def __init__(self, chunks: list[Chunk], use_context: bool = True):
        self.chunks = chunks
        self.bm25 = BM25([index_text(c, use_context) for c in chunks])

    def retrieve(self, query: str, language: Lang | None = None, k: int = 5) -> list[Passage]:
        scores = self.bm25.scores(query)
        top = sorted(range(len(scores)), key=lambda i: -scores[i])[:k]
        return [Passage(chunk=self.chunks[i], score=float(scores[i]), stage="bm25") for i in top]


def to_contract(question_id: str, passages: list[Passage], latency_ms: float | None = None) -> dict:
    """Format de sortie convenu avec le membre 4 (README du pack)."""
    out = {
        "question_id": question_id,
        "results": [
            {
                "chunk_id": p.chunk.chunk_id,
                "source_id": p.chunk.doc_id,
                "page": p.chunk.page,
                "language": p.chunk.language,
                "file": p.chunk.file,
                "source_url": p.chunk.source_url,
                "title": p.chunk.title,
                "locator_kind": p.chunk.locator_kind,
                "locator": p.chunk.locator,
                "warning": p.chunk.warning,
                "text": p.chunk.text,
                "score": round(p.score, 4),
            }
            for p in passages
        ],
    }
    if latency_ms is not None:
        out["latency_ms"] = round(latency_ms, 1)
    return out


def to_m4_prediction(qid: str, corpus_id: str | None, passages: list[Passage],
                     latency_ms: float | None = None) -> dict:
    """Format de l'évaluateur du membre 4 : {qid, corpus_id, results: [{doc_id, page, score}]}.

    Pas de champ `refused` : la recherche seule ne refuse pas (c'est le rôle du reranker).
    La latence est celle de la recherche seule, pas du chatbot complet.
    """
    out = {
        "qid": qid,
        "corpus_id": corpus_id,
        "results": [{"doc_id": p.chunk.doc_id, "page": p.chunk.page, "chunk_id": p.chunk.chunk_id,
                     "score": round(p.score, 4)} for p in passages],
    }
    if latency_ms is not None:
        out["latency_ms"] = round(latency_ms, 1)
    return out
