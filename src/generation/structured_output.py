"""Analyse de la sortie du LLM et construction de l'objet Answer."""

from __future__ import annotations

import json
import re

from src.common.refusal import refusal_message
from src.common.schemas import Answer, Lang, Passage
from src.generation.citations import (
    build_citations,
    markers_to_chunk_ids,
    renumber_markers,
    source_to_chunk_ids,
)

_LANGS: tuple[str, ...] = ("fr", "en", "ar")
# Valeur du champ "answer", éventuellement non terminée ; tolère les guillemets simples
# autour de la clé et les échappements dans la valeur.
_ANSWER_FIELD = re.compile(r"""["']?answer["']?\s*:\s*"((?:[^"\\]|\\.)*)""", re.DOTALL)


def strip_fences(raw: str) -> str:
    """Retire les balises Markdown éventuelles autour du JSON."""
    text = raw.strip()
    if text.startswith("```"):
        text = text[3:].removeprefix("json")
        text = text.rsplit("```", 1)[0]
    return text.strip()


def refused_answer(language: Lang) -> Answer:
    """Refus standard, dans la langue de la question et sans source."""
    return Answer(
        answer=refusal_message(language),
        language=language,
        refused=True,
        confidence=0.2,
    )


def extract_answer_field(raw: str) -> str | None:
    """Récupère la valeur du champ "answer" d'un JSON invalide ou tronqué.

    La chaîne peut être non terminée (sortie coupée) ; les échappements JSON
    sont décodés quand c'est possible.
    """
    match = _ANSWER_FIELD.search(raw or "")
    if match is None:
        return None
    value = match.group(1)
    try:
        return json.loads(f'"{value}"', strict=False)
    except ValueError:  # échappement invalide ou tronqué (\u00…) : valeur brute
        return value


def fallback_answer(raw: str, language: Lang, passages: list[Passage]) -> Answer:
    """Repli quand la sortie du LLM n'est pas un JSON exploitable.

    Si le champ "answer" peut être récupéré et contient des marqueurs [pN]
    valides, la réponse partielle est renvoyée avec les seuls passages cités ;
    sinon, la réponse est un refus sans source.
    """
    answer = (extract_answer_field(raw) or "").strip()
    used = markers_to_chunk_ids(answer, passages)
    if not used:
        return refused_answer(language)
    citations = build_citations(passages, used)
    return Answer(
        answer=renumber_markers(answer, passages, citations),
        language=language,
        sources=citations,
        confidence=0.3,
    )


def parse_answer(raw: str, language: Lang, passages: list[Passage]) -> Answer:
    """Convertit la sortie structurée du LLM en réponse conforme au contrat."""
    try:
        data = json.loads(strip_fences(raw))
    except (TypeError, ValueError):
        return fallback_answer(raw, language, passages)

    if not isinstance(data, dict):
        return fallback_answer(raw, language, passages)

    if bool(data.get("refused", False)):
        return refused_answer(language)

    answer = str(data.get("answer", "")).strip()
    if not answer:
        return fallback_answer(raw, language, passages)

    output_language = data.get("language")
    if output_language not in _LANGS:
        output_language = language

    used = markers_to_chunk_ids(answer, passages)
    sources = data.get("sources") or []
    if isinstance(sources, list):
        for item in sources:
            source = item.get("chunk_id") if isinstance(item, dict) else item
            if isinstance(source, str):
                used |= source_to_chunk_ids(source, passages)

    citations = build_citations(passages, used or None)
    if not citations:
        citations = build_citations(passages)

    try:
        confidence = float(data.get("confidence", 0.5))
    except (TypeError, ValueError):
        confidence = 0.5
    confidence = min(1.0, max(0.0, confidence))

    return Answer(
        answer=renumber_markers(answer, passages, citations),
        language=output_language,
        sources=citations,
        confidence=confidence,
    )
