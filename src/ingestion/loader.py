"""Chargement du corpus fourni par le membre 4.

Deux dispositions sont acceptées :
- pack initial : `<dir>/corpus/manifest.json`, `<dir>/corpus/pages.jsonl`, `<dir>/qa/...` ;
- dépôt (PR M4) : `data/corpus/...` avec en plus `corpus_snapshot.json`, qui définit des
  snapshots nommés (`core` = DOC002/DOC003, `review` = corpus étendu) et leur `corpus_id`.

Sélection des sources, par ordre de priorité :
1. `source_ids` explicites ;
2. `snapshot` (« core », « review ») défini dans corpus_snapshot.json ;
3. par défaut : les sources `index_default: true` du manifest.
Les pages marquées `content_usable: false` ne sont jamais indexées.
Ne pas utiliser `include_archived=True` pour construire un corpus de production :
il réintroduit les variantes et doublons (voir docs/membre4/PASSATION_MEMBRE4.md).
"""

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


@dataclass
class Corpus:
    pages: list[Page]
    corpus_id: str | None
    source_ids: list[str]


def load_manifest(pack_dir: str | Path) -> dict[str, dict]:
    """Retourne le manifest indexé par source_id."""
    path = Path(pack_dir) / "corpus" / "manifest.json"
    entries = json.loads(path.read_text(encoding="utf-8"))
    return {e["source_id"]: e for e in entries}


def load_snapshots(pack_dir: str | Path) -> dict[str, dict]:
    """Snapshots nommés : {"core": {"corpus_id": ..., "sources": [...]}, ...}. Vide si absent."""
    path = Path(pack_dir) / "corpus" / "corpus_snapshot.json"
    if not path.exists():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    out = {}
    for key, value in data.items():
        if key.endswith("_corpus_id"):
            name = key[: -len("_corpus_id")]
            sources = [s["doc_id"] if isinstance(s, dict) else s for s in data.get(f"{name}_sources", [])]
            out[name] = {"corpus_id": value, "sources": sources}
    return out


def snapshot_for(pack_dir: str | Path, corpus_ids: set[str]) -> str | None:
    """Nom du snapshot dont le corpus_id figure dans `corpus_ids` (ex. questions DEV → core)."""
    for name, snap in load_snapshots(pack_dir).items():
        if snap["corpus_id"] in corpus_ids:
            return name
    return None


def _meta(rec: dict, src: dict) -> dict:
    return {
        "version": rec.get("version") or src.get("version"),
        "family": rec.get("family") or src.get("family"),
        "title": src.get("title"),
        "source_url": rec.get("source_url") or src.get("source_url"),
        "file": rec.get("file") or src.get("file"),
        "verification_status": rec.get("verification_status") or src.get("status"),
        "warning": rec.get("warning") or src.get("warning"),
        "locator_kind": rec.get("locator_kind"),
        "locator": rec.get("source_locator"),
    }


def load_corpus(pack_dir: str | Path, snapshot: str | None = None,
                source_ids: list[str] | None = None, include_archived: bool = False) -> Corpus:
    pack_dir = Path(pack_dir)
    manifest = load_manifest(pack_dir)
    corpus_id = None
    if source_ids:
        wanted = set(source_ids)
    elif snapshot:
        snapshots = load_snapshots(pack_dir)
        if snapshot not in snapshots:
            raise ValueError(f"snapshot inconnu : {snapshot!r} (disponibles : {sorted(snapshots)})")
        wanted = set(snapshots[snapshot]["sources"])
        corpus_id = snapshots[snapshot]["corpus_id"]
    else:
        wanted = None

    pages: list[Page] = []
    with open(pack_dir / "corpus" / "pages.jsonl", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            rec = json.loads(line)
            sid = rec["source_id"]
            src = manifest.get(sid, {})
            if wanted is not None:
                if sid not in wanted:
                    continue
            elif not include_archived and not src.get("index_default", True):
                continue
            if rec.get("content_usable") is False or not rec.get("text", "").strip():
                continue
            pages.append(Page(sid, int(rec["page"]), rec["text"], rec.get("language", "fr"),
                              _meta(rec, src)))
    if wanted is not None:
        missing = wanted - {p.source_id for p in pages}
        if missing and source_ids:
            raise ValueError(f"sources introuvables ou sans contenu exploitable : {sorted(missing)}")
    return Corpus(pages, corpus_id, sorted({p.source_id for p in pages}))


def load_pages(pack_dir: str | Path, include_archived: bool = False,
               snapshot: str | None = None, source_ids: list[str] | None = None) -> list[Page]:
    """Raccourci : pages seules (voir load_corpus)."""
    return load_corpus(pack_dir, snapshot, source_ids, include_archived).pages


def normalize_question(q: dict) -> dict:
    """Format commun aux deux versions des questions.

    v1 (pack initial) : id, source_id, page. v2 (PR M4) : qid, gold_pages [{doc_id, page}].
    Sortie : id, question, language, answerable, gold_pages, corpus_id (si présent).
    """
    gold = q.get("gold_pages")
    if gold is None:
        gold = [{"doc_id": q["source_id"], "page": int(q["page"])}] if q.get("answerable") else []
    return {
        "id": q.get("qid") or q["id"],
        "question": q["question"],
        "language": q["language"],
        "answerable": bool(q.get("answerable")),
        "gold_pages": [{"doc_id": g.get("doc_id") or g.get("source_id"), "page": int(g["page"])}
                       for g in gold],
        "corpus_id": q.get("corpus_id"),
    }


def load_questions(path: str | Path) -> list[dict]:
    with open(path, encoding="utf-8-sig") as f:
        return [normalize_question(json.loads(line)) for line in f if line.strip()]


def default_dev_questions_path(pack_dir: str | Path) -> Path:
    pack_dir = Path(pack_dir)
    for candidate in (pack_dir / "evaluation" / "dev" / "questions_dev.jsonl",
                      pack_dir / "qa" / "questions_reponses_dev.jsonl"):
        if candidate.exists():
            return candidate
    raise FileNotFoundError(f"aucun fichier de questions DEV dans {pack_dir}")


def load_dev_questions(pack_dir: str | Path) -> list[dict]:
    return load_questions(default_dev_questions_path(pack_dir))
