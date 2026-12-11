"""API FastAPI (M5). Lancer : uvicorn src.api.main:app --env-file .env"""

from __future__ import annotations

import asyncio
import logging
import os
import threading
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import FastAPI, HTTPException, Request, Response
from pydantic import BaseModel, Field, StringConstraints, field_validator

from src.api.content import router as content_router
from src.api.documents import router as documents_router
from src.api.feedback import FeedbackStore
from src.api.feedback import router as feedback_router
from src.api.frontend import docs_kwargs, mount_frontend
from src.api.language import resolve_language, warm_up_detector
from src.api.runtime import NotReadyError, PipelineRuntime
from src.common.schemas import Answer, Lang, Turn
from src.pipeline import build_pipeline

MAX_QUESTION_CHARS = 1000
MAX_HISTORY_TURNS = 10
MAX_TURN_CHARS = 4000
DEFAULT_TIMEOUT_S = 60.0

logger = logging.getLogger(__name__)


def setup_logging() -> None:
    """uvicorn ne configure que ses propres logs : on affiche aussi ceux de `src`."""
    root = logging.getLogger("src")
    root.setLevel(logging.INFO)
    if not root.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s"))
        root.addHandler(handler)


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_logging()
    timeout_s = float(os.getenv("API_TIMEOUT_S") or DEFAULT_TIMEOUT_S)
    if not timeout_s > 0:
        raise RuntimeError("API_TIMEOUT_S doit être un nombre positif")
    # API_DEBUG_TIMINGS=1 : durées des étages dans l'en-tête Server-Timing de /api/chat (mesure de latence)
    app.state.debug_timings = os.getenv("API_DEBUG_TIMINGS", "").strip() == "1"
    # RETRIEVER=dense pour la vraie recherche (voir .env.example)
    app.state.runtime = PipelineRuntime(build_pipeline, timeout_s)
    # en tâche de fond : ni /health ni /ready n'attendent le détecteur de langue
    threading.Thread(target=warm_up_detector, daemon=True).start()
    app.state.feedback_store = FeedbackStore.from_env()
    if app.state.feedback_store.url:  # en tâche de fond : /health ne dépend pas de la base
        threading.Thread(target=app.state.feedback_store.try_init, daemon=True).start()
    else:
        logger.warning("DATABASE_URL absente : /api/feedback répondra 503")
    try:
        yield
    finally:
        app.state.runtime.close()


app = FastAPI(title="Academic and Student-Life Assistant", lifespan=lifespan, **docs_kwargs())  # DEMO_MODE=1 : sans /docs
app.include_router(feedback_router)
app.include_router(documents_router)
app.include_router(content_router)


class ChatRequest(BaseModel):
    question: Annotated[
        str,
        StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_QUESTION_CHARS),
    ]
    language: Lang | None = None  # absente ou null : détectée (src/api/language.py)
    history: list[Turn] = Field(default_factory=list, max_length=MAX_HISTORY_TURNS)

    @field_validator("history")
    @classmethod
    def limit_turn_size(cls, history: list[Turn]) -> list[Turn]:
        if any(len(turn.content) > MAX_TURN_CHARS for turn in history):
            raise ValueError(f"un tour d'historique dépasse {MAX_TURN_CHARS} caractères")
        return history


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}


@app.get("/ready")
async def ready(request: Request) -> dict:
    if not request.app.state.runtime.ready:
        raise HTTPException(503, "pipeline indisponible")
    return {"status": "ready"}


@app.post("/api/chat", response_model=Answer)
async def chat(req: ChatRequest, request: Request, response: Response) -> Answer:
    timings: dict[str, float] | None = {} if request.app.state.debug_timings else None
    try:
        # hors de la boucle d'événements : le premier appel peut attendre le chargement de lingua
        language, source = await asyncio.to_thread(
            resolve_language, req.question, req.history, req.language
        )
        logger.info("language=%s source=%s", language, source)
        answer = await request.app.state.runtime.answer(
            req.question, language, req.history, timings=timings
        )
        if answer.language != language:
            logger.warning("language_llm=%s language_resolved=%s", answer.language, language)
            answer = answer.model_copy(update={"language": language})
        if timings:  # étages exécutés : generate absent si la question est refusée
            response.headers["Server-Timing"] = ", ".join(
                f"{stage};dur={ms:.1f}" for stage, ms in timings.items()
            )
        return answer
    except NotReadyError:
        raise HTTPException(503, "pipeline indisponible") from None
    # Python 3.10 : asyncio.wait_for lève asyncio.TimeoutError, distincte de TimeoutError (alias dès 3.11)
    except (TimeoutError, asyncio.TimeoutError):  # noqa: UP041
        logger.warning("délai dépassé")
        raise HTTPException(504, "délai de réponse dépassé") from None
    except Exception:
        logger.exception("erreur du pipeline")
        raise HTTPException(500, "erreur interne") from None


mount_frontend(app)  # en dernier : les routes ci-dessus passent avant l'interface React (src/api/frontend.py)
