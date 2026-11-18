"""Préparation des données pour le fine-tuning contrastif des embeddings.

Entrée : paires au format du membre 4 (JSONL), une par ligne :
    {"id", "question", "language", "source_id", "page", "evidence", "intent_group", "origin"}

Étapes :
1. retrouver le chunk positif à partir de source_id + page + evidence ;
2. séparer train / validation PAR intent_group (les traductions d'une même question
   restent du même côté) ;
3. extraire des négatifs difficiles avec le modèle de base, en écartant les faux négatifs :
   chunks de la même page et quasi-doublons du positif (ex. procédure stage d'été vs PFE,
   qui ont presque le même texte : ce ne sont pas de vraies erreurs).
"""

from __future__ import annotations

import json
import random
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

from src.common.schemas import Chunk
from src.retrieval.bm25 import tokenize


@dataclass
class Example:
    id: str
    question: str
    language: str
    group: str
    positive: Chunk
    negatives: list[Chunk] = field(default_factory=list)
    source_id: str = ""
    page: int = 0


def load_pairs(path: str | Path) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def _norm(text: str) -> str:
    text = unicodedata.normalize("NFKD", text.lower())
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = re.sub(r"[.…·]{2,}|…", " ", text)
    text = text.replace("’", "'")
    return re.sub(r"\s+", " ", text).strip()


def jaccard(a: str, b: str) -> float:
    ta, tb = set(tokenize(a)), set(tokenize(b))
    return len(ta & tb) / len(ta | tb) if ta and tb else 0.0


def match_positive(pair: dict, chunks: list[Chunk]) -> Chunk | None:
    """Chunk de la bonne page qui contient l'evidence ; sinon celui qui la recouvre le plus."""
    page_chunks = [c for c in chunks if c.doc_id == pair["source_id"] and c.page == int(pair["page"])]
    if not page_chunks:
        return None
    evidence = _norm(pair.get("evidence") or "")
    if evidence:
        for c in page_chunks:
            if evidence in _norm(c.text):
                return c
        ev_tokens = set(tokenize(evidence))
        return max(page_chunks, key=lambda c: len(ev_tokens & set(tokenize(c.text))))
    return page_chunks[0]


def build_examples(pairs: list[dict], chunks: list[Chunk]) -> tuple[list[Example], list[str]]:
    """Retourne les exemples et la liste des paires ignorées (avec la raison)."""
    examples, skipped = [], []
    for p in pairs:
        if p.get("answerable") is False:
            skipped.append(f"{p.get('id')}: question sans réponse (inutile pour le contrastif)")
            continue
        pos = match_positive(p, chunks)
        if pos is None:
            skipped.append(f"{p.get('id')}: page {p.get('source_id')} p{p.get('page')} absente de l'index")
            continue
        examples.append(Example(
            id=p["id"], question=p["question"], language=p.get("language", "fr"),
            group=p.get("intent_group") or p["id"], positive=pos,
            source_id=pos.doc_id, page=pos.page,
        ))
    return examples, skipped


def group_split(examples: list[Example], val_ratio: float = 0.2,
                seed: int = 42) -> tuple[list[Example], list[Example]]:
    groups = sorted({e.group for e in examples})
    random.Random(seed).shuffle(groups)
    n_val = max(1, round(len(groups) * val_ratio)) if len(groups) > 1 else 0
    val_groups = set(groups[:n_val])
    train = [e for e in examples if e.group not in val_groups]
    val = [e for e in examples if e.group in val_groups]
    return train, val


def is_false_negative(candidate: Chunk, positive: Chunk, dup_threshold: float) -> bool:
    if candidate.chunk_id == positive.chunk_id:
        return True
    if (candidate.doc_id, candidate.page) == (positive.doc_id, positive.page):
        return True
    return jaccard(candidate.text, positive.text) >= dup_threshold


def mine_hard_negatives(examples: list[Example], retriever, n: int = 1, top_k: int = 10,
                        dup_threshold: float = 0.5, seed: int = 42) -> dict[str, int]:
    """Remplit `negatives` avec les chunks les mieux classés qui ne sont pas de faux négatifs.

    `retriever` : objet avec retrieve(query, language, k). Complète au hasard si besoin.
    Retourne des statistiques (négatifs difficiles / aléatoires / écartés comme doublons).
    """
    rng = random.Random(seed)
    stats = {"hard": 0, "random": 0, "rejected_duplicates": 0}
    all_chunks = retriever.chunks
    for ex in examples:
        ex.negatives = []
        for p in retriever.retrieve(ex.question, ex.language, top_k):
            if len(ex.negatives) >= n:
                break
            if is_false_negative(p.chunk, ex.positive, dup_threshold):
                if p.chunk.chunk_id != ex.positive.chunk_id:
                    stats["rejected_duplicates"] += 1
                continue
            ex.negatives.append(p.chunk)
            stats["hard"] += 1
        pool = [c for c in all_chunks if not is_false_negative(c, ex.positive, dup_threshold)
                and c not in ex.negatives]
        while len(ex.negatives) < n and pool:
            ex.negatives.append(pool.pop(rng.randrange(len(pool))))
            stats["random"] += 1
    return stats


def as_eval_questions(examples: list[Example]) -> list[dict]:
    """Format attendu par src.evaluation.retrieval_eval.evaluate."""
    return [{"id": e.id, "question": e.question, "language": e.language, "answerable": True,
             "source_id": e.source_id, "page": e.page} for e in examples]


def smoke_pairs(chunks: list[Chunk]) -> list[dict]:
    """Paires factices construites à partir des chunks, UNIQUEMENT pour tester que le script
    tourne. Ne jamais publier de résultats obtenus avec."""
    pairs = []
    for i, c in enumerate(chunks):
        lines = [ln for ln in c.text.splitlines() if len(ln.split()) >= 5]
        if not lines:
            continue
        evidence = lines[len(lines) // 2]
        pairs.append({"id": f"SMOKE{i:03d}", "question": " ".join(evidence.split()[:8]) + " ?",
                      "language": "fr", "source_id": c.doc_id, "page": c.page,
                      "evidence": evidence, "intent_group": f"g{i}", "origin": "smoke"})
    return pairs
