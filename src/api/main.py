"""API FastAPI (M5). Lancer : uvicorn src.api.main:app --reload"""

from __future__ import annotations

from fastapi import FastAPI
from pydantic import BaseModel

from src.common.schemas import Answer, Lang, Turn
from src.pipeline import build_demo_pipeline

app = FastAPI(title="Academic and Student-Life Assistant")
pipeline = build_demo_pipeline()  # à remplacer par le vrai pipeline quand les étages sont prêts


class ChatRequest(BaseModel):
    question: str
    language: Lang
    history: list[Turn] = []


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/api/chat", response_model=Answer)
def chat(req: ChatRequest) -> Answer:
    return pipeline.answer(req.question, req.language, req.history)
