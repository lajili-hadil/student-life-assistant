"""Messages de refus partagés par le reranking, la génération et l'API."""

from __future__ import annotations

from typing import Literal

Lang = Literal["fr", "en", "ar"]

REFUSAL_MESSAGES: dict[Lang, str] = {
    "fr": "Je n'ai pas trouvé cette information dans les documents officiels. "
          "Contactez le service de scolarité.",
    "en": "I could not find this information in the official documents. "
          "Please contact the registrar's office.",
    "ar": "لم أجد هذه المعلومة في الوثائق الرسمية. يرجى الاتصال بمصلحة الشؤون الطلابية.",
}


def refusal_message(language: Lang) -> str:
    """Retourne le message de refus dans la langue demandée."""
    return REFUSAL_MESSAGES.get(language, REFUSAL_MESSAGES["fr"])
