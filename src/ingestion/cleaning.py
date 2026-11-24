"""Nettoyage du texte extrait des PDF.

- retire les lignes d'en-tête / pied de page répétées sur la majorité des pages ;
- réduit les pointillés des formulaires (« ………… ») à un seul « … » ;
- normalise les espaces sans fusionner les lignes (la structure en étapes est gardée).
"""

from __future__ import annotations

import re
import unicodedata
from collections import Counter

_DOTS = re.compile(r"[.…·]{3,}|…+")
_SPACES = re.compile(r"[ \t ]+")


def normalize_line(line: str) -> str:
    line = unicodedata.normalize("NFC", line)
    line = _DOTS.sub(" … ", line)
    line = _SPACES.sub(" ", line)
    line = re.sub(r"(?:\s*…\s*){2,}", " … ", line)
    return line.strip()


def _key(line: str) -> str:
    """Clé de comparaison tolérante (casse, espaces, ESPRIT/ESPRIM)."""
    return re.sub(r"\s+", "", line.lower())


def find_boilerplate(texts: list[str], min_ratio: float = 0.5) -> set[str]:
    """Lignes présentes sur au moins `min_ratio` des pages : en-têtes et pieds de page."""
    if len(texts) < 2:
        return set()
    counts: Counter[str] = Counter()
    for text in texts:
        keys = {_key(normalize_line(line)) for line in text.splitlines()}
        counts.update(k for k in keys if k)
    threshold = max(2, int(min_ratio * len(texts) + 0.999))
    return {k for k, c in counts.items() if c >= threshold}


def _zone_keys(text: str, head: int = 6, tail: int = 4) -> set[str]:
    """Clés des lignes en haut et en bas de page, là où sont les en-têtes et pieds de page."""
    lines = [ln for ln in text.splitlines() if ln.strip()]
    zone = lines[:head] + lines[-tail:] if len(lines) > head + tail else lines
    return {k for k in (_key(normalize_line(ln)) for ln in zone) if k}


def find_corpus_boilerplate(texts_by_doc: dict[str, list[str]], min_ratio: float = 0.5,
                           min_docs: int = 3) -> dict[str, set[str]]:
    """En-têtes / pieds de page, document par document (pages PDF uniquement).

    Seules les lignes situées en haut ou en bas de page sont candidates. Une ligne est retirée
    d'un document si elle est sur au moins max(3, min_ratio × pages) de ses pages, ou si elle
    est en haut / bas de page dans au moins `min_docs` documents de plusieurs pages (papier à
    en-tête commun). Le contenu en milieu de page n'est jamais retiré par ces règles.
    """
    doc_keys = {sid: [_zone_keys(t) for t in texts] for sid, texts in texts_by_doc.items()}
    across: Counter[str] = Counter()
    for pages in doc_keys.values():
        if len(pages) >= 2:  # une fiche d'une page (brochure) a des titres, pas un papier à en-tête
            across.update(set().union(*pages))
    shared = {k for k, c in across.items() if c >= min_docs}
    out = {}
    for sid, pages in doc_keys.items():
        local: set[str] = set()
        if len(pages) >= 3:
            counts: Counter[str] = Counter()
            for keys in pages:
                counts.update(keys)
            threshold = max(3, int(min_ratio * len(pages) + 0.999))
            local = {k for k, c in counts.items() if c >= threshold}
        out[sid] = local | shared
    return out


def clean_page(text: str, boilerplate: set[str]) -> str:
    lines = []
    for raw in text.splitlines():
        line = normalize_line(raw)
        if not line or _key(line) in boilerplate:
            continue
        if re.fullmatch(r"[…\-\s]+", line):  # ligne de pointillés seule
            continue
        lines.append(line)
    return "\n".join(lines)
