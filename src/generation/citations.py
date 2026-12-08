"""Construction des citations à partir des passages transmis par le reranker."""

from __future__ import annotations

import re

from src.common.schemas import Citation, Passage

_MARKER = re.compile(r"\[p(\d+)\]")
_SOURCE_MARKER = re.compile(r"p(\d+)", re.IGNORECASE)
_SOURCE_PAGE = re.compile(r"([^:\s]+):p(\d+)(?::c\w+)?", re.IGNORECASE)


def title_for(passage: Passage) -> str:
    """Retourne le titre d'un document, avec la chaîne de repli de l'ADR 0005."""
    chunk = passage.chunk
    title = getattr(chunk, "title", None)
    if title:
        return str(title)
    if chunk.file:
        return chunk.file.replace("\\", "/").split("/")[-1]
    return chunk.doc_id


def source_url_for(passage: Passage) -> str:
    """Une citation possède toujours une URL ; elle peut être vide."""
    return passage.chunk.source_url or ""


def markers_to_chunk_ids(text: str, passages: list[Passage]) -> set[str]:
    """Convertit les marqueurs [pN] de la réponse en identifiants de chunks."""
    used: set[str] = set()
    for match in _MARKER.finditer(text):
        index = int(match.group(1)) - 1
        if 0 <= index < len(passages):
            used.add(passages[index].chunk.chunk_id)
    return used


def source_to_chunk_ids(source: str, passages: list[Passage]) -> set[str]:
    """Convertit une source déclarée par le LLM en identifiants de chunks.

    Formats acceptés : "pN" (passage N), "DOC:pN" et "DOC:pN:cXX"
    (tous les passages de ce document à cette page).
    """
    text = source.strip().strip("[]").strip()
    marker = _SOURCE_MARKER.fullmatch(text)
    if marker:
        index = int(marker.group(1)) - 1
        if 0 <= index < len(passages):
            return {passages[index].chunk.chunk_id}
        return set()
    page_ref = _SOURCE_PAGE.fullmatch(text)
    if page_ref:
        doc_id, page = page_ref.group(1), int(page_ref.group(2))
        return {
            p.chunk.chunk_id
            for p in passages
            if p.chunk.doc_id == doc_id and p.chunk.page == page
        }
    return {p.chunk.chunk_id for p in passages if p.chunk.chunk_id == text}


def build_citations(
    passages: list[Passage], used_chunk_ids: set[str] | None = None
) -> list[Citation]:
    """Construit une citation par page citée, dans l'ordre des passages reçus."""
    citations: list[Citation] = []
    seen: set[tuple[str, int]] = set()
    for passage in passages:
        chunk = passage.chunk
        if used_chunk_ids is not None and chunk.chunk_id not in used_chunk_ids:
            continue
        key = (chunk.doc_id, chunk.page)
        if key in seen:
            continue
        seen.add(key)
        citations.append(
            Citation(
                doc_id=chunk.doc_id,
                title=title_for(passage),
                page=chunk.page,
                source_url=source_url_for(passage),
            )
        )
    return citations
