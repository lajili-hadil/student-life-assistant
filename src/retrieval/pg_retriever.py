"""Retriever pgvector (membre 5) : même interface que DenseRetriever, vecteurs dans PostgreSQL.

Recherche exacte (voir pg_index) : ORDER BY embedding <#> q (produit scalaire négatif) donne le même
classement que `matrix @ q` de numpy. La question est encodée par le même modèle que l'index importé ;
au démarrage, un nom de modèle ou une dimension différents de ceux de l'import font échouer le chargement.
Comme pour DenseRetriever, pas de filtre sur la langue par défaut : une question AR/EN doit retrouver
des pages FR.
"""

from __future__ import annotations

import logging
import os

import numpy as np
import psycopg
from pgvector.psycopg import register_vector
from psycopg import sql

from src.common.schemas import Chunk, Lang, Passage
from src.retrieval.embedders import Embedder, load_embedder
from src.retrieval.pg_index import CHUNK_COLUMNS, TABLE, PgIndexError, tables

logger = logging.getLogger(__name__)
ABSENT = "index pgvector absent : l'importer d'abord (python -m src.retrieval.pg_index)"
META_COLUMNS = ("model", "model_path", "dim", "snapshot", "corpus_id", "n_chunks")


def parse_statuses(raw: str | None) -> list[str] | None:
    """PGVECTOR_ACCEPTED_STATUSES : valeurs de source_status séparées par « | ». Vide : pas de filtre."""
    values = [value.strip().lower() for value in (raw or "").split("|")]
    return [value for value in values if value] or None


def build_where(statuses: list[str] | None, versions: list[str] | None,
                language: str | None) -> tuple[str, dict]:
    """Clause WHERE des filtres actifs (égalité exacte, statut sans casse ni espaces de bord)."""
    clauses, params = [], {}
    if statuses:
        clauses.append("lower(btrim(source_status)) = ANY(%(statuses)s)")
        params["statuses"] = [status.strip().lower() for status in statuses]
    if versions:
        clauses.append("version = ANY(%(versions)s)")
        params["versions"] = list(versions)
    if language:
        clauses.append("language = %(language)s")
        params["language"] = language
    return ("WHERE " + " AND ".join(clauses) if clauses else ""), params


def check_compatibility(meta: dict, model: str, model_path: str | None, dim: int,
                        snapshot: str | None) -> list[str]:
    """Lève PgIndexError si le modèle ou la dimension diffèrent de l'import ; renvoie les avertissements
    (chemin du modèle ou snapshot différents : il change entre local, Docker et Kaggle)."""
    if meta["model"] != model:
        raise PgIndexError(f"EMBEDDING_MODEL={model!r} mais l'index importé est encodé avec {meta['model']!r} : "
                           "utiliser le même modèle ou réimporter l'index")
    if meta["dim"] != dim:
        raise PgIndexError(f"dimension {dim} du modèle ≠ {meta['dim']} de l'index importé : "
                           "utiliser le même modèle ou réimporter l'index")
    warnings = []
    if (meta["model_path"] or None) != (model_path or None):
        warnings.append("EMBEDDING_MODEL_PATH diffère de celui de l'import (même modèle, chemin différent)")
    if meta["snapshot"] != snapshot:
        warnings.append(f"CORPUS_SNAPSHOT={snapshot!r} mais l'index importé vient du snapshot {meta['snapshot']!r} "
                        "(les documents ouverts suivent CORPUS_SNAPSHOT, la recherche suit l'index)")
    return warnings


class PgVectorRetriever:
    def __init__(self, embedder: Embedder, url: str, model: str, model_path: str | None = None,
                 snapshot: str | None = None, table: str = TABLE, statuses: list[str] | None = None,
                 versions: list[str] | None = None, same_language: bool = False):
        self.embedder, self.url = embedder, url
        self.statuses = [status.strip().lower() for status in statuses] if statuses else None
        self.versions, self.same_language = versions, same_language
        t = tables(table)
        self._select = sql.SQL("SELECT {cols}, -(embedding <#> %(q)s) FROM {chunks} ").format(
            cols=sql.SQL(", ").join(map(sql.Identifier, CHUNK_COLUMNS)), chunks=t["chunks"])
        with self._connect() as conn:
            try:
                row = conn.execute(sql.SQL("SELECT {cols} FROM {meta}").format(
                    cols=sql.SQL(", ").join(map(sql.Identifier, META_COLUMNS)), meta=t["meta"])).fetchone()
            except psycopg.errors.UndefinedTable:
                raise PgIndexError(ABSENT) from None
        if row is None:
            raise PgIndexError(ABSENT)
        meta = dict(zip(META_COLUMNS, row))
        for message in check_compatibility(meta, model, model_path, len(embedder.encode_queries(["dimension"])[0]),
                                           snapshot):
            logger.warning(message)
        self.corpus_id = meta["corpus_id"]
        logger.info("index pgvector : %d passages, modèle %s, snapshot %s, corpus %s%s", meta["n_chunks"],
                    meta["model"], meta["snapshot"], meta["corpus_id"],
                    f", statuts acceptés {self.statuses}" if self.statuses else "")

    def _connect(self) -> psycopg.Connection:
        try:
            conn = psycopg.connect(self.url, connect_timeout=3)
        except psycopg.OperationalError as exc:
            raise PgIndexError(f"base pgvector injoignable : {type(exc).__name__}") from None
        try:
            register_vector(conn)
        except psycopg.ProgrammingError:  # extension vector absente
            conn.close()
            raise PgIndexError(ABSENT) from None
        return conn

    def retrieve(self, query: str, language: Lang | None = None, k: int = 5) -> list[Passage]:
        q = np.asarray(self.embedder.encode_queries([query])[0], dtype=np.float32)
        where, params = build_where(self.statuses, self.versions, language if self.same_language else None)
        stmt = self._select + sql.SQL(where + " ORDER BY embedding <#> %(q)s, chunk_id LIMIT %(k)s")
        try:
            with self._connect() as conn:
                rows = conn.execute(stmt, {"q": q, "k": k, **params}).fetchall()
        except psycopg.Error as exc:
            raise PgIndexError(f"recherche pgvector impossible : {type(exc).__name__}") from None
        return [Passage(chunk=Chunk(**dict(zip(CHUNK_COLUMNS, row))), score=float(row[-1]), stage="dense")
                for row in rows]


def build_pgvector_retriever() -> PgVectorRetriever:
    """Retriever de RETRIEVER=pgvector : DATABASE_URL, EMBEDDING_MODEL[_PATH], PGVECTOR_ACCEPTED_STATUSES."""
    from src.retrieval.service import DEFAULT_SNAPSHOT

    url = os.getenv("DATABASE_URL")
    if not url:
        raise RuntimeError("RETRIEVER=pgvector demande DATABASE_URL")
    model = os.getenv("EMBEDDING_MODEL") or "bge-m3"
    model_path = os.getenv("EMBEDDING_MODEL_PATH") or None
    return PgVectorRetriever(load_embedder(model, model_path=model_path), url, model, model_path,
                             snapshot=os.getenv("CORPUS_SNAPSHOT", DEFAULT_SNAPSHOT) or None,
                             statuses=parse_statuses(os.getenv("PGVECTOR_ACCEPTED_STATUSES")))
