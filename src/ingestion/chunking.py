"""Découpage des pages en chunks.

Règles (README du pack membre 1) :
- jamais deux pages dans un même chunk ;
- découpage aux frontières de sections / paragraphes / étapes numérotées ;
- taille cible et chevauchement en « tokens » : paramètres à comparer, pas des exigences.

Par défaut un token est approximé par un mot. Passer `count_tokens` pour utiliser
le tokenizer du modèle d'embeddings.
"""

from __future__ import annotations

import re
from collections.abc import Callable

from src.common.schemas import Chunk
from src.ingestion.cleaning import clean_page, find_boilerplate
from src.ingestion.loader import Page

TokenCounter = Callable[[str], int]

# Début d'un nouveau bloc : titre en majuscules, étape numérotée, puce, libellé « Xxx : »
_BLOCK_START = re.compile(r"^(?:\d+\s*[.)-]\s|[▪•\-]\s|[A-ZÉÈÀÂÎÔÛÇ’' ]{6,}$|[A-ZÉ][^:]{2,40}:)")


FAMILY_LABELS = {
    "STAGE": "Stage d'été (stage de perfectionnement ouvrier ou technicien)",
    "PFE": "Projet de fin d'études (PFE)",
}

_TITLE = re.compile(r"^[A-ZÉÈÀÂÎÔÛÇ0-9’'\- ]{12,}$")


def page_title(text: str) -> str | None:
    """Titre de la page : ligne « Objet : … » ou première ligne en majuscules."""
    lines = text.splitlines()
    for line in lines:
        if line.lower().startswith("objet"):
            return line.split(":", 1)[-1].strip() or None
    for line in lines:
        if _TITLE.match(line.strip()):
            return line.strip()
    return None


def context_header(family: str | None, title: str | None) -> str | None:
    parts = [FAMILY_LABELS.get(family or "", family), title]
    parts = [p for p in parts if p]
    return " — ".join(parts) if parts else None


def word_count(text: str) -> int:
    return len(text.split())


def split_blocks(text: str) -> list[str]:
    """Regroupe les lignes en blocs logiques (une étape, un paragraphe, une rubrique)."""
    blocks: list[list[str]] = []
    for line in text.splitlines():
        if not blocks or _BLOCK_START.match(line):
            blocks.append([line])
        else:
            blocks[-1].append(line)
    return ["\n".join(b) for b in blocks]


def _tail(blocks: list[str], overlap: int, count: TokenCounter) -> list[str]:
    """Derniers blocs du chunk précédent, dans la limite de `overlap` tokens."""
    out: list[str] = []
    total = 0
    for block in reversed(blocks):
        n = count(block)
        if total + n > overlap:
            break
        out.insert(0, block)
        total += n
    return out


def chunk_page(text: str, chunk_size: int = 300, overlap: int = 50,
               count: TokenCounter = word_count) -> list[str]:
    blocks = split_blocks(text)
    chunks: list[str] = []
    current: list[str] = []
    size = 0
    for block in blocks:
        n = count(block)
        if current and size + n > chunk_size:
            chunks.append("\n".join(current))
            current = _tail(current, overlap, count)
            size = sum(count(b) for b in current)
        if n > chunk_size:  # bloc trop long : découpe par mots
            words = block.split()
            step = max(1, chunk_size - overlap)
            for start in range(0, len(words), step):
                piece = " ".join(words[start:start + chunk_size])
                chunks.append("\n".join(current + [piece]) if current else piece)
                current, size = [], 0
            continue
        current.append(block)
        size += n
    if current:
        chunks.append("\n".join(current))
    # supprime un dernier chunk entièrement contenu dans le précédent (effet du chevauchement)
    if len(chunks) > 1 and chunks[-1] in chunks[-2]:
        chunks.pop()
    return chunks


def build_chunks(pages: list[Page], chunk_size: int = 300, overlap: int = 50,
                 count: TokenCounter = word_count, min_ratio: float = 0.5) -> list[Chunk]:
    boilerplate = find_boilerplate([p.text for p in pages], min_ratio)
    out: list[Chunk] = []
    for page in pages:
        cleaned = clean_page(page.text, boilerplate)
        context = context_header(page.meta.get("family"), page_title(cleaned))
        for i, text in enumerate(chunk_page(cleaned, chunk_size, overlap, count), start=1):
            out.append(Chunk(
                chunk_id=f"{page.source_id}:p{page.page}:c{i:02d}",
                doc_id=page.source_id,
                page=page.page,
                language=page.language,
                text=text,
                context=context,
                **page.meta,
            ))
    return out
