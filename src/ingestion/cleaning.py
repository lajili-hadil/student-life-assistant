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
