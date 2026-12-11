"""Feedback 👍/👎 : POST /api/feedback, stocké dans PostgreSQL (DATABASE_URL).

psycopg et du SQL simple : la dépendance est déjà dans requirements.txt et il n'y a qu'une table.
Une connexion par requête, sans pool. Si la base est indisponible, seul ce endpoint répond 503.
Les journaux ne contiennent jamais le texte de la question ni de la réponse.
"""

from __future__ import annotations

import logging
import os
import threading
from typing import Annotated, Literal

import psycopg
from fastapi import APIRouter, HTTPException, Request
from psycopg import sql
from pydantic import BaseModel, Field, StringConstraints

from src.common.schemas import Lang

MAX_QUESTION_CHARS = 1000  # comme /api/chat
MAX_ANSWER_CHARS = 10_000
MAX_COMMENT_CHARS = 500
MAX_SOURCES = 20
CONNECT_TIMEOUT_S = 3

logger = logging.getLogger(__name__)
router = APIRouter()

SCHEMA = sql.SQL("""
CREATE TABLE IF NOT EXISTS {table} (
    id BIGSERIAL PRIMARY KEY,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    question TEXT NOT NULL,
    language TEXT NOT NULL,
    answer TEXT NOT NULL,
    sources TEXT[] NOT NULL,
    refused BOOLEAN NOT NULL,
    rating SMALLINT NOT NULL CHECK (rating IN (-1, 1)),
    comment TEXT
)""")
INSERT = sql.SQL("INSERT INTO {table} (question, language, answer, sources, refused, rating, comment) "
                 "VALUES (%s, %s, %s, %s, %s, %s, %s)")


class FeedbackRequest(BaseModel):
    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1,
                                               max_length=MAX_QUESTION_CHARS)]
    language: Lang
    answer: Annotated[str, StringConstraints(max_length=MAX_ANSWER_CHARS)]
    sources: list[Annotated[str, StringConstraints(max_length=100)]] = Field(max_length=MAX_SOURCES)
    refused: bool
    rating: Literal[1, -1]
    comment: Annotated[str, StringConstraints(strip_whitespace=True,
                                              max_length=MAX_COMMENT_CHARS)] | None = None


class FeedbackUnavailable(Exception):
    """Base absente ou injoignable. Le message ne contient ni texte utilisateur ni identifiants."""


class FeedbackStore:
    def __init__(self, url: str | None, table: str = "feedback"):
        self.url, self.table = url, table
        self._ready = False
        self._lock = threading.Lock()

    @classmethod
    def from_env(cls) -> FeedbackStore:
        return cls(os.getenv("DATABASE_URL") or None)

    def _connect(self) -> psycopg.Connection:
        if not self.url:
            raise FeedbackUnavailable("DATABASE_URL absente")
        return psycopg.connect(self.url, connect_timeout=CONNECT_TIMEOUT_S)

    def ensure_schema(self) -> None:
        """Crée la table si elle manque (idempotent ; le verrou évite deux CREATE simultanés)."""
        with self._lock:
            if self._ready:
                return
            with self._connect() as conn:
                conn.execute(SCHEMA.format(table=sql.Identifier(self.table)))
            self._ready = True

    def try_init(self) -> None:
        """Appelé au démarrage en tâche de fond : un échec est seulement journalisé."""
        try:
            self.ensure_schema()
        except (FeedbackUnavailable, psycopg.Error) as exc:
            logger.warning("table feedback non créée au démarrage : %s", type(exc).__name__)

    def save(self, feedback: FeedbackRequest) -> None:
        try:
            self.ensure_schema()
            with self._connect() as conn:
                conn.execute(INSERT.format(table=sql.Identifier(self.table)), (
                    feedback.question, feedback.language, feedback.answer, feedback.sources,
                    feedback.refused, feedback.rating, feedback.comment))
        except psycopg.Error as exc:
            raise FeedbackUnavailable(type(exc).__name__) from None


@router.post("/api/feedback", status_code=201)
def post_feedback(feedback: FeedbackRequest, request: Request) -> dict:
    # Route synchrone : FastAPI l'exécute dans son pool de threads, /api/chat n'est pas bloqué.
    try:
        request.app.state.feedback_store.save(feedback)
    except FeedbackUnavailable as exc:
        logger.warning("feedback non enregistré : %s", exc)
        raise HTTPException(503, "enregistrement du feedback indisponible") from None
    return {"status": "saved"}
