"""Reformulation déterministe des questions de suivi à partir de l'historique."""

from __future__ import annotations

from src.common.schemas import Turn

_FOLLOW_UP_MARKERS: tuple[str, ...] = (
    "et ",
    "et pour",
    "pour ",
    "concernant ",
    "and ",
    "what about",
    "how about",
    "ماذا عن",
    "بالنسبة",
    "و ",
    "كيف ",
)


def last_user_question(history: list[Turn]) -> str | None:
    """Retourne la dernière question de l'utilisateur, ou None."""
    for turn in reversed(history):
        if turn.role == "user" and turn.content.strip():
            return turn.content.strip()
    return None


def rewrite_query(query: str, history: list[Turn] | None = None) -> str:
    """Ajoute le contexte de la question précédente aux questions de suivi."""
    previous = last_user_question(history or [])
    if not previous:
        return query
    lowered = query.strip().lower()
    is_follow_up = any(
        lowered.startswith(marker) or marker in lowered[:20]
        for marker in _FOLLOW_UP_MARKERS
    )
    if not is_follow_up:
        return query
    return f"{query.strip()} — contexte : {previous}"
