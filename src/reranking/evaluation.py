"""Évaluation du reranking sur les questions de développement (membre 2).

Vérité terrain au niveau PAGE (source_id, page) : un résultat est correct si un
chunk de la bonne page est retrouvé, comme dans src/evaluation/retrieval_eval.py.

Pas de nDCG@5 : avec 6 pages de corpus, la métrique n'est pas informative
(docs/m1_recherche.md). Hit@1 et MRR font foi.

Chaque question est décrite par un dict :
    {"qid", "language", "answerable", "gold": (source_id, page) | None,
     "dense": list[Passage], "rerank": list[Passage]}
Les analyses de score s'appliquent aux deux étages, pour les comparer.
"""

from __future__ import annotations

from collections import defaultdict
from itertools import pairwise
from statistics import mean

from src.common.schemas import Passage
from src.evaluation.metrics import refusal_scores
from src.evaluation.retrieval_eval import page_ranks


def page_rank(passages: list[Passage], gold: tuple[str, int]) -> int | None:
    """Rang (1 = premier) du premier chunk de la page attendue ; None si absente."""
    results = [{"source_id": p.chunk.doc_id, "page": p.chunk.page} for p in passages]
    return page_ranks({"results": results}, (gold[0], int(gold[1])))


def ranking_metrics(records: list[dict], stage: str) -> dict:
    """Hit@1, Hit@3, MRR par langue et global, sur les questions avec réponse."""
    per_lang: dict[str, list[dict]] = defaultdict(list)
    for r in records:
        if not r["answerable"]:
            continue
        rank = page_rank(r[stage], r["gold"])
        row = {"hit@1": float(rank == 1),
               "hit@3": float(rank is not None and rank <= 3),
               "mrr": 1.0 / rank if rank else 0.0}
        per_lang[r["language"]].append(row)
        per_lang["all"].append(row)
    return {lang: {m: round(mean(x[m] for x in rows), 3) for m in rows[0]} | {"n": len(rows)}
            for lang, rows in per_lang.items()}


def top1_scores(records: list[dict], stage: str) -> tuple[list[float], list[bool]]:
    scores = [max((p.score for p in r[stage]), default=0.0) for r in records]
    return scores, [bool(r["answerable"]) for r in records]


def auc(scores: list[float], answerable: list[bool]) -> float | None:
    """Probabilité qu'une question avec réponse ait un score top-1 plus haut qu'une
    question sans réponse (ex aequo = 1/2). 1 = séparation parfaite, 0,5 = hasard."""
    pos = [s for s, a in zip(scores, answerable) if a]
    neg = [s for s, a in zip(scores, answerable) if not a]
    if not pos or not neg:
        return None
    wins = sum(1.0 if p > n else 0.5 if p == n else 0.0 for p in pos for n in neg)
    return wins / (len(pos) * len(neg))


def score_separation(scores: list[float], answerable: list[bool]) -> dict:
    """Min / max / moyenne du score top-1 par groupe, chevauchement et AUC."""
    groups = {"answerable": [s for s, a in zip(scores, answerable) if a],
              "unanswerable": [s for s, a in zip(scores, answerable) if not a]}
    out: dict = {g: ({"n": len(v), "min": round(min(v), 4), "max": round(max(v), 4),
                      "mean": round(mean(v), 4)} if v else {"n": 0})
                 for g, v in groups.items()}
    pos, neg = groups["answerable"], groups["unanswerable"]
    if pos and neg:
        lo, hi = min(pos), max(neg)
        out["overlap"] = hi >= lo
        # questions dont le score tombe dans la zone [min avec réponse, max sans réponse]
        out["n_in_overlap_zone"] = sum(lo <= s <= hi for s in scores) if hi >= lo else 0
        out["auc"] = round(auc(scores, answerable), 3)
    return out


def candidate_thresholds(scores: list[float]) -> list[float]:
    """Milieux entre scores consécutifs, plus un seuil sous le min et un au-dessus du max."""
    u = sorted(set(scores))
    if not u:
        return []
    mids = [(a + b) / 2 for a, b in pairwise(u)]
    return [u[0] - 1e-6, *mids, u[-1] + 1e-6]


def threshold_sweep(scores: list[float], answerable: list[bool],
                    thresholds: list[float] | None = None) -> list[dict]:
    """Pour chaque seuil t (refus si score top-1 < t) : précision, rappel et F1 du refus."""
    rows = []
    for t in thresholds if thresholds is not None else candidate_thresholds(scores):
        refused = [s < t for s in scores]
        pr = refusal_scores(refused, answerable)
        p, r = pr["precision"], pr["recall"]
        f1 = 2 * p * r / (p + r) if p + r else 0.0
        rows.append({"threshold": round(t, 4), "precision": round(p, 3), "recall": round(r, 3),
                     "f1": round(f1, 3), "n_refused": sum(refused)})
    return rows


def best_threshold(sweep: list[dict]) -> dict | None:
    """Seuil de meilleur F1 (à F1 égal, le plus bas : moins de refus à tort)."""
    return max(sweep, key=lambda row: (row["f1"], -row["threshold"]), default=None)


def full_report(records: list[dict]) -> dict:
    report: dict = {"ranking": {}, "separation": {}, "best_threshold": {}}
    for stage in ("dense", "rerank"):
        report["ranking"][stage] = ranking_metrics(records, stage)
        scores, ans = top1_scores(records, stage)
        report["separation"][stage] = score_separation(scores, ans)
        sweep = threshold_sweep(scores, ans)
        report.setdefault("sweep", {})[stage] = sweep
        report["best_threshold"][stage] = best_threshold(sweep)
    return report
