"""Évaluation de la recherche sur les questions de développement.

La vérité terrain est au niveau page : `gold_pages` = [{doc_id, page}, …] (questions
normalisées par src.ingestion.loader.normalize_question). Un résultat est correct si un chunk
provient de l'une des pages attendues.

Pour l'évaluation officielle de l'équipe, utiliser aussi l'évaluateur du membre 4
(src/evaluation/m4_eval.py) sur `predictions_m4.jsonl`.
"""

from __future__ import annotations

from collections import defaultdict
from statistics import mean


def page_ranks(result: dict, gold: set[tuple[str, int]] | tuple[str, int]) -> int | None:
    """Rang (1 = premier) du premier chunk provenant d'une des pages attendues."""
    gold = {gold} if isinstance(gold, tuple) else gold
    for rank, r in enumerate(result["results"], start=1):
        if (r["source_id"], r["page"]) in gold:
            return rank
    return None


def evaluate(results: list[dict], questions: list[dict], k: int = 5) -> dict:
    by_id = {q["id"]: q for q in questions}
    per_lang: dict[str, list[dict]] = defaultdict(list)
    unanswerable_top1: list[float] = []
    answerable_top1: list[float] = []
    latencies: list[float] = []

    for res in results:
        q = by_id[res["question_id"]]
        top1 = res["results"][0]["score"] if res["results"] else 0.0
        if "latency_ms" in res:
            latencies.append(res["latency_ms"])
        if not q["answerable"]:
            unanswerable_top1.append(top1)
            continue
        answerable_top1.append(top1)
        gold = q.get("gold_pages") or [{"doc_id": q["source_id"], "page": q["page"]}]
        rank = page_ranks(res, {(g["doc_id"], int(g["page"])) for g in gold})
        row = {
            "hit@1": float(rank == 1),
            "hit@3": float(rank is not None and rank <= 3),
            f"hit@{k}": float(rank is not None and rank <= k),
            "mrr": 1.0 / rank if rank else 0.0,
        }
        per_lang[q["language"]].append(row)
        per_lang["all"].append(row)

    summary = {
        lang: {m: round(mean(r[m] for r in rows), 3) for m in rows[0]} | {"n": len(rows)}
        for lang, rows in per_lang.items()
    }
    summary["scores_top1"] = {
        "answerable_mean": round(mean(answerable_top1), 4) if answerable_top1 else None,
        "unanswerable_mean": round(mean(unanswerable_top1), 4) if unanswerable_top1 else None,
    }
    if latencies:
        latencies.sort()
        summary["latency_ms"] = {
            "mean": round(mean(latencies), 1),
            "p95": round(latencies[min(len(latencies) - 1, int(0.95 * len(latencies)))], 1),
        }
    return summary
