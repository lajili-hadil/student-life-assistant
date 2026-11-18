"""Reranking du membre 2 sur les 24 questions de développement : avant / après.

Construit l'index du membre 1 (mêmes briques que scripts/run_dev_retrieval.py),
récupère le top-k_retrieve dense, applique le cross-encoder, et compare :
  - Hit@1, Hit@3, MRR par langue, avant et après reranking ;
  - la latence du reranking ;
  - la séparation des scores top-1 (avec / sans réponse) pour le score dense ET
    le score du cross-encoder : min, max, moyenne, chevauchement, AUC ;
  - un balayage de seuil de refus (précision, rappel, F1) pour les deux scores.

Exemples :
    # test rapide, sans téléchargement
    python -m scripts.run_dev_reranking --pack data/raw/handoff_membre1 \
        --retriever hashing-test --rerankers lexical-test

    # vrais modèles (CPU)
    python -m scripts.run_dev_reranking --pack data/raw/handoff_membre1 \
        --retriever bge-m3 --rerankers bge-v2-m3 mmarco-minilm --chunk-configs 300:50 120:30

    # reranking seul, à partir des résultats déjà écrits par le membre 1 (lancés avec --k 20)
    python -m scripts.run_dev_reranking --pack data/raw/handoff_membre1 --rerankers bge-v2-m3 \
        --from-contract docs/results/dev_retrieval/bge-m3__cs120_ov30_ctx/resultats_dev.jsonl

Index : mis en cache dans --index-dir (défaut data/index/bge-m3, un sous-dossier par
découpage, ignoré par git) quand src.retrieval.service du membre 1 est disponible.

Sorties brutes dans --out (défaut results/m2_reranking, ignoré par git), un sous-dossier par
configuration (resultats_rerank.jsonl, metrics.json, config.json) et comparaison.md ;
comparaison.md est aussi copié dans --docs-out (défaut docs/results/m2_reranking, versionné),
sauf pour les lancements avec les faux modèles de test.
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path
from statistics import mean

from src.common.schemas import Chunk, Passage
from src.ingestion.chunking import build_chunks
from src.ingestion.loader import load_dev_questions, load_pages
from src.reranking.cross_encoder import load_reranker, set_seed
from src.reranking.evaluation import full_report
from src.retrieval.retriever import DenseRetriever, to_contract

NOTE = ("Questions de développement : 18 avec réponse (12 FR, 3 EN, 3 AR) et 6 sans réponse. "
        "Une question en arabe = 33 points ; aucun écart n'est significatif et aucun seuil n'est "
        "définitif avant le jeu de test du membre 4. Pas de nDCG : avec 6 pages, Hit@1 et MRR font foi.")


def latency_stats(values: list[float]) -> dict:
    v = sorted(values)
    return {"mean": round(mean(v), 1), "p95": round(v[min(len(v) - 1, int(0.95 * len(v)))], 1)}


def index_retriever(pack: Path, model: str, chunk_size: int, overlap: int, device: str,
                    index_dir: Path | None, cache: dict):
    """Retriever dense du membre 1.

    Si `src.retrieval.service` est disponible (branche feature/retrieval du membre 1),
    l'index est sauvegardé dans `index_dir/cs<taille>_ov<chev>` puis rechargé sans
    réencoder tant que le corpus, le modèle et le découpage n'ont pas changé.
    Sinon, repli sur la construction en mémoire de scripts/run_dev_retrieval.py.
    """
    try:
        from src.retrieval.service import build_retriever as build_cached
    except ImportError:
        build_cached = None
    if build_cached is not None:
        sub = index_dir / f"cs{chunk_size}_ov{overlap}" if index_dir is not None else None
        retriever = build_cached(pack, model=model, chunk_size=chunk_size, overlap=overlap,
                                 index_dir=sub, device=device)
        return retriever, {"context_header": True, "index_dir": str(sub) if sub else None}

    from scripts.run_dev_retrieval import (
        build_retriever,  # API d'avant feature/retrieval
    )

    print("index non mis en cache : src.retrieval.service absent (branche feature/retrieval non fusionnée)")
    chunks = build_chunks(load_pages(pack), chunk_size, overlap)
    if model in cache:
        return DenseRetriever(cache[model], chunks), {"context_header": False, "index_dir": None}
    retriever = build_retriever(model, chunks, device)
    if isinstance(retriever, DenseRetriever):
        cache[model] = retriever.embedder
    return retriever, {"context_header": False, "index_dir": None}


def dense_from_index(pack: Path, questions: list[dict], model: str, chunk_size: int, overlap: int,
                     k_retrieve: int, device: str, index_dir: Path | None, cache: dict):
    retriever, extra = index_retriever(pack, model, chunk_size, overlap, device, index_dir, cache)
    dense: dict[str, list[Passage]] = {}
    lat: list[float] = []
    for q in questions:
        t0 = time.perf_counter()
        dense[q["id"]] = retriever.retrieve(q["question"], q["language"], k_retrieve)
        lat.append((time.perf_counter() - t0) * 1000)
    chunks = retriever.chunks
    info = {"source": "index", "first_stage": "dense",
            "retriever": getattr(getattr(retriever, "embedder", None), "name", model),
            "chunk_size": chunk_size, "overlap": overlap, "n_chunks": len(chunks),
            "n_pages": len({(c.doc_id, c.page) for c in chunks}),
            "tag": f"{model.replace('/', '_')}__cs{chunk_size}_ov{overlap}"} | extra
    return dense, lat, info


def dense_from_contract(path: Path, questions: list[dict]):
    """Relit un resultats_dev.jsonl écrit par scripts/run_dev_retrieval.py (format to_contract).

    Le config.json voisin, s'il existe, donne le modèle et le découpage. Attention : le
    membre 1 n'écrit que ses k premiers résultats (--k, 5 par défaut) ; le reranking ne
    réordonne alors que ces k passages. Relancer sa recherche avec --k 20 pour un top-20.
    """
    by_id: dict[str, dict] = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                rec = json.loads(line)
                by_id[rec["question_id"]] = rec
    cfg_path = path.parent / "config.json"
    cfg = json.loads(cfg_path.read_text(encoding="utf-8")) if cfg_path.exists() else {}
    model = str(cfg.get("model", path.parent.name))
    stage = "hybrid" if "hybride" in model.lower() else "bm25" if model.lower() == "bm25" else "dense"

    missing = [q["id"] for q in questions if q["id"] not in by_id]
    if missing:
        raise SystemExit(f"{path} : questions absentes du fichier de contrat : {missing}")
    dense: dict[str, list[Passage]] = {}
    lat: list[float] = []
    for q in questions:
        rec = by_id[q["id"]]
        dense[q["id"]] = [
            Passage(chunk=Chunk(chunk_id=r["chunk_id"], doc_id=r["source_id"], page=int(r["page"]),
                                language=r.get("language") or "fr", text=r["text"],
                                file=r.get("file"), source_url=r.get("source_url")),
                    score=float(r["score"]), stage=stage)
            for r in rec["results"]]
        if "latency_ms" in rec:
            lat.append(float(rec["latency_ms"]))
    depth = min(len(v) for v in dense.values())
    if depth < 20:
        print(f"attention : le fichier de contrat ne contient que {depth} résultats par question ; "
              "le reranking ne réordonne que ceux-là (relancer run_dev_retrieval avec --k 20)")
    info = {"source": f"contrat : {path.as_posix()}", "first_stage": stage, "retriever": model,
            "chunk_size": cfg.get("chunk_size", "?"), "overlap": cfg.get("overlap", "?"),
            "n_chunks": cfg.get("n_chunks"), "context_header": cfg.get("context_header"),
            "n_pages": len({(p.chunk.doc_id, p.chunk.page) for v in dense.values() for p in v}),
            "contract_depth": depth, "tag": f"contrat__{path.parent.name}"}
    return dense, lat, info


def rerank_and_evaluate(questions: list[dict], dense: dict[str, list[Passage]], dense_lat: list[float],
                        info: dict, reranker_keys: list[str], k_retrieve: int, k: int, threshold: float,
                        batch_size: int, device: str, out: Path, rerankers: dict) -> list[dict]:
    runs = []
    for rk in reranker_keys:
        if rk not in rerankers:
            rerankers[rk] = load_reranker(rk, threshold=threshold, batch_size=batch_size, device=device)
            rerankers[rk].rerank("warm-up", dense[questions[0]["id"]][:2], 2)  # chargement hors chrono
        reranker = rerankers[rk]

        records, contract, rr_lat = [], [], []
        for q in questions:
            # on réordonne tout le top-k_retrieve : le MRR avant / après porte sur la même liste
            reranked, ms = reranker.rerank_timed(q["question"], dense[q["id"]], k=k_retrieve)
            rr_lat.append(ms)
            records.append({"qid": q["id"], "language": q["language"], "answerable": q["answerable"],
                            "gold": (q["source_id"], int(q["page"])) if q["answerable"] else None,
                            "dense": dense[q["id"]], "rerank": reranked})
            contract.append(to_contract(q["id"], reranked[:k], ms) | {
                "refused": reranker.should_refuse(reranked[:k])})

        report = full_report(records)
        report["latency_ms"] = {"dense": latency_stats(dense_lat) if dense_lat else {"mean": "—", "p95": "—"},
                                "rerank": latency_stats(rr_lat)}
        report["refused_at_threshold"] = {"threshold": threshold,
                                          "n_refused": sum(c["refused"] for c in contract)}
        config = {k_: v for k_, v in info.items() if k_ != "tag"} | {
            "reranker": reranker.name, "k_retrieve": k_retrieve, "k": k, "batch_size": batch_size,
            "max_length": reranker.max_length, "device": device, "seed": 42}

        tag = f"{info['tag']}__{rk.replace('/', '_')}"
        run_dir = out / tag
        run_dir.mkdir(parents=True, exist_ok=True)
        with open(run_dir / "resultats_rerank.jsonl", "w", encoding="utf-8") as f:
            f.writelines(json.dumps(c, ensure_ascii=False) + "\n" for c in contract)
        (run_dir / "metrics.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
        (run_dir / "config.json").write_text(json.dumps(config, indent=2, ensure_ascii=False), encoding="utf-8")
        runs.append({"tag": tag, "config": config, "report": report})
    return runs


def _g(d: dict, lang: str, key: str) -> object:
    return d.get(lang, {}).get(key, "—")


def ranking_table(runs: list[dict]) -> str:
    head = ("| Config | Reranker | Étage | Hit@1 | Hit@3 | MRR | Hit@1 FR | Hit@1 EN | Hit@1 AR "
            "| MRR FR | MRR EN | MRR AR | Latence moy. / p95 (ms) |")
    lines = [head, "|" + "---|" * 13]
    for r in runs:
        c, rep = r["config"], r["report"]
        cfg = f"{c['chunk_size']}:{c['overlap']} ({c['n_chunks']} chunks / {c['n_pages']} pages)"
        for stage, label in (("dense", "avant"), ("rerank", "après")):
            m, lat = rep["ranking"][stage], rep["latency_ms"][stage]
            lines.append(f"| {cfg} | {c['reranker']} | {label} | {_g(m, 'all', 'hit@1')} "
                         f"| {_g(m, 'all', 'hit@3')} | {_g(m, 'all', 'mrr')} | {_g(m, 'fr', 'hit@1')} "
                         f"| {_g(m, 'en', 'hit@1')} | {_g(m, 'ar', 'hit@1')} | {_g(m, 'fr', 'mrr')} "
                         f"| {_g(m, 'en', 'mrr')} | {_g(m, 'ar', 'mrr')} | {lat['mean']} / {lat['p95']} |")
    return "\n".join(lines)


def separation_table(runs: list[dict]) -> str:
    head = ("| Config | Reranker | Score | Avec réponse min / moy. / max "
             "| Sans réponse min / moy. / max | Chevauchement (questions dans la zone) | AUC "
            "| Meilleur seuil (F1, P, R) |")
    lines = [head, "|" + "---|" * 8]
    for r in runs:
        c, rep = r["config"], r["report"]
        first = c.get("first_stage", "dense")
        for stage, label in (("dense", f"{first} (avant reranking)"), ("rerank", "reranker (après)")):
            s, b = rep["separation"][stage], rep["best_threshold"][stage]
            a, u = s["answerable"], s["unanswerable"]
            lines.append(f"| {c['chunk_size']}:{c['overlap']} | {c['reranker']} | {label} "
                         f"| {a.get('min')} / {a.get('mean')} / {a.get('max')} "
                         f"| {u.get('min')} / {u.get('mean')} / {u.get('max')} "
                         f"| {'oui' if s.get('overlap') else 'non'} ({s.get('n_in_overlap_zone')}) "
                         f"| {s.get('auc')} | {b['threshold']} ({b['f1']}, {b['precision']}, {b['recall']}) |")
    return "\n".join(lines)


def sweep_tables(runs: list[dict]) -> str:
    parts = []
    for r in runs:
        c = r["config"]
        for stage in ("dense", "rerank"):
            rows = r["report"]["sweep"][stage]
            body = "\n".join(f"| {x['threshold']} | {x['n_refused']} | {x['precision']} | {x['recall']} "
                             f"| {x['f1']} |" for x in rows)
            parts.append(f"### {c['chunk_size']}:{c['overlap']} — {c['reranker']} — score {stage}\n\n"
                         "| Seuil (refus si top-1 < seuil) | Refusées | Précision | Rappel | F1 |\n"
                         "|---|---|---|---|---|\n" + body)
    return "\n\n".join(parts)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pack", type=Path, required=True, help="dossier handoff_membre1")
    ap.add_argument("--retriever", default="bge-m3", help="embedder du membre 1 (bge-m3, e5-base, hashing-test…)")
    ap.add_argument("--rerankers", nargs="+", default=["bge-v2-m3"],
                    help="bge-v2-m3, mmarco-minilm, lexical-test ou un id Hugging Face")
    ap.add_argument("--chunk-configs", nargs="+", default=["300:50", "120:30"], help="taille:chevauchement en mots")
    ap.add_argument("--k-retrieve", type=int, default=20)
    ap.add_argument("--k", type=int, default=5, help="passages gardés après reranking (pipeline)")
    ap.add_argument("--threshold", type=float, default=0.5, help="seuil de refus provisoire")
    ap.add_argument("--batch-size", type=int, default=8)
    ap.add_argument("--device", default="cpu")
    ap.add_argument("--index-dir", type=Path, default=Path("data/index/bge-m3"),
                    help="cache de l'index (un sous-dossier par découpage) ; nécessite src.retrieval.service")
    ap.add_argument("--no-index-cache", action="store_true", help="ne lit ni n'écrit l'index sur disque")
    ap.add_argument("--from-contract", type=Path, default=None,
                    help="resultats_dev.jsonl du membre 1 : relance le reranking seul, sans reconstruire l'index")
    ap.add_argument("--out", type=Path, default=Path("results/m2_reranking"),
                    help="sorties brutes (ignorées par git)")
    ap.add_argument("--docs-out", type=Path, default=Path("docs/results/m2_reranking"),
                    help="copie versionnée de comparaison.md")
    args = ap.parse_args()

    set_seed()
    questions = load_dev_questions(args.pack)
    if args.from_contract is not None:
        sources = [dense_from_contract(args.from_contract, questions)]
    else:
        index_dir = None if args.no_index_cache else args.index_dir
        cache: dict = {}
        sources = []
        for cfg in args.chunk_configs:
            cs, ov = (int(x) for x in cfg.split(":"))
            sources.append(dense_from_index(args.pack, questions, args.retriever, cs, ov,
                                            args.k_retrieve, args.device, index_dir, cache))

    runs, rerankers = [], {}
    for dense, dense_lat, info in sources:
        for r in rerank_and_evaluate(questions, dense, dense_lat, info, args.rerankers, args.k_retrieve,
                                     args.k, args.threshold, args.batch_size, args.device, args.out,
                                     rerankers):
            rk = r["report"]["ranking"]
            print(f"{r['tag']}: avant {rk['dense'].get('all')} | après {rk['rerank'].get('all')}")
            runs.append(r)

    doc = ("# Reranking — questions de développement (24 DEV, pas un test final)\n\n"
           f"{NOTE}\n\n## Classement avant / après reranking\n\n{ranking_table(runs)}\n\n"
           "Le top-k_retrieve dense est entièrement réordonné ; quand il couvre toutes les pages, "
           "le reranking ne peut améliorer que l'ordre, pas le rappel.\n\n"
           "## Séparation des scores top-1 : avec / sans réponse\n\n"
           f"{separation_table(runs)}\n\n"
           "AUC = probabilité qu'une question avec réponse ait un meilleur score top-1 qu'une question "
           "sans réponse (1 = séparation parfaite, 0,5 = hasard). Elle ne dépend d'aucun seuil et compare "
           "les deux scores malgré leurs échelles différentes.\n\n"
           f"## Balayage de seuil de refus\n\n{sweep_tables(runs)}\n")
    test_only = args.from_contract is None and args.retriever == "hashing-test" or "lexical-test" in args.rerankers
    out_dirs = [args.out] if test_only else [args.out, args.docs_out]  # pas de faux chiffres versionnés
    for out_dir in out_dirs:  # brut (ignoré) + copie versionnée pour l'équipe
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "comparaison.md").write_text(doc, encoding="utf-8")
    print("\n" + ranking_table(runs) + "\n\n" + separation_table(runs))


if __name__ == "__main__":
    main()
