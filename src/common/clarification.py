"""Demande de clarification pour une question trop générale (F03 : « refus ou clarification »).

Une question très courte (« plan d'étude », « emploi du temps ») retrouve souvent les bons documents, mais le
reranker lui donne un score trop bas pour répondre sans risque. Plutôt qu'un refus sec, l'assistant indique les
documents retrouvés et demande de préciser (spécialité, année, module…). Il n'affirme rien d'autre : aucune réponse
n'est générée, la réponse reste marquée `refused` et ne cite que les documents trouvés.

Seuls les documents dont le score du reranker atteint CLARIFY_MIN_SCORE (0.05) sont proposés ; sans document assez
proche, le refus habituel s'applique, suivi d'une invitation à reformuler (« paiement » ne retrouve que des documents
sans rapport, scores ≤ 0.004).
Mesure sur 24 questions courtes FR/EN/AR (scripts/clarification_scores.py, docs/results/clarification/) : questions
avec documents pertinents à 0.18 au moins, questions sans document pertinent à 0.013 au plus.

Les questions longues sous le seuil restent refusées comme avant : une question précise sans réponse dans le corpus
ne doit pas recevoir de liste de documents qui laisserait croire que la réponse s'y trouve.
"""

from __future__ import annotations

import os
import re

from src.common.schemas import Answer, Citation, Lang, Passage

MAX_WORDS = 4  # au-delà, la question est assez précise : refus habituel sous le seuil
MAX_DOCUMENTS = 3
MIN_SCORE = float(os.getenv("CLARIFY_MIN_SCORE") or 0.05)  # score reranker minimal d'un document proposé
_WORD = re.compile(r"[^\W\d_]+", re.UNICODE)  # suites de lettres, toutes écritures (latin, arabe)

INTRO: dict[Lang, str] = {
    "fr": "Votre question est un peu générale. J'ai trouvé ces documents qui pourraient correspondre :",
    "en": "Your question is a bit general. I found these documents that might be relevant:",
    "ar": "سؤالك عام بعض الشيء. وجدت هذه الوثائق التي قد تكون ذات صلة:",
}
ASK: dict[Lang, str] = {
    "fr": "Précisez votre question (par exemple la spécialité, l'année, le semestre ou le module) pour que je puisse répondre.",
    "en": "Please make your question more specific (for example the programme, year, semester or course) so that I can answer.",
    "ar": "يرجى توضيح سؤالك (مثلاً الاختصاص أو السنة أو السداسي أو المادة) حتى أتمكن من الإجابة.",
}

REPHRASE: dict[Lang, str] = {
    "fr": "Vous pouvez aussi reformuler votre question avec plus de détails (ce que vous cherchez exactement).",
    "en": "You can also rephrase your question with more details (what exactly you are looking for).",
    "ar": "يمكنك أيضاً إعادة صياغة سؤالك بمزيد من التفاصيل (ما الذي تبحث عنه بالضبط).",
}


def short_refusal_message(language: Lang) -> str:
    """Refus d'une question courte sans document assez proche : refus habituel + invitation à reformuler."""
    from src.common.refusal import refusal_message

    return f"{refusal_message(language)}\n\n{REPHRASE.get(language, REPHRASE['fr'])}"


def is_vague(query: str) -> bool:
    """Question très courte : au plus MAX_WORDS mots (« plan d'étude » = 3 mots : plan, d, étude)."""
    return 0 < len(_WORD.findall(query)) <= MAX_WORDS


def _citation(passage: Passage) -> Citation:
    from src.generation.citations import source_url_for, title_for

    chunk = passage.chunk
    return Citation(doc_id=chunk.doc_id, title=title_for(passage), page=chunk.page,
                    source_url=source_url_for(passage), locator_kind=chunk.locator_kind, locator=chunk.locator)


def clarification_answer(language: Lang, passages: list[Passage], min_score: float | None = None) -> Answer | None:
    """Liste des documents retrouvés (un par document, dans l'ordre du reranker, score >= min_score) et demande
    de précision. None si aucun document assez proche : le refus habituel s'applique."""
    floor = MIN_SCORE if min_score is None else min_score
    citations: list[Citation] = []
    for passage in passages:
        if passage.score < floor:
            continue
        if passage.chunk.doc_id not in {c.doc_id for c in citations}:
            citations.append(_citation(passage))
        if len(citations) == MAX_DOCUMENTS:
            break
    if not citations:
        return None
    lines = [INTRO.get(language, INTRO["fr"]), ""]
    lines += [f"{i}. {c.title} [{i}]" for i, c in enumerate(citations, start=1)]
    lines += ["", ASK.get(language, ASK["fr"])]
    return Answer(answer="\n".join(lines), language=language, sources=citations, refused=True)
