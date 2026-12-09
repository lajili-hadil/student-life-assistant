"""Procédures et clubs (F04, F05, F07) : GET /api/procedures et GET /api/clubs.

Les contenus viennent de M4 (CORPUS_DIR/content/*.json), déjà validés par l'école selon M4 : l'API les sert
tels quels, sans rien inventer. Chaque étape et chaque club gardent leur source (document et page), avec le
titre du manifest, pour que l'interface puisse citer et ouvrir le document quand il est public.

Le contenu est rédigé en français (`content_language`). Les noms des responsables de clubs ne sont pas
exposés : ils viennent d'une source non publique (DOC008) et ce sont des données personnelles ; les
événements sont tous historiques (`upcoming: false`) et gardent leur avertissement.
"""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path

from fastapi import APIRouter

from src.ingestion.loader import load_manifest

logger = logging.getLogger(__name__)
router = APIRouter()

CONTENT_LANGUAGE = "fr"


def _root() -> Path | None:
    corpus = os.getenv("CORPUS_DIR")
    return Path(corpus).resolve() if corpus else None


def _read(name: str) -> list[dict]:
    """Liste JSON de CORPUS_DIR/content/<name> ; vide (et journalisé) si absente ou illisible."""
    root = _root()
    if root is None:
        return []
    try:
        data = json.loads((root / "content" / name).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        logger.warning("contenu illisible : %s", name)
        return []
    return [item for item in data if isinstance(item, dict)] if isinstance(data, list) else []


def _titles() -> dict[str, str]:
    root = _root()
    if root is None:
        return {}
    try:
        return {doc_id: str(entry.get("title") or doc_id) for doc_id, entry in load_manifest(root).items()}
    except (OSError, ValueError, KeyError, TypeError):
        return {}


def _source(raw: object, titles: dict[str, str]) -> dict | None:
    if not isinstance(raw, dict) or not raw.get("doc_id"):
        return None
    doc_id = str(raw["doc_id"])
    page = raw.get("page")
    return {"doc_id": doc_id, "page": page if isinstance(page, int) else None, "title": titles.get(doc_id, doc_id)}


def _texts(raw: object) -> list[str]:
    return [str(x) for x in raw] if isinstance(raw, list) else []


def procedures() -> list[dict]:
    titles = _titles()
    out = []
    for p in _read("procedures.json"):
        steps = sorted((s for s in p.get("steps", []) if isinstance(s, dict)), key=lambda s: s.get("order", 0))
        contact = p.get("contact") if isinstance(p.get("contact"), dict) else {}
        out.append({
            "id": str(p.get("procedure_id", "")),
            "title": str(p.get("title", "")),
            "scope": str(p.get("scope", "")),
            "pieces": _texts(p.get("pieces")),
            "steps": [{"order": s.get("order"), "action": str(s.get("action", "")),
                       "source": _source(s.get("source"), titles)} for s in steps],
            "contact": {"service": contact.get("service"), "email": contact.get("email"),
                        "note": contact.get("status")},
            "unknown": _texts(p.get("unknown")),
            "sources": [s for s in (_source(x, titles) for x in p.get("sources", [])) if s],
        })
    return out


def clubs() -> dict:
    titles = _titles()
    club_list = [{
        "id": str(c.get("club_id", "")),
        "name": str(c.get("name", "")),
        "period": c.get("period"),
        "source": _source(c.get("source"), titles),
    } for c in _read("clubs.json") if c.get("approved_in_source", True)]
    events = [{
        "id": str(e.get("event_id", "")),
        "title": str(e.get("title", "")),
        "date_as_printed": e.get("date_as_printed"),
        "upcoming": e.get("upcoming") is True,
        "warning": e.get("warning"),
        "source": _source(e.get("source"), titles),
    } for e in _read("evenements_historique.json")]
    return {"clubs": club_list, "events": events}


@router.get("/api/procedures")
def list_procedures() -> dict:
    return {"content_language": CONTENT_LANGUAGE, "procedures": procedures()}


@router.get("/api/clubs")
def list_clubs() -> dict:
    return {"content_language": CONTENT_LANGUAGE, **clubs()}
