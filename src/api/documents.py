"""Documents sources : GET /api/documents (liste) et GET /api/documents/{doc_id} (fichier).

Un fichier n'est servi que s'il figure dans le manifest du corpus (CORPUS_DIR/corpus/manifest.json)
ET dans la sélection du retriever : snapshot CORPUS_SNAPSHOT (défaut review) ou, si la variable est
vide, les sources `index_default`. Le `doc_id` demandé n'est qu'une clé de recherche : aucun chemin
n'est construit à partir de l'entrée, seul le champ `file` du manifest est utilisé, puis vérifié.

DOCUMENTS_PUBLIC_ONLY (défaut 1) : seules les sources publiques (`access_scope: public_site`) sont
servies. Les autres sont « fournies pour le projet local, redistribution non autorisée » : à servir
(DOCUMENTS_PUBLIC_ONLY=0) seulement en local et après accord de M4.
"""

from __future__ import annotations

import logging
import os
from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from src.ingestion.loader import load_manifest, load_snapshots

logger = logging.getLogger(__name__)
router = APIRouter()

PUBLIC_SCOPE = "public_site"
MEDIA_TYPES = {
    "pdf": "application/pdf",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "png": "image/png",
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "txt": "text/plain; charset=utf-8",
}


def _extension(path: Path) -> str:
    return path.suffix.lstrip(".").lower()


def servable_documents() -> dict[str, Path]:
    """{doc_id: chemin} des documents servables. Vide sans CORPUS_DIR ou avec un manifest illisible."""
    from src.retrieval.service import DEFAULT_SNAPSHOT

    corpus = os.getenv("CORPUS_DIR")
    if not corpus:
        return {}
    root = Path(corpus).resolve()
    snapshot = os.getenv("CORPUS_SNAPSHOT", DEFAULT_SNAPSHOT) or None
    try:
        manifest = load_manifest(root)
        if snapshot:
            selected = set(load_snapshots(root).get(snapshot, {}).get("sources", []))
        else:
            selected = {doc_id for doc_id, entry in manifest.items() if entry.get("index_default")}
    except (OSError, ValueError, KeyError, TypeError):
        logger.warning("manifest du corpus illisible : aucun document servi")
        return {}
    public_only = os.getenv("DOCUMENTS_PUBLIC_ONLY", "1").strip().lower() not in ("0", "false", "no", "off")
    documents = {}
    for doc_id in selected & manifest.keys():
        entry = manifest[doc_id]
        if public_only and entry.get("access_scope") != PUBLIC_SCOPE:
            continue
        path = (root / str(entry.get("file", ""))).resolve()
        if path.is_relative_to(root) and path.is_file() and _extension(path) in MEDIA_TYPES:
            documents[doc_id] = path
    return documents


@router.get("/api/documents")
def list_documents() -> dict:
    return {"documents": sorted(servable_documents())}


@router.get("/api/documents/{doc_id}")
def get_document(doc_id: str) -> FileResponse:
    path = servable_documents().get(doc_id)
    if path is None:  # même réponse pour tous les refus : inconnu, exclu, absent, traversée
        raise HTTPException(404, "document introuvable")
    return FileResponse(path, media_type=MEDIA_TYPES[_extension(path)], filename=path.name,
                        content_disposition_type="inline",
                        headers={"X-Content-Type-Options": "nosniff"})
