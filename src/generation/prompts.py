"""Prompts anti-hallucination et format de sortie du générateur."""

from __future__ import annotations

from src.common.schemas import Lang, Passage, Turn

OUTPUT_FORMAT = (
    'Réponds uniquement avec un objet JSON : '
    '{"answer": "Premier fait [p1]. Second fait [p3].", "language": "fr", '
    '"sources": ["p1", "p3"], "confidence": 0.0, "refused": false}. '
    "Chaque phrase factuelle doit obligatoirement se terminer par un marqueur [pN]. "
    "sources est la liste des marqueurs des passages utilisés (p1, p2…), "
    "jamais des identifiants de chunks."
)

LANGUAGE_REMINDERS: dict[Lang, str] = {
    "fr": "Réponds uniquement en français.",
    "en": "Answer only in English, even if the passages are in French.",
    "ar": "أجب باللغة العربية فقط حتى لو كانت المقاطع بالفرنسية.",
}

SYSTEM_PROMPTS: dict[Lang, str] = {
    "fr": (
        "Tu es l'assistant officiel d'une université. Réponds en français, "
        "même si les passages sont dans une autre langue. "
        "Utilise uniquement les informations contenues dans les passages fournis. "
        "Termine chaque phrase factuelle par un marqueur [pN] correspondant au passage. "
        "Ne invente aucune procédure, date, pièce ou contact. "
        "Ne présente jamais une réponse comme une décision officielle. "
        "Si les passages ne contiennent pas la réponse, renvoie refused à true. " + OUTPUT_FORMAT
    ),
    "en": (
        "You are the official assistant of a university. Answer in English, "
        "even when the passages are written in another language. "
        "Use only the information contained in the provided passages. "
        "End every factual sentence with a [pN] marker pointing to the passage. "
        "Do not invent any procedure, date, document or contact. "
        "Never present an answer as an official decision. "
        "If the passages do not contain the answer, set refused to true. " + OUTPUT_FORMAT
    ),
    "ar": (
        "أنت المساعد الرسمي للجامعة. أجب باللغة العربية حتى لو كانت المقاطع بلغة أخرى. "
        "استخدم فقط المعلومات الموجودة في المقاطع المقدمة. "
        "أنه كل جملة تحتوي على معلومة بعلامة [pN] تشير إلى المقطع. "
        "لا تخترع أي إجراء أو تاريخ أو وثيقة أو جهة اتصال. "
        "لا تقدم إجابتك على أنها قرار رسمي. "
        "إذا لم تحتوِ المقاطع على الإجابة، اجعل refused يساوي true. " + OUTPUT_FORMAT
    ),
}


def format_passage(index: int, passage: Passage) -> str:
    """Affiche un passage avec son marqueur et ses avertissements de traçabilité."""
    chunk = passage.chunk
    lines = [f"[p{index}] {chunk.text}"]
    meta = f"doc={chunk.doc_id} page={chunk.page}"
    if chunk.verification_status and chunk.verification_status != "validated":
        meta += f" statut={chunk.verification_status}"
    if chunk.warning:
        meta += f" avertissement={chunk.warning}"
    lines.append(meta)
    return "\n".join(lines)


def build_passages_block(passages: list[Passage]) -> str:
    """Concatène les passages numérotés utilisés dans le prompt."""
    if not passages:
        return "(aucun passage)"
    return "\n\n".join(format_passage(i, p) for i, p in enumerate(passages, start=1))


def build_messages(
    query: str,
    language: Lang,
    passages: list[Passage],
    history: list[Turn] | None = None,
    rewritten_query: str | None = None,
) -> list[dict[str, str]]:
    """Construit les messages système et utilisateur attendus par le LLM."""
    effective_query = rewritten_query or query
    recent = list(history or [])[-4:]
    history_lines = "\n".join(f"{turn.role}: {turn.content}" for turn in recent)

    sections = [
        "PASSAGES:\n" + build_passages_block(passages),
    ]
    if history_lines:
        sections.append("HISTORIQUE:\n" + history_lines)
    sections.append("QUESTION: " + effective_query)
    sections.append(LANGUAGE_REMINDERS.get(language, LANGUAGE_REMINDERS["fr"]))

    return [
        {"role": "system", "content": SYSTEM_PROMPTS.get(language, SYSTEM_PROMPTS["fr"])},
        {"role": "user", "content": "\n\n".join(sections)},
    ]
