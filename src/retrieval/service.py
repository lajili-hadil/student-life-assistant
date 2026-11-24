"""Construction du retriever de production (membre 1), avec index mis en cache sur disque.

L'encodage des passages par bge-m3 prend du temps : l'index (vecteurs + chunks) est
sauvegardé, puis rechargé au démarrage de l'API tant que le corpus, le modèle et les
paramètres de découpage n'ont pas changé (empreinte `fingerprint`).
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np

from src.common.schemas import Chunk
from src.ingestion.chunking import build_chunks
from src.ingestion.loader import load_pages
from src.retrieval.embedders import Embedder, load_embedder
from src.retrieval.retriever import DenseRetriever

DEFAULT_MODEL = "bge-m3"
DEFAULT_CHUNK_SIZE = 120
DEFAULT_OVERLAP = 30


def fingerprint(corpus_dir: Path, model: str, chunk_size: int, overlap: int, use_context: bool) -> str:
    h = hashlib.sha256()
    for name in ("corpus/manifest.json", "corpus/pages.jsonl"):
        h.update((corpus_dir / name).read_bytes())
    h.update(json.dumps([model, chunk_size, overlap, use_context]).encode())
    return h.hexdigest()[:16]


def load_index(index_dir: Path, embedder: Embedder, expected: str) -> DenseRetriever | None:
    meta_path = index_dir / "index.json"
    if not meta_path.exists():
        return None
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    if meta.get("fingerprint") != expected:
        return None
    with open(index_dir / "chunks.jsonl", encoding="utf-8") as f:
        chunks = [Chunk.model_validate_json(line) for line in f if line.strip()]
    retriever = DenseRetriever.__new__(DenseRetriever)
    retriever.embedder = embedder
    retriever.chunks = chunks
    retriever.matrix = np.load(index_dir / "embeddings.npy")
    return retriever


def build_retriever(corpus_dir: str | Path, model: str = DEFAULT_MODEL,
                    chunk_size: int = DEFAULT_CHUNK_SIZE, overlap: int = DEFAULT_OVERLAP,
                    use_context: bool = True, index_dir: str | Path | None = None,
                    device: str | None = None, model_path: str | None = None) -> DenseRetriever:
    """Retriever dense prêt à l'emploi. Réutilise l'index sur disque s'il est à jour."""
    corpus_dir = Path(corpus_dir)
    embedder = load_embedder(model, device=device, model_path=model_path)
    fp = fingerprint(corpus_dir, model_path or model, chunk_size, overlap, use_context)
    if index_dir is not None:
        cached = load_index(Path(index_dir), embedder, fp)
        if cached is not None:
            return cached
    chunks = build_chunks(load_pages(corpus_dir), chunk_size, overlap)
    retriever = DenseRetriever(embedder, chunks, use_context)
    if index_dir is not None:
        index_dir = Path(index_dir)
        retriever.save(index_dir)
        meta = {"fingerprint": fp, "model": getattr(embedder, "name", model),
                "chunk_size": chunk_size, "overlap": overlap, "use_context": use_context,
                "n_chunks": len(chunks)}
        (index_dir / "index.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return retriever
