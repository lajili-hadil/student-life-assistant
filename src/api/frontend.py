"""Interface React : l'API sert frontend/dist (construit par `npm run build`) sur `/`.

Le montage est le dernier de l'application : /api/*, /health, /ready et /docs (hors DEMO_MODE) sont des routes
et passent avant. Les pages du front (/conversation…) reçoivent index.html ; un chemin d'API ou un fichier
manquant reste un 404, jamais une page HTML. FRONTEND_DIST remplace le dossier par défaut (frontend/dist).
DEMO_MODE=1 retire /docs, /redoc et /openapi.json : démo exposée par un tunnel public.
"""

from __future__ import annotations

import logging
import os
from pathlib import Path, PurePosixPath

from fastapi import FastAPI
from starlette.exceptions import HTTPException
from starlette.staticfiles import StaticFiles

logger = logging.getLogger(__name__)

DEFAULT_DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"
API_PATHS = {"api", "health", "ready", "docs", "redoc"}  # première composante d'un chemin qui n'est pas une page
HASHED_ASSETS = "public, max-age=31536000, immutable"  # Vite met un hash dans le nom des fichiers de assets/


def demo_mode() -> bool:
    return os.getenv("DEMO_MODE", "").strip().lower() in ("1", "true", "yes", "on")


def docs_kwargs() -> dict:
    """Arguments de FastAPI(...) : sans documentation interactive ni schéma OpenAPI en DEMO_MODE."""
    return {"docs_url": None, "redoc_url": None, "openapi_url": None} if demo_mode() else {}


def is_front_route(path: str) -> bool:
    """`path` (sans « / » initial) est une page du front : ni API, ni fichier (pas d'extension)."""
    pure = PurePosixPath(path)
    return pure.suffix == "" and (pure.parts[:1] or ("",))[0] not in API_PATHS


class FrontendFiles(StaticFiles):
    """StaticFiles avec repli sur index.html ; index.html est revalidé à chaque visite, assets/ est mis en cache."""

    async def get_response(self, path, scope):
        url_path = path.replace("\\", "/")  # Starlette donne os.sep : « \ » sous Windows
        try:
            response = await super().get_response(path, scope)
        except HTTPException as error:
            if error.status_code != 404 or not is_front_route(url_path):
                raise
            response = await super().get_response("index.html", scope)
        response.headers["Cache-Control"] = HASHED_ASSETS if url_path.startswith("assets/") else "no-cache"
        return response


def mount_frontend(app: FastAPI, dist: Path | None = None) -> bool:
    """Monte `dist` sur `/` s'il contient index.html ; sinon l'API tourne seule. Après toutes les routes."""
    dist = dist or Path(os.getenv("FRONTEND_DIST") or DEFAULT_DIST)
    if not (dist / "index.html").is_file():
        logger.info("interface React absente (%s) : API seule, voir npm run build dans frontend/", dist)
        return False
    app.mount("/", FrontendFiles(directory=dist, html=True), name="frontend")
    return True
