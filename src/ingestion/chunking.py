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
from src.ingestion.cleaning import clean_page, find_corpus_boilerplate
from src.ingestion.loader import Page
from src.ingestion.tables import render_pipe_table, render_sheet

TokenCounter = Callable[[str], int]

# Début d'un nouveau bloc : titre en majuscules, étape numérotée, puce, libellé « Xxx : »
_BLOCK_START = re.compile(
    r"^(?:\d+\s*[.)-]\s|[▪•\-]\s|[A-ZÉÈÀÂÎÔÛÇ’' ]{6,}$|[A-ZÉ][^:]{2,40}:|Article\s*\d+)")
_ARTICLE = re.compile(r"(?=\bArticle\s*\d+\s*[–-])")
_SENTENCE_END = re.compile(r"(?<=[.!?;])\s+")
LONG_LINE = 60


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


def context_header(family: str | None, title: str | None, doc_title: str | None = None) -> str | None:
    """Titre de contexte : titre du document (manifest) sinon libellé de famille, puis titre de page."""
    head = doc_title or FAMILY_LABELS.get(family or "", family)
    parts = [p for p in (head, title) if p]
    if len(parts) == 2 and parts[1].lower() in parts[0].lower():
        parts = parts[:1]
    return " — ".join(parts) if parts else None


def word_count(text: str) -> int:
    return len(text.split())


def _explode(line: str) -> list[str]:
    """Une ligne très longue (PDF extrait sans retours à la ligne) est coupée aux articles,
    puis aux fins de phrase."""
    if len(line.split()) <= LONG_LINE:
        return [line]
    out = []
    for part in (p.strip() for p in _ARTICLE.split(line)):
        if not part:
            continue
        out.extend(_SENTENCE_END.split(part) if len(part.split()) > LONG_LINE else [part])
    return out


def split_blocks(text: str) -> list[str]:
    """Regroupe les lignes en blocs logiques (une étape, un paragraphe, une rubrique, un article)."""
    blocks: list[list[str]] = []
    for line in (piece for raw in text.splitlines() for piece in _explode(raw)):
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
    blocks = []
    for block in split_blocks(text):  # bloc trop long : on le redécoupe d'abord par lignes / phrases
        if count(block) > chunk_size and "\n" in block:
            blocks.extend(block.split("\n"))
        else:
            blocks.append(block)
    chunks: list[str] = []
    current: list[str] = []
    size = 0
    for block in blocks:
        n = count(block)
        if current and size + n > chunk_size:
            chunks.append("\n".join(current))
            current = _tail(current, overlap, count)
            size = sum(count(b) for b in current)
        if n > chunk_size:  # une seule ligne trop longue : découpe par mots, en dernier recours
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


def _table_chunks(page: Page, chunk_size: int, overlap: int, count: TokenCounter) -> list[str]:
    """Tableaux : feuille Excel (une ligne par module, par semestre) ou tableau transcrit
    « Colonnes : … » (plans prépa). Le titre du groupe est répété dans chaque chunk.
    Retourne [] si la page n'est pas un tableau reconnu."""
    if page.meta.get("locator_kind") == "xlsx_sheet_ordinal":
        groups = render_sheet(page.text)
    else:
        groups = render_pipe_table(page.text)
    out = []
    for title, lines in groups:  # une ligne de tableau n'est jamais coupée ; pas de chevauchement
        current: list[str] = []
        for line in lines:
            if current and count("\n".join(current + [line])) > chunk_size:
                out.append(title + "\n" + "\n".join(current))
                current = []
            current.append(line)
        if current:
            out.append(title + "\n" + "\n".join(current))
    return out


def build_chunks(pages: list[Page], chunk_size: int = 300, overlap: int = 50,
                 count: TokenCounter = word_count, min_ratio: float = 0.5) -> list[Chunk]:
    """Les en-têtes et pieds de page répétés sont détectés document par document (PDF seulement)."""
    by_source: dict[str, list[str]] = {}
    for p in pages:
        if p.meta.get("locator_kind") in (None, "pdf_page"):  # images, web, Excel : pas d'en-tête
            by_source.setdefault(p.source_id, []).append(p.text)
    boilerplate = find_corpus_boilerplate(by_source, min_ratio)

    out: list[Chunk] = []
    for page in pages:
        meta = dict(page.meta)
        doc_title = meta.get("title")
        pieces = _table_chunks(page, chunk_size, overlap, count)
        if pieces:
            context = context_header(meta.get("family"), None, doc_title)
        else:
            cleaned = clean_page(page.text, boilerplate.get(page.source_id, set()))
            context = context_header(meta.get("family"), page_title(cleaned), doc_title)
            pieces = chunk_page(cleaned, chunk_size, overlap, count)
        for i, text in enumerate(pieces, start=1):
            out.append(Chunk(
                chunk_id=f"{page.source_id}:p{page.page}:c{i:02d}",
                doc_id=page.source_id,
                page=page.page,
                language=page.language,
                text=text,
                context=context,
                **meta,
            ))
    return out
