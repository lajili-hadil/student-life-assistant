"""Préparation des données pour le fine-tuning contrastif des embeddings.

Entrée : paires du membre 4 (JSONL), une par ligne. Deux formats acceptés :
    v1 : {"id", "question", "language", "source_id", "page", "evidence": str, "intent_group"}
    v2 : {"qid", "question", "language", "gold_pages": [{doc_id, page}],
          "evidence": [{doc_id, page, quote}], "intent_group", "split",
          "approved_for_training": bool, "corpus_id"}
En v2, seuls les exemples `approved_for_training: true` sont gardés, sauf demande explicite.

Étapes :
1. retrouver le chunk positif à partir de source_id + page + evidence ;
2. séparer train / validation PAR intent_group (les traductions d'une même question
   restent du même côté) ;
3. extraire des négatifs difficiles avec le modèle de base, en écartant les faux négatifs :
   chunks de la même page, quasi-doublons du positif (ex. procédure stage d'été vs PFE,
   qui ont presque le même texte : ce ne sont pas de vraies erreurs), et tout passage qui
   contient le terme-réponse (`expected_term`) ou l'un de ses alias (`answer_aliases`) :
   par exemple « Java » figure à la fois dans
   la brochure génie informatique et dans le plan d'études Excel (DOC005), qui répond aussi
   à la question ;
4. ne prendre les négatifs que dans les sources de la partition d'entraînement
   (split_manifest.json : jamais test, validation ou DEV), et respecter la politique
   `negative_source_policy` d'une paire quand elle est fournie.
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
    split: str | None = None
    gold_pages: list[tuple[str, int]] = field(default_factory=list)
    answer_terms: list[str] = field(default_factory=list)
    negative_policy: dict | None = None


def normalize_pair(p: dict) -> dict:
    """Ramène v1 et v2 à : id, question, language, answerable, gold, quotes, group, split, approved."""
    if "gold_pages" in p:
        gold = [(g["doc_id"], int(g["page"])) for g in p["gold_pages"]]
        quotes = [e.get("quote", "") for e in p.get("evidence") or [] if isinstance(e, dict)]
    else:
        gold = [(p["source_id"], int(p["page"]))] if p.get("source_id") else []
        quotes = [p["evidence"]] if isinstance(p.get("evidence"), str) and p["evidence"] else []
    return {
        "id": p.get("qid") or p["id"],
        "question": p["question"],
        "language": p.get("language", "fr"),
        "answerable": p.get("answerable", True) is not False,
        "gold": gold,
        "quotes": [q for q in quotes if q.strip()],
        "group": p.get("intent_group") or p.get("qid") or p["id"],
        "split": p.get("split"),
        "approved": p.get("approved_for_training"),
        "corpus_id": p.get("corpus_id"),
        "answer_terms": _answer_terms(p),
        "negative_policy": p.get("negative_source_policy"),
    }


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


def _answer_terms(p: dict) -> list[str]:
    """Terme-réponse et ses alias (`expected_term` + `answer_aliases`), sans doublon :
    « machine learning » doit aussi exclure « apprentissage automatique »."""
    raw = [p.get("expected_term"), *(p.get("answer_aliases") or [])]
    out, seen = [], set()
    for t in raw:
        if isinstance(t, str) and t.strip() and _norm(t) not in seen:
            seen.add(_norm(t))
            out.append(t.strip())
    return out


def match_positive(pair: dict, chunks: list[Chunk]) -> Chunk | None:
    """Chunk d'une des pages attendues qui contient une citation de preuve ;
    sinon celui qui recouvre le plus de mots de la preuve ; sinon le premier de la page."""
    p = pair if "gold" in pair else normalize_pair(pair)
    gold = set(p["gold"])
    page_chunks = [c for c in chunks if (c.doc_id, c.page) in gold]
    if not page_chunks:
        return None
    quotes = [_norm(q) for q in p["quotes"]]
    for q in quotes:
        for c in page_chunks:
            if q and q in _norm(c.text):
                return c
    if quotes:
        tokens = set(tokenize(" ".join(quotes)))
        return max(page_chunks, key=lambda c: len(tokens & set(tokenize(c.text))))
    return page_chunks[0]


def build_examples(pairs: list[dict], chunks: list[Chunk],
                   include_unapproved: bool = False) -> tuple[list[Example], list[str]]:
    """Retourne les exemples et la liste des paires ignorées (avec la raison)."""
    examples, skipped = [], []
    for raw in pairs:
        p = normalize_pair(raw)
        if not p["answerable"]:
            skipped.append(f"{p['id']}: question sans réponse (inutile pour le contrastif)")
            continue
        if p["approved"] is False and not include_unapproved:
            skipped.append(f"{p['id']}: non approuvée pour l'entraînement (approved_for_training=false)")
            continue
        pos = match_positive(p, chunks)
        if pos is None:
            skipped.append(f"{p['id']}: pages {p['gold']} absentes de l'index")
            continue
        examples.append(Example(
            id=p["id"], question=p["question"], language=p["language"], group=p["group"],
            positive=pos, source_id=pos.doc_id, page=pos.page, split=p["split"], gold_pages=p["gold"],
            answer_terms=p["answer_terms"], negative_policy=p["negative_policy"],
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


def load_partitions(pack_dir: str | Path) -> dict[str, list[str]] | None:
    """Partition des sources du membre 4 (data/evaluation/split_manifest.json) :
    train, validation, dev_calibration, test_reserved, excluded. None si absente."""
    path = Path(pack_dir) / "evaluation" / "split_manifest.json"
    if not path.exists():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    return {k: list(v) for k, v in data.items() if isinstance(v, list)}


def negative_source_sets(partitions: dict[str, list[str]] | None, mode: str = "train",
                         validation: list[Example] | tuple = ()) -> tuple[set[str] | None, set[str]]:
    """Sources autorisées et sources exclues pour les négatifs d'entraînement.

    - mode « train » (défaut) : uniquement la partition train du membre 4. Erreur si
      split_manifest.json est absent ou si la partition train est vide : on ne retombe
      jamais silencieusement sur tout le corpus ;
    - mode « all » : tout le corpus, sur demande explicite seulement ;
    - dans les deux cas, les sources des exemples de validation retenus après
      `split_examples` sont exclues, pour qu'aucun document de validation n'apparaisse
      dans l'entraînement (cas d'une séparation par brochure).
    Retourne (autorisées ou None pour « tout », exclues).
    """
    excluded = {d for e in validation for d in {e.source_id, *(g[0] for g in e.gold_pages)} if d}
    if mode == "all":
        return None, excluded
    if mode != "train":
        raise ValueError(f"mode de partition inconnu : {mode!r} (train ou all)")
    if partitions is None:
        raise ValueError("split_manifest.json introuvable : impossible de limiter les négatifs à la partition "
                         "train. Ajouter le manifest du membre 4 ou choisir explicitement --negative-partition all.")
    train_docs = set(partitions.get("train") or [])
    if not train_docs:
        raise ValueError("partition train vide dans split_manifest.json : aucun document autorisé pour les négatifs.")
    allowed = train_docs - excluded
    if not allowed:
        raise ValueError("toutes les sources train servent aussi à la validation : aucun négatif possible.")
    return allowed, excluded


def source_allowed(doc_id: str, allowed_doc_ids: set[str] | None = None,
                   negative_policy: dict | None = None,
                   positive_doc_ids: set[str] | None = None,
                   excluded_doc_ids: set[str] | None = None) -> bool:
    """Un document peut-il fournir des négatifs ?

    - `allowed_doc_ids` : sources de la partition d'entraînement (jamais test, validation ou DEV) ;
    - `negative_policy` : politique propre à la paire (`negative_source_policy` du membre 4) :
      liste fermée `allowed_doc_ids`, `exclude_positive_source`.
    """
    if allowed_doc_ids is not None and doc_id not in allowed_doc_ids:
        return False
    if excluded_doc_ids and doc_id in excluded_doc_ids:
        return False
    if negative_policy:
        allowed = negative_policy.get("allowed_doc_ids")
        if allowed is not None and doc_id not in set(allowed):
            return False
        if negative_policy.get("exclude_positive_source") and doc_id in (positive_doc_ids or set()):
            return False
    return True


def contains_term(text: str, term: str) -> bool:
    """Le terme apparaît-il comme mot(s) entier(s) ? Insensible à la casse et aux accents :
    « UML » est trouvé dans « Langage UML », pas dans « cumulé »."""
    t = _norm(term)
    if len(t) < 2:
        return False
    return re.search(rf"(?<!\w){re.escape(t)}(?!\w)", _norm(text)) is not None


def is_false_negative(candidate: Chunk, positive: Chunk, dup_threshold: float,
                      gold_pages: list[tuple[str, int]] | None = None,
                      answer_terms: list[str] | None = None,
                      allowed_doc_ids: set[str] | None = None,
                      negative_policy: dict | None = None,
                      excluded_doc_ids: set[str] | None = None) -> str | None:
    """Raison pour laquelle `candidate` ne peut pas servir de négatif, ou None s'il le peut."""
    if candidate.chunk_id == positive.chunk_id:
        return "positif"
    positive_docs = {positive.doc_id} | {d for d, _ in gold_pages or []}
    if not source_allowed(candidate.doc_id, allowed_doc_ids, negative_policy, positive_docs, excluded_doc_ids):
        return "source_interdite"
    if (candidate.doc_id, candidate.page) == (positive.doc_id, positive.page):
        return "meme_page"
    if gold_pages and (candidate.doc_id, candidate.page) in set(gold_pages):
        return "page_gold"
    if any(contains_term(candidate.text, t) for t in answer_terms or []):
        return "contient_reponse"
    if jaccard(candidate.text, positive.text) >= dup_threshold:
        return "doublon"
    return None


def mine_hard_negatives(examples: list[Example], retriever, n: int = 1, top_k: int = 10,
                        dup_threshold: float = 0.5, seed: int = 42,
                        allowed_doc_ids: set[str] | None = None,
                        excluded_doc_ids: set[str] | None = None) -> dict[str, int]:
    """Remplit `negatives` avec les chunks les mieux classés qui ne sont pas de faux négatifs.

    `retriever` : objet avec retrieve(query, language, k). Complète au hasard si besoin.
    Retourne des statistiques : négatifs difficiles / aléatoires, candidats écartés parce
    qu'ils sont des doublons du positif (`rejected_duplicates`) ou qu'ils contiennent la
    réponse (`rejected_contains_answer`) ou qu'ils viennent d'une source interdite
    (`rejected_source_policy` : hors partition d'entraînement ou hors politique de la paire).
    `examples_without_answer_terms` compte les paires sans terme-réponse ni alias, pour
    lesquelles le contrôle par la réponse ne peut pas s'appliquer.
    `top_k` est élargi automatiquement si les sources autorisées sont peu nombreuses.
    """
    rng = random.Random(seed)
    stats = {"hard": 0, "random": 0, "rejected_duplicates": 0, "rejected_contains_answer": 0,
             "rejected_source_policy": 0, "examples_without_answer_terms": 0}
    all_chunks = retriever.chunks
    if allowed_doc_ids is not None or excluded_doc_ids:  # chercher assez loin pour trouver des sources autorisées
        top_k = max(top_k, len(all_chunks))
    for ex in examples:
        ex.negatives = []
        if not ex.answer_terms:
            stats["examples_without_answer_terms"] += 1
        for p in retriever.retrieve(ex.question, ex.language, top_k):
            if len(ex.negatives) >= n:
                break
            reason = is_false_negative(p.chunk, ex.positive, dup_threshold, ex.gold_pages, ex.answer_terms,
                                       allowed_doc_ids, ex.negative_policy, excluded_doc_ids)
            if reason:
                if reason == "contient_reponse":
                    stats["rejected_contains_answer"] += 1
                elif reason == "source_interdite":
                    stats["rejected_source_policy"] += 1
                elif reason in ("doublon", "meme_page", "page_gold"):
                    stats["rejected_duplicates"] += 1
                continue
            ex.negatives.append(p.chunk)
            stats["hard"] += 1
        pool = [c for c in all_chunks
                if not is_false_negative(c, ex.positive, dup_threshold, ex.gold_pages, ex.answer_terms,
                                         allowed_doc_ids, ex.negative_policy, excluded_doc_ids)
                and c not in ex.negatives]
        while len(ex.negatives) < n and pool:
            ex.negatives.append(pool.pop(rng.randrange(len(pool))))
            stats["random"] += 1
    return stats


def as_eval_questions(examples: list[Example]) -> list[dict]:
    """Format attendu par src.evaluation.retrieval_eval.evaluate."""
    return [{"id": e.id, "question": e.question, "language": e.language, "answerable": True,
             "gold_pages": [{"doc_id": d, "page": pg} for d, pg in (e.gold_pages or [(e.source_id, e.page)])]}
            for e in examples]


def split_examples(examples: list[Example], val_ratio: float = 0.2,
                   seed: int = 42) -> tuple[list[Example], list[Example], str]:
    """Utilise le champ `split` du membre 4 s'il est présent (train / validation), sinon
    une séparation par intent_group. Retourne (train, validation, méthode)."""
    if examples and all(e.split in ("train", "validation") for e in examples):
        return ([e for e in examples if e.split == "train"],
                [e for e in examples if e.split == "validation"], "split du membre 4")
    train, val = group_split(examples, val_ratio, seed)
    return train, val, "par intent_group"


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
