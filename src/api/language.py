"""Langue d'une question quand le client ne la fournit pas (F01).

Ordre de résolution : `language` explicite, détection sur la question, langue d'un tour de
l'historique (le plus récent d'abord), puis français.

Détection : écriture arabe majoritaire → ar ; sinon lingua, limitée à fr/en, qui répond None quand
les deux langues sont trop proches (mot isolé, sigle, nom propre). Limites : l'arabe écrit en lettres
latines n'est pas reconnu, et une langue autre que fr/en est rattachée à l'une des deux.
"""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Sequence
from typing import Literal, NamedTuple

from src.common.schemas import Lang, Turn

logger = logging.getLogger(__name__)

ARABIC_SHARE = 0.5  # part des lettres en écriture arabe au-dessus de laquelle le texte est de l'arabe
MIN_RELATIVE_DISTANCE = 0.4  # écart minimal de confiance fr/en de lingua ; en dessous : ambigu (None)
HISTORY_TURNS = 10
HISTORY_CHARS = 500
DEFAULT_LANGUAGE: Lang = "fr"

Source = Literal["explicit", "detected", "history", "default"]

# Blocs Unicode de l'écriture arabe : de base, supplément, étendu-A, formes de présentation A et B.
_ARABIC_BLOCKS = ((0x0600, 0x06FF), (0x0750, 0x077F), (0x08A0, 0x08FF), (0xFB50, 0xFDFF), (0xFE70, 0xFEFF))

_detector = None
_detector_lock = threading.Lock()


class Resolution(NamedTuple):
    language: Lang
    source: Source


def _is_arabic(char: str) -> bool:
    return any(low <= ord(char) <= high for low, high in _ARABIC_BLOCKS)


def _get_detector():
    """Charge lingua au premier appel (une seule fois, même avec des appels simultanés).

    L'import est ici et non en tête de fichier : une requête qui fournit `language` n'y touche pas."""
    global _detector
    if _detector is None:
        with _detector_lock:
            if _detector is None:
                from lingua import Language, LanguageDetectorBuilder

                start = time.perf_counter()
                _detector = (
                    LanguageDetectorBuilder.from_languages(Language.FRENCH, Language.ENGLISH)
                    .with_minimum_relative_distance(MIN_RELATIVE_DISTANCE)
                    .with_preloaded_language_models()
                    .build()
                )
                logger.info("détecteur de langue chargé duration_ms=%.0f", (time.perf_counter() - start) * 1000)
    return _detector


def warm_up_detector() -> None:
    """Charge le détecteur (lancé en tâche de fond au démarrage : /ready n'attend pas)."""
    try:
        _get_detector()
    except Exception:
        logger.exception("échec du chargement du détecteur de langue")


def detect_language(text: str) -> Lang | None:
    """`ar`, `fr` ou `en` ; None si le texte n'a pas de lettres ou si fr et en sont trop proches."""
    letters = [char for char in text if char.isalpha()]
    if not letters:
        return None
    if sum(_is_arabic(char) for char in letters) / len(letters) > ARABIC_SHARE:
        return "ar"
    language = _get_detector().detect_language_of(text)
    return None if language is None else language.iso_code_639_1.name.lower()  # type: ignore[return-value]


def resolve_language(question: str, history: Sequence[Turn], explicit: Lang | None = None) -> Resolution:
    if explicit is not None:
        return Resolution(explicit, "explicit")
    language = detect_language(question)
    if language is not None:
        return Resolution(language, "detected")
    for turn in reversed(history[-HISTORY_TURNS:]):
        language = detect_language(turn.content[:HISTORY_CHARS])
        if language is not None:
            return Resolution(language, "history")
    return Resolution(DEFAULT_LANGUAGE, "default")
