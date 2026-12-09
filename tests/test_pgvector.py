"""Tests du retriever pgvector (M5) : logique sans base, puis comparaison avec numpy si DATABASE_URL est définie."""

import os
import uuid
from pathlib import Path

import numpy as np
import psycopg
import pytest
from psycopg import sql

from src.common.schemas import Chunk
from src.ingestion.loader import load_dev_questions, load_manifest
from src.pipeline import build_pipeline
from src.retrieval.embedders import HashingEmbedder
from src.retrieval.pg_index import CHUNK_COLUMNS, PgIndexError, import_index, tables
from src.retrieval.pg_retriever import (
    PgVectorRetriever,
    build_pgvector_retriever,
    build_where,
    check_compatibility,
    parse_statuses,
)
from src.retrieval.service import build_retriever

DATA = Path(__file__).resolve().parent.parent / "data"
URL = os.getenv("DATABASE_URL")
needs_db = pytest.mark.skipif(not URL, reason="DATABASE_URL absente : pas de PostgreSQL pour ce test")
META = {"model": "bge-m3", "model_path": None, "dim": 1024, "snapshot": "review"}


def test_columns_cover_the_chunk_contract():
    assert set(Chunk.model_fields) <= set(CHUNK_COLUMNS)  # un champ ajouté à Chunk doit entrer dans la table


@pytest.mark.parametrize("raw, expected", [
    (None, None), ("", None), (" | ", None), ("validated", ["validated"]),
    (" Validated | DRAFT |", ["validated", "draft"])])
def test_accepted_statuses_are_parsed(raw, expected):
    assert parse_statuses(raw) == expected


def test_where_clause_is_empty_without_filters():
    assert build_where(None, None, None) == ("", {})
    where, params = build_where(["Validated "], ["2025"], "fr")
    assert where.count(" AND ") == 2
    assert params == {"statuses": ["validated"], "versions": ["2025"], "language": "fr"}


def test_incompatible_model_or_dimension_is_refused_with_a_clear_message():
    assert check_compatibility(META, "bge-m3", None, 1024, "review") == []
    with pytest.raises(PgIndexError, match="dimension 512 du modèle ≠ 1024"):
        check_compatibility(META, "bge-m3", None, 512, "review")
    with pytest.raises(PgIndexError, match="e5-large.*bge-m3"):
        check_compatibility(META, "e5-large", None, 1024, "review")
    paths_and_snapshot = check_compatibility(META, "bge-m3", "/models/ft", 1024, "core")
    assert len(paths_and_snapshot) == 2  # avertissements seulement : chemin du modèle, snapshot


def test_pipeline_builds_the_pgvector_retriever(monkeypatch):
    sentinel = object()
    for name in ("RERANKER", "RERANK_THRESHOLD", "K_RETRIEVE"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("RETRIEVER", "pgvector")
    monkeypatch.setenv("GENERATOR", "fake")
    monkeypatch.setattr("src.retrieval.pg_retriever.build_pgvector_retriever", lambda: sentinel)
    pipeline = build_pipeline()
    assert pipeline.retriever is sentinel and pipeline.k_retrieve == 20


def test_pgvector_needs_a_database_url(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(RuntimeError, match="DATABASE_URL"):
        build_pgvector_retriever()


def test_unreachable_database_fails_without_leaking_credentials():
    with pytest.raises(PgIndexError, match="injoignable") as error:
        PgVectorRetriever(HashingEmbedder(), "postgresql://user:secret@127.0.0.1:9/db", "hashing-test")
    assert "secret" not in str(error.value)


@pytest.fixture(scope="module")
def dense(tmp_path_factory):
    """Index numpy du corpus review avec l'embedder de test : pas de modèle à télécharger."""
    index = tmp_path_factory.mktemp("index")
    return build_retriever(DATA, model="hashing-test", index_dir=index, snapshot="review"), index


def test_import_refuses_an_index_built_with_another_model(dense, tmp_path):
    _, index = dense
    with pytest.raises(PgIndexError, match="construit avec 'hashing-test'"):
        import_index(index, "postgresql://inutilise", DATA, "e5-base")
    with pytest.raises(PgIndexError, match="introuvable"):
        import_index(tmp_path, "postgresql://inutilise", DATA, "hashing-test")


@pytest.fixture(scope="module")
def imported(dense):
    _, index = dense
    table = f"chunks_test_{uuid.uuid4().hex[:8]}"
    outcome = import_index(index, URL, DATA, "hashing-test", table=table)
    yield table, outcome
    with psycopg.connect(URL) as conn:
        for name in tables(table).values():
            conn.execute(sql.SQL("DROP TABLE IF EXISTS {t}").format(t=name))


def retriever(table, **options):
    return PgVectorRetriever(HashingEmbedder(), URL, "hashing-test", table=table, **options)


@needs_db
def test_import_is_idempotent_and_stores_the_source_status(dense, imported):
    numpy_retriever, index = dense
    table, first = imported
    manifest = load_manifest(DATA)
    assert first == "imported"
    assert import_index(index, URL, DATA, "hashing-test", table=table) == "unchanged"
    assert import_index(index, URL, DATA, "hashing-test", table=table, force=True) == "imported"
    with psycopg.connect(URL) as conn:
        rows = conn.execute(sql.SQL("SELECT doc_id, source_status FROM {t}").format(t=tables(table)["chunks"])).fetchall()
        meta = conn.execute(sql.SQL("SELECT model, dim, n_chunks, snapshot, corpus_id FROM {t}").format(
            t=tables(table)["meta"])).fetchall()
    assert len(rows) == len(numpy_retriever.chunks)  # pas de doublon après le second import
    assert {(doc, status) for doc, status in rows} == {(c.doc_id, manifest[c.doc_id]["status"])
                                                      for c in numpy_retriever.chunks}
    assert meta == [("hashing-test", 512, len(rows), "review", numpy_retriever.corpus_id)]


@needs_db
def test_top5_is_identical_to_numpy_on_dev_questions(dense, imported):
    numpy_retriever, _ = dense
    pg = retriever(imported[0])
    questions = load_dev_questions(DATA)
    assert len(questions) >= 20
    for q in questions:
        expected = numpy_retriever.retrieve(q["question"], q["language"], k=5)
        got = pg.retrieve(q["question"], q["language"], k=5)
        assert [p.chunk.chunk_id for p in got] == [p.chunk.chunk_id for p in expected], q["id"]
        assert [p.chunk for p in got] == [p.chunk for p in expected]  # métadonnées et locators intacts
        assert np.allclose([p.score for p in got], [p.score for p in expected], atol=1e-5)
        assert {p.stage for p in got} == {"dense"}


@needs_db
def test_status_filter_is_exact_and_off_by_default(dense, imported):
    numpy_retriever, _ = dense
    table = imported[0]
    manifest = load_manifest(DATA)
    query = "rapport de stage"
    assert len(retriever(table).retrieve(query, "fr", k=1000)) == len(numpy_retriever.chunks)
    for statuses, wanted in ((["validated"], "validated"), ([" DRAFT "], "draft")):
        got = retriever(table, statuses=statuses).retrieve(query, "fr", k=1000)
        assert {manifest[p.chunk.doc_id]["status"] for p in got} <= {wanted}
        assert len(got) == sum(1 for c in numpy_retriever.chunks if manifest[c.doc_id]["status"] == wanted)
    assert retriever(table, statuses=["valid"]).retrieve(query, "fr", k=5) == []  # pas de correspondance partielle


@needs_db
def test_language_and_version_filters_are_optional(dense, imported):
    numpy_retriever, _ = dense
    table = imported[0]
    version = numpy_retriever.chunks[0].version
    assert {p.chunk.language for p in retriever(table, same_language=True).retrieve("internship", "en", k=1000)} == {"en"}
    assert retriever(table, same_language=True).retrieve("stage", "ar", k=5) == []  # aucun chunk arabe
    assert len(retriever(table).retrieve("stage", "ar", k=5)) == 5  # sans filtre, la langue est ignorée
    got = retriever(table, versions=[version]).retrieve("stage", "fr", k=1000)
    assert got and {p.chunk.version for p in got} == {version}


@needs_db
def test_wrong_dimension_model_or_missing_index_fails_at_startup(imported):
    table = imported[0]
    with pytest.raises(PgIndexError, match="dimension 256 du modèle ≠ 512"):
        PgVectorRetriever(HashingEmbedder(dim=256), URL, "hashing-test", table=table)
    with pytest.raises(PgIndexError, match="e5-base.*hashing-test"):
        PgVectorRetriever(HashingEmbedder(), URL, "e5-base", table=table)
    with pytest.raises(PgIndexError, match="absent"):
        retriever("chunks_inexistante")
