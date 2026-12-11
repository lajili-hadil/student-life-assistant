"""Générateur déterministe sans modèle, pour les tests et le développement."""

from __future__ import annotations

from src.common.refusal import refusal_message
from src.common.schemas import Answer, Lang, Passage, Turn
from src.generation.citations import build_citations

_TEMPLATES: dict[Lang, str] = {
    "fr": "D'après les documents officiels : {content}",
    "en": "According to the official documents: {content}",
    "ar": "وفقاً للوثائق الرسمية: {content}",
}


class FakeGenerator:
    """Construit une réponse courte à partir du premier passage reçu."""

    name = "fake"

    def generate(
        self,
        query: str,
        language: Lang,
        passages: list[Passage],
        history: list[Turn] | None = None,
    ) -> Answer:
        """Renvoie une Answer conforme au contrat, sans téléchargement."""
        if not passages:
            return Answer(
                answer=refusal_message(language),
                language=language,
                refused=True,
                confidence=0.2,
            )

        first = passages[0]
        content = " ".join(first.chunk.text.split()[:60])
        template = _TEMPLATES.get(language, _TEMPLATES["fr"])
        answer = f"{template.format(content=content)} [p1]"

        score = first.score
        confidence = min(1.0, max(0.0, float(score))) if score is not None else 0.5

        return Answer(
            answer=answer,
            language=language,
            sources=build_citations(passages, {first.chunk.chunk_id}),
            confidence=confidence,
        )
