"""Analyse de la sortie du LLM et construction de l'objet Answer."""

from __future__ import annotations

import json

from src.common.refusal import refusal_message
from src.common.schemas import Answer, Lang, Passage
from src.generation.citations import (
    build_citations,
    markers_to_chunk_ids,
    source_to_chunk_ids,
)

_LANGS: tuple[str, ...] = ("fr", "en", "ar")


def strip_fences(raw: str) -> str:
    """Retire les balises Markdown éventuelles autour du JSON."""
    text = raw.strip()
    if text.startswith("```"):
        text = text[3:].removeprefix("json")
        text = text.rsplit("```", 1)[0]
    return text.strip()


def fallback_answer(raw: str, language: Lang, passages: list[Passage]) -> Answer:
    """Réponse de repli quand la sortie du LLM n'est pas exploitable."""
    text = strip_fences(raw).strip('"').strip()
    return Answer(
        answer=text[:2000],
        language=language,
        sources=build_citations(passages),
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
        return Answer(
            answer=refusal_message(language),
            language=language,
            refused=True,
            confidence=0.2,
        )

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
        answer=answer,
        language=output_language,
        sources=citations,
        confidence=confidence,
    )
