"""Logique de l'interface de chat (M5), sans Gradio : appel de l'API, historique, affichage.

L'interface parle à l'API par HTTP et n'importe pas le pipeline.
"""

from __future__ import annotations

import html
import logging
import os
import re
from collections.abc import Callable, Collection, Sequence
from urllib.parse import quote

import httpx

from src.app.i18n import t
from src.common.schemas import Answer, Citation, Lang, Turn

logger = logging.getLogger(__name__)

DEFAULT_API_URL = "http://127.0.0.1:8000"  # 127.0.0.1 : l'erreur « API injoignable » est plus rapide sous Windows
# Limites de l'API (src/api/main.py), recopiées pour ne pas importer le pipeline.
MAX_QUESTION_CHARS = 1000
MAX_HISTORY_TURNS = 10  # des messages (5 échanges), pas des paires
MAX_TURN_CHARS = 4000
# Au-dessus d'API_TIMEOUT_S (60 s par défaut) : on reçoit le 504 de l'API avant d'abandonner.
REQUEST_TIMEOUT_S = 90.0
FEEDBACK_TIMEOUT_S = 10.0
DOCUMENTS_TIMEOUT_S = 3.0

REFUSAL_STYLE = ("border-inline-start:4px solid #d97706;background:#fef3c7;color:#78350f;"
                 "padding:.5rem .75rem;border-radius:6px")
ERROR_STYLE = ("border-inline-start:4px solid #dc2626;background:#fee2e2;color:#7f1d1d;"
               "padding:.5rem .75rem;border-radius:6px")


class ApiError(Exception):
    """Échec d'un appel à l'API ; `kind` est le suffixe d'une clé `err_<kind>` de i18n."""

    def __init__(self, kind: str):
        super().__init__(kind)
        self.kind = kind


def api_url() -> str:
    return (os.getenv("API_URL") or DEFAULT_API_URL).rstrip("/")


def public_api_url() -> str:
    """Adresse de l'API vue par le navigateur, pour les liens : API_PUBLIC_URL, sinon API_URL.
    Dans Docker ou derrière un tunnel, l'adresse utilisée par l'interface (API_URL) n'est pas
    forcément joignable depuis le navigateur."""
    return (os.getenv("API_PUBLIC_URL") or api_url()).rstrip("/")


def document_url(doc_id: str) -> str:
    return f"{public_api_url()}/api/documents/{quote(doc_id, safe='')}"


def fetch_servable_documents(client: httpx.Client | None = None,
                             base_url: str | None = None) -> frozenset[str] | None:
    """doc_id que l'API peut servir (GET /api/documents) ; None si la liste n'a pas pu être lue."""
    try:
        url = f"{base_url or api_url()}/api/documents"
        response = client.get(url) if client else httpx.get(url, timeout=DOCUMENTS_TIMEOUT_S)
        if response.is_success:
            return frozenset(str(doc_id) for doc_id in response.json()["documents"])
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        pass
    return None


class DocumentLinks:
    """doc_id servables par l'API, lus à la demande. Tant que la lecture échoue (API pas encore
    démarrée, ancienne version), elle est retentée à chaque réponse affichée ; ensuite, gardée."""

    def __init__(self, fetch: Callable[[], frozenset[str] | None] = fetch_servable_documents):
        self._fetch = fetch
        self._ids: frozenset[str] | None = None

    def ids(self) -> frozenset[str]:
        if self._ids is None:
            self._ids = self._fetch()
        return self._ids or frozenset()


def error_kind(status_code: int, detail: object = None) -> str:
    """Type d'erreur affiché à l'utilisateur pour une réponse HTTP non 200."""
    if status_code == 503:
        return "loading"
    if status_code == 504:
        return "timeout"
    if status_code == 422:
        too_long = isinstance(detail, list) and any(
            isinstance(e, dict) and e.get("type") == "string_too_long"
            and "question" in e.get("loc", ())
            for e in detail
        )
        return "too_long" if too_long else "invalid"
    return "server"


def build_history(turns: Sequence[Turn]) -> list[Turn]:
    """Les 10 derniers messages au plus, chacun tronqué : limites de validation de l'API."""
    return [Turn(role=turn.role, content=turn.content[:MAX_TURN_CHARS])
            for turn in turns[-MAX_HISTORY_TURNS:]]


def add_exchange(turns: Sequence[Turn], question: str, answer: str) -> list[Turn]:
    """Ajoute un échange au texte brut de la conversation (jamais l'affichage : sources, HTML)."""
    new = [Turn(role="user", content=question), Turn(role="assistant", content=answer)]
    return build_history([*turns, *new])


def _post(path: str, payload: dict, timeout: float, client: httpx.Client | None = None,
          base_url: str | None = None) -> httpx.Response:
    url = f"{base_url or api_url()}{path}"
    if client is not None:
        return client.post(url, json=payload)
    with httpx.Client(timeout=timeout) as own_client:
        return own_client.post(url, json=payload)


def ask(question: str, language: Lang, history: Sequence[Turn],
        client: httpx.Client | None = None, base_url: str | None = None) -> Answer:
    """POST /api/chat. Ne lève que ApiError (le type d'erreur est dans `kind`)."""
    payload = {"question": question, "language": language,
               "history": [turn.model_dump() for turn in build_history(history)]}
    try:
        response = _post("/api/chat", payload, REQUEST_TIMEOUT_S, client, base_url)
    except httpx.TimeoutException:
        raise ApiError("timeout") from None
    except httpx.TransportError:
        raise ApiError("unreachable") from None
    if response.status_code != 200:
        try:
            body = response.json()
        except ValueError:
            body = None
        detail = body.get("detail") if isinstance(body, dict) else None
        raise ApiError(error_kind(response.status_code, detail))
    try:
        return Answer.model_validate(response.json())
    except ValueError:  # JSON illisible ou hors contrat
        raise ApiError("bad_response") from None


def direction(language: str) -> str:
    return "rtl" if language == "ar" else "ltr"


def wrap(content: str, language: Lang) -> str:
    """dir="rtl" sur un message arabe. La direction vient de la langue du message, pas de son
    premier caractère : une réponse arabe peut commencer par « DOC002 » ou contenir du français."""
    if direction(language) == "ltr":
        return content
    return f'<div dir="rtl">\n\n{content}\n\n</div>'


def _box(text: str, language: Lang, icon: str, style: str) -> str:
    escaped = html.escape(text, quote=False)  # texte d'élément : les apostrophes restent lisibles
    return f'<div dir="{direction(language)}" style="{style}">{icon} {escaped}</div>'


def _md_escape(text: object) -> str:
    return re.sub(r"([\\`*_\[\]<>])", r"\\\1", str(text))


def _safe_url(url: str) -> str | None:
    """Lien seulement pour http(s) ; les caractères qui cassent un lien Markdown sont encodés."""
    url = (url or "").strip()
    if not re.match(r"https?://", url, re.IGNORECASE):
        return None
    for char, code in ((" ", "%20"), ("(", "%28"), (")", "%29"), ("<", "%3C"), (">", "%3E")):
        url = url.replace(char, code)
    return url


def locator_label(source: Citation, language: Lang) -> str:
    """Emplacement dans le document. Pour un classeur Excel, `page` n'est que l'ordinal de
    feuille : on affiche la feuille et la plage, jamais une « page »."""
    loc = source.locator or {}
    kind = source.locator_kind
    if kind in (None, "pdf_page"):
        return f"{t(language, 'page')} {_md_escape(loc.get('page', source.page))}"
    if kind == "xlsx_sheet_ordinal":
        parts = [f"{t(language, 'sheet')} {_md_escape(loc['sheet'])}"] if loc.get("sheet") else []
        if loc.get("range"):
            parts.append(_md_escape(loc["range"]))
        return " · ".join(parts)
    if kind == "web_text_snapshot":
        label = t(language, "web")
        return f"{label} ({_md_escape(loc['captured_on'])})" if loc.get("captured_on") else label
    if kind == "image":
        label = t(language, "image")
        return f"{label} {_md_escape(loc['image'])}" if loc.get("image") else label
    return ""  # type inconnu : on n'invente pas de page


def format_sources(sources: Sequence[Citation], language: Lang,
                   servable: Collection[str] = ()) -> str:
    """Liste Markdown : titre et emplacement. Lien vers source_url si c'est une URL http, sinon
    vers /api/documents/{doc_id} quand l'API sert ce document (`servable`) ; sinon pas de lien."""
    lines, seen = [], set()
    for source in sources:
        key = (source.doc_id, source.locator_kind, repr(source.locator), source.page)
        if key in seen:
            continue
        seen.add(key)
        title = _md_escape(source.title or source.doc_id)
        url = _safe_url(source.source_url) or (
            document_url(source.doc_id) if source.doc_id in servable else None)
        line = f"- [{title}]({url})" if url else f"- {title}"
        label = locator_label(source, language)
        lines.append(f"{line} — {label}" if label else line)
    return f"**{t(language, 'sources')}**\n\n" + "\n".join(lines) if lines else ""


def render_answer(answer: Answer, servable: Collection[str] = ()) -> str:
    """Réponse avec ses sources ; un refus a un style distinct et n'a pas de sources."""
    if answer.refused:
        return _box(answer.answer, answer.language, "⚠️", REFUSAL_STYLE)
    sources = format_sources(answer.sources, answer.language, servable)
    return wrap(f"{answer.answer}\n\n{sources}" if sources else answer.answer, answer.language)


def render_error(kind: str, language: Lang) -> str:
    return _box(t(language, f"err_{kind}"), language, "❌", ERROR_STYLE)


def feedback_record(question: str, answer: Answer) -> dict:
    """Contenu du futur POST /api/feedback (étape 3), sans la note."""
    return {"question": question, "language": answer.language, "answer": answer.answer,
            "sources": [source.doc_id for source in answer.sources], "refused": answer.refused}


def rating_from(liked: object) -> int | None:
    """+1 pour 👍, -1 pour 👎, None pour tout autre événement."""
    if isinstance(liked, bool):
        return 1 if liked else -1
    return None


def send_feedback(record: dict, rating: int, client: httpx.Client | None = None,
                  base_url: str | None = None) -> bool:
    """POST /api/feedback. True seulement si l'API a enregistré le feedback (201).

    Un échec est journalisé sans aucun texte et n'interrompt pas la conversation.
    """
    try:
        response = _post("/api/feedback", {**record, "rating": rating}, FEEDBACK_TIMEOUT_S,
                         client, base_url)
    except httpx.HTTPError:
        logger.warning("feedback non envoyé : API injoignable")
        return False
    if not response.is_success:
        logger.warning("feedback refusé par l'API : HTTP %d", response.status_code)
        return False
    logger.info("feedback enregistré rating=%+d language=%s refused=%s",
                rating, record["language"], record["refused"])
    return True
