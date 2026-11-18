"""Chargement du corpus fourni par le membre 4 (manifest.json + pages.jsonl)."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Page:
    source_id: str
    page: int
    text: str
    language: str = "fr"
    meta: dict = field(default_factory=dict)


def load_manifest(pack_dir: str | Path) -> dict[str, dict]:
    """Retourne le manifest indexé par source_id."""
    path = Path(pack_dir) / "corpus" / "manifest.json"
    entries = json.loads(path.read_text(encoding="utf-8"))
    return {e["source_id"]: e for e in entries}


def load_pages(pack_dir: str | Path, include_archived: bool = False) -> list[Page]:
    """Charge les pages extraites.

    Par défaut, seules les sources marquées `index_default: true` dans le manifest
    sont gardées (DOC001 est une variante archivée de DOC002 : pas de doublon).
    """
    pack_dir = Path(pack_dir)
    manifest = load_manifest(pack_dir)
    pages: list[Page] = []
    with open(pack_dir / "corpus" / "pages.jsonl", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            rec = json.loads(line)
            src = manifest.get(rec["source_id"], {})
            if not include_archived and not src.get("index_default", True):
                continue
            meta = {
                "version": rec.get("version") or src.get("version"),
                "family": rec.get("family") or src.get("family"),
                "source_url": rec.get("source_url") or src.get("source_url"),
                "file": rec.get("file") or src.get("file"),
                "verification_status": rec.get("verification_status") or src.get("status"),
                "warning": rec.get("warning") or src.get("warning"),
            }
            pages.append(Page(rec["source_id"], int(rec["page"]), rec["text"],
                              rec.get("language", "fr"), meta))
    return pages


def load_dev_questions(pack_dir: str | Path) -> list[dict]:
    path = Path(pack_dir) / "qa" / "questions_reponses_dev.jsonl"
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]
