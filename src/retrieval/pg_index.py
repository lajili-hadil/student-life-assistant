"""Index pgvector (membre 5) : schéma PostgreSQL et import de l'index du retriever dense.

Source : INDEX_DIR (embeddings.npy, chunks.jsonl, index.json) ; le statut structuré des sources vient de
CORPUS_DIR/corpus/manifest.json (colonne source_status). verification_status reste le texte libre du chunk.

Pas d'index HNSW ni IVFFlat : avec ~115 passages (quelques milliers au plus), le balayage séquentiel est
exact et prend moins d'une milliseconde. Un index approximatif ne garantirait pas le top-k de numpy et,
avec un filtre, peut renvoyer moins de k résultats. À réévaluer au-delà de ~50 000 passages.

    python -m src.retrieval.pg_index [--force]
    variables : DATABASE_URL, INDEX_DIR, CORPUS_DIR, EMBEDDING_MODEL, EMBEDDING_MODEL_PATH (comme pour l'index)
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import os
from pathlib import Path

import numpy as np
import psycopg
from pgvector.psycopg import register_vector
from psycopg import sql
from psycopg.types.json import Jsonb

from src.common.schemas import Chunk
from src.ingestion.loader import load_manifest
from src.retrieval.embedders import CANDIDATES, ModelSpec

logger = logging.getLogger(__name__)

TABLE = "chunks"  # la table des métadonnées s'appelle chunks_meta
# Champs de Chunk (même ordre que la table) ; source_status (manifest) et embedding s'y ajoutent.
CHUNK_COLUMNS = ("chunk_id", "doc_id", "page", "language", "text", "title", "source_url", "file", "family",
                 "version", "verification_status", "warning", "context", "locator_kind", "locator")
COLUMNS = (*CHUNK_COLUMNS, "source_status", "embedding")

CREATE_META = sql.SQL("""CREATE TABLE {meta} (
    id boolean PRIMARY KEY DEFAULT true CHECK (id), model text NOT NULL, model_path text,
    dim integer NOT NULL, fingerprint text NOT NULL, corpus_id text, snapshot text,
    n_chunks integer NOT NULL, imported_at timestamptz NOT NULL DEFAULT now())""")
CREATE_CHUNKS = sql.SQL("""CREATE TABLE {chunks} (
    chunk_id text PRIMARY KEY, doc_id text NOT NULL, page integer NOT NULL, language text NOT NULL,
    text text NOT NULL, title text, source_url text, file text, family text, version text,
    verification_status text, warning text, context text, locator_kind text, locator jsonb,
    source_status text, embedding vector({dim}) NOT NULL)""")


class PgIndexError(RuntimeError):
    """Index pgvector absent, injoignable ou incompatible avec le modèle d'embeddings configuré."""


def tables(table: str) -> dict[str, sql.Identifier]:
    return {"chunks": sql.Identifier(table), "meta": sql.Identifier(f"{table}_meta")}


def read_index(index_dir: Path) -> tuple[dict, np.ndarray, list[Chunk]]:
    if not (index_dir / "index.json").exists():
        raise PgIndexError(f"index introuvable dans {index_dir} : le construire d'abord (RETRIEVER=dense)")
    meta = json.loads((index_dir / "index.json").read_text(encoding="utf-8"))
    matrix = np.load(index_dir / "embeddings.npy").astype(np.float32)
    with open(index_dir / "chunks.jsonl", encoding="utf-8") as f:
        chunks = [Chunk.model_validate_json(line) for line in f if line.strip()]
    if len(chunks) != len(matrix):
        raise PgIndexError(f"index incohérent : {len(chunks)} chunks pour {len(matrix)} vecteurs")
    return meta, matrix, chunks


def import_index(index_dir: str | Path, url: str, corpus_dir: str | Path, model: str,
                 model_path: str | None = None, table: str = TABLE, force: bool = False) -> str:
    """Importe l'index dans PostgreSQL en une transaction. Renvoie « imported » ou « unchanged »."""
    meta, matrix, chunks = read_index(Path(index_dir))
    built_with = meta.get("model")
    expected = model_path or CANDIDATES.get(model, ModelSpec(model)).hf_id
    if built_with != expected:
        if not model_path:
            raise PgIndexError(f"l'index a été construit avec {built_with!r}, pas avec "
                               f"EMBEDDING_MODEL={model!r} ({expected!r})")
        logger.warning("chemin du modèle différent de celui de la construction de l'index (%s)", built_with)
    status = {sid: entry.get("status") for sid, entry in load_manifest(corpus_dir).items()}
    unknown = sorted({c.doc_id for c in chunks} - status.keys())
    if unknown:
        logger.warning("sources absentes du manifest (source_status vide) : %s", ", ".join(unknown))
    dim = int(matrix.shape[1])
    used = {c.doc_id: status.get(c.doc_id) for c in chunks}
    fingerprint = hashlib.sha256(json.dumps([meta.get("fingerprint"), model, model_path, used],
                                            sort_keys=True).encode()).hexdigest()[:16]
    t = tables(table)
    with psycopg.connect(url, connect_timeout=3) as conn:  # commit à la sortie, annulation si erreur
        conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
        register_vector(conn)
        if not force and conn.execute("SELECT to_regclass(%s)", [f"{table}_meta"]).fetchone()[0]:
            current = conn.execute(sql.SQL("SELECT fingerprint, dim, n_chunks FROM {meta}").format(**t)).fetchone()
            if current == (fingerprint, dim, len(chunks)):
                return "unchanged"
        for name in ("chunks", "meta"):
            conn.execute(sql.SQL("DROP TABLE IF EXISTS {t}").format(t=t[name]))
        conn.execute(CREATE_META.format(**t))
        conn.execute(CREATE_CHUNKS.format(**t, dim=sql.Literal(dim)))
        conn.execute(sql.SQL("INSERT INTO {meta} (model, model_path, dim, fingerprint, corpus_id, snapshot, n_chunks)"
                             " VALUES (%s, %s, %s, %s, %s, %s, %s)").format(**t),
                     [model, model_path, dim, fingerprint, meta.get("corpus_id"), meta.get("snapshot"), len(chunks)])
        insert = sql.SQL("INSERT INTO {chunks} ({cols}) VALUES ({marks})").format(
            **t, cols=sql.SQL(", ").join(map(sql.Identifier, COLUMNS)), marks=sql.SQL(", ").join([sql.Placeholder()] * len(COLUMNS)))
        with conn.cursor() as cur:
            cur.executemany(insert, [_row(c, vector, used[c.doc_id]) for c, vector in zip(chunks, matrix)])
    return "imported"


def _row(chunk: Chunk, vector: np.ndarray, source_status: str | None) -> list:
    fields = chunk.model_dump()
    values = [Jsonb(fields[c]) if c == "locator" and fields[c] is not None else fields[c] for c in CHUNK_COLUMNS]
    return [*values, source_status, vector]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Importe l'index du retriever dense dans PostgreSQL (pgvector).")
    parser.add_argument("--force", action="store_true", help="réimporter même si l'index est déjà à jour")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    env = {name: os.getenv(name) for name in ("DATABASE_URL", "INDEX_DIR", "CORPUS_DIR")}
    missing = [name for name, value in env.items() if not value]
    if missing:
        parser.error(f"variables manquantes : {', '.join(missing)} (hors Docker, ce script ne lit pas .env)")
    try:
        outcome = import_index(env["INDEX_DIR"], env["DATABASE_URL"], env["CORPUS_DIR"],
                               os.getenv("EMBEDDING_MODEL") or "bge-m3",
                               os.getenv("EMBEDDING_MODEL_PATH") or None, force=args.force)
    except (PgIndexError, psycopg.Error, OSError, ValueError) as exc:
        logger.error("import impossible : %s: %s", type(exc).__name__, str(exc).splitlines()[0] if str(exc) else "")
        return 1
    logger.info("index pgvector : %s", "déjà à jour" if outcome == "unchanged" else "importé")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
