"""Formats d'échange entre les modules.

Ce fichier est le contrat de l'équipe : toute modification passe par une PR dédiée.
"""

from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field

Lang = Literal["fr", "en", "ar"]
DocStatus = Literal["draft", "validated", "expired"]
Stage = Literal["dense", "bm25", "hybrid", "rerank"]


class Document(BaseModel):
    """Document source officiel (PDF ou page web)."""

    doc_id: str
    title: str
    source_url: str
    language: Lang
    status: DocStatus = "draft"
    version: str = "1"
    last_verified: date


class Chunk(BaseModel):
    """Passage découpé dans un document, avec sa page d'origine.

    `doc_id` correspond au `source_id` du manifest (ex. DOC002).
    Les champs après `text` sont des métadonnées de traçabilité, optionnelles.
    """

    chunk_id: str
    doc_id: str
    page: int = Field(ge=1)
    language: Lang
    text: str
    version: str | None = None
    family: str | None = None
    source_url: str | None = None
    file: str | None = None
    verification_status: str | None = None
    warning: str | None = None
    context: str | None = None  # titre ajouté devant le texte pour l'indexation (pas affiché)
    title: str | None = None  # titre du document (manifest)
    locator_kind: str | None = None  # pdf_page, xlsx_sheet_ordinal, image, web_text_snapshot
    locator: dict | None = None  # ex. {"sheet": "3A", "range": "A1:H26"} : à afficher dans la citation


class Passage(BaseModel):
    """Chunk retrouvé pour une question, avec son score et l'étage qui l'a produit.

    `dense_score` conserve le score de la recherche dense quand un étage suivant
    (reranker) remplace `score` par le sien, pour comparer les deux en aval.
    """

    chunk: Chunk
    score: float
    stage: Stage
    dense_score: float | None = None


class Citation(BaseModel):
    """Source citée. Pour un classeur Excel, `page` est l'ordinal de feuille :
    afficher `locator` (feuille, plage), jamais une « page » du classeur."""

    doc_id: str
    title: str
    page: int
    source_url: str
    locator_kind: str | None = None
    locator: dict | None = None


class Turn(BaseModel):
    """Un message de l'historique de conversation."""

    role: Literal["user", "assistant"]
    content: str


class Answer(BaseModel):
    """Réponse renvoyée par le pipeline à l'API."""

    answer: str
    language: Lang
    sources: list[Citation] = []
    refused: bool = False
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)


class EvalQuestion(BaseModel):
    """Question du jeu de test (préparé par M4)."""

    qid: str
    question: str
    language: Lang
    answerable: bool
    gold_chunk_ids: list[str] = []
    reference_answer: str | None = None


class TrainingPair(BaseModel):
    """Paire question–passage pour le fine-tuning des embeddings et du reranker."""

    question: str
    language: Lang
    positive_chunk_id: str
    hard_negative_chunk_ids: list[str] = []
    synthetic: bool = True
