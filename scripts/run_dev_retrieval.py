"""Baseline de recherche du membre 1 sur les questions de développement.

Exemples :
    # test rapide, sans téléchargement
    python -m scripts.run_dev_retrieval --pack data/raw/handoff_membre1 --models bm25 hashing-test

    # comparaison des deux candidats (Colab, GPU conseillé)
    python -m scripts.run_dev_retrieval --pack data/raw/handoff_membre1 \
        --models bm25 e5-base bge-m3 --chunk-configs 300:50 120:30 60:15 --context non oui

    # recherche hybride (dense + BM25, fusion RRF)
    python -m scripts.run_dev_retrieval --pack data/raw/handoff_membre1 --models bge-m3 hybrid:bge-m3

Sorties dans --out (défaut docs/results/dev_retrieval, un sous-dossier par configuration) :
    resultats_dev.jsonl   format du contrat (question_id, results, latency_ms)
    metrics.json          Hit@1, Hit@k, MRR par langue, scores top-1, latence
    config.json           modèle, paramètres de chunking, nombre de chunks
et un tableau comparatif global : <out>/comparaison.md
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

from src.evaluation.retrieval_eval import evaluate
from src.ingestion.chunking import build_chunks
from src.ingestion.loader import (
    default_dev_questions_path,
    load_corpus,
    load_questions,
    snapshot_for,
)
from src.retrieval.retriever import (
    BM25Retriever,
    DenseRetriever,
    to_contract,
    to_m4_prediction,
)


def questions_label(path: Path | None, n: int) -> str:
    """Titre du tableau : nom du jeu de questions réellement utilisé (pas toujours le DEV)."""
    name = "questions de développement (DEV)" if path is None else f"questions : {path.name}"
    return f"{name}, {n} questions — pas un test final"


def pick_snapshot(pack: Path, questions: list[dict], requested: str | None) -> str | None:
    """Snapshot demandé, sinon celui dont le corpus_id correspond aux questions (DEV → core)."""
    if requested:
        return requested
    return snapshot_for(pack, {q.get("corpus_id") for q in questions} - {None})


def run(corpus, questions: list[dict], model: str, chunk_size: int, overlap: int, k: int, out: Path,
        device: str | None, embedder_cache: dict, use_context: bool) -> dict:
    chunks = build_chunks(corpus.pages, chunk_size, overlap)

    hybrid = model.startswith("hybrid:")
    dense_key = model.split(":", 1)[1] if hybrid else model
    if model == "bm25":
        retriever = BM25Retriever(chunks, use_context)
    else:
        if dense_key not in embedder_cache:  # le modèle n'est chargé qu'une fois
            from src.retrieval.embedders import load_embedder

            embedder_cache[dense_key] = load_embedder(dense_key, device=device)
        retriever = DenseRetriever(embedder_cache[dense_key], chunks, use_context)
        if hybrid:
            from src.retrieval.hybrid import HybridRetriever

            retriever = HybridRetriever(retriever, BM25Retriever(chunks, use_context))

    results, predictions = [], []
    for q in questions:
        t0 = time.perf_counter()
        passages = retriever.retrieve(q["question"], q["language"], k)
        latency = (time.perf_counter() - t0) * 1000
        results.append(to_contract(q["id"], passages, latency))
        predictions.append(to_m4_prediction(q["id"], corpus.corpus_id, passages, latency))

    tag = f"{model.replace('/', '_').replace(':', '-')}__cs{chunk_size}_ov{overlap}" + ("_ctx" if use_context else "")
    run_dir = out / tag
    run_dir.mkdir(parents=True, exist_ok=True)
    with open(run_dir / "resultats_dev.jsonl", "w", encoding="utf-8") as f:
        f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in results)
    with open(run_dir / "predictions_m4.jsonl", "w", encoding="utf-8") as f:
        f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in predictions)
    metrics = evaluate(results, questions, k)
    name = getattr(getattr(retriever, "dense", retriever), "embedder", None)
    config = {"model": ("hybride RRF : " if hybrid else "") + getattr(name, "name", model),
              "chunk_size": chunk_size, "overlap": overlap, "token_unit": "mot",
              "n_chunks": len(chunks), "k": k, "context_header": use_context,
              "corpus_id": corpus.corpus_id, "sources": corpus.source_ids,
              "n_pages": len({(c.doc_id, c.page) for c in chunks})}
    (run_dir / "metrics.json").write_text(json.dumps(metrics, indent=2, ensure_ascii=False), encoding="utf-8")
    (run_dir / "config.json").write_text(json.dumps(config, indent=2, ensure_ascii=False), encoding="utf-8")
    return {"tag": tag, "config": config, "metrics": metrics}


def comparison_table(runs: list[dict], k: int) -> str:
    head = ("| Modèle | Chunks (taille:chev.) | Titre | Hit@1 | Hit@3 | MRR "
            "| Hit@1 FR | Hit@1 EN | Hit@1 AR | Score top-1 avec / sans réponse | Latence p95 (ms) |")
    lines = [head, "|" + "---|" * 11]
    for r in runs:
        m, c = r["metrics"], r["config"]

        def g(lang: str, key: str, m: dict = m) -> object:
            return m.get(lang, {}).get(key, "—")

        s = m["scores_top1"]
        lat = m.get("latency_ms", {}).get("p95", "—")
        ctx = "oui" if c.get("context_header") else "non"
        lines.append(f"| {c['model']} | {c['chunk_size']}:{c['overlap']} ({c['n_chunks']}) | {ctx} "
                     f"| {g('all', 'hit@1')} | {g('all', 'hit@3')} | {g('all', 'mrr')} "
                     f"| {g('fr', 'hit@1')} | {g('en', 'hit@1')} | {g('ar', 'hit@1')} "
                     f"| {s['answerable_mean']} / {s['unanswerable_mean']} | {lat} |")
    if not runs:
        return "\n".join(lines)
    c, m = runs[0]["config"], runs[0]["metrics"]
    n_pages = c.get("n_pages") or 1
    counts = ", ".join(f"{m[lang]['n']} {lang.upper()}" for lang in ("fr", "en", "ar") if lang in m)
    note = (f"\n\nCorpus : {c.get('corpus_id') or 'sources index_default'}, {n_pages} pages. "
            f"Hit@1 au hasard ≈ {round(1 / n_pages, 3)}. "
            + (f"Avec si peu de pages, Hit@{k} est presque toujours proche de 1 : regarder Hit@1 et MRR. "
               if n_pages <= 3 * k else "")
            + f"Vérité terrain au niveau page ; {m.get('all', {}).get('n', 0)} questions avec réponse "
              f"({counts}) : des écarts de quelques points ne sont pas significatifs.")
    return "\n".join(lines) + note


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pack", type=Path, required=True,
                    help="dossier contenant corpus/ : `data` (dépôt) ou handoff_membre1 (pack initial)")
    ap.add_argument("--questions", type=Path, default=None,
                    help="fichier de questions (défaut : DEV du dossier)")
    ap.add_argument("--snapshot", default=None,
                    help="core, review… (défaut : celui des questions, sinon sources index_default)")
    ap.add_argument("--models", nargs="+", default=["bm25"],
                    help="bm25, hashing-test, e5-base, bge-m3, un id Hugging Face, "
                         "ou hybrid:<modèle> (ex. hybrid:bge-m3)")
    ap.add_argument("--chunk-configs", nargs="+", default=["300:50"], help="taille:chevauchement en mots")
    ap.add_argument("--context", nargs="+", choices=["non", "oui"], default=["oui"],
                    help="ajouter le titre (famille + titre de page) devant chaque passage à l'indexation")
    ap.add_argument("--k", type=int, default=5)
    ap.add_argument("--out", type=Path, default=Path("docs/results/dev_retrieval"))
    ap.add_argument("--device", default=None, help="cuda, cpu… (auto par défaut)")
    args = ap.parse_args()

    questions = load_questions(args.questions or default_dev_questions_path(args.pack))
    snapshot = pick_snapshot(args.pack, questions, args.snapshot)
    corpus = load_corpus(args.pack, snapshot=snapshot)
    q_ids = {q.get("corpus_id") for q in questions} - {None}
    if corpus.corpus_id and q_ids and q_ids != {corpus.corpus_id}:
        print(f"ATTENTION : questions liées à {sorted(q_ids)}, corpus indexé {corpus.corpus_id}. "
              "L'évaluateur du membre 4 refusera ces prédictions.")
    print(f"Corpus : snapshot={snapshot} corpus_id={corpus.corpus_id} sources={corpus.source_ids} "
          f"| {len(questions)} questions")
    runs, cache = [], {}
    for model in args.models:
        for cfg in args.chunk_configs:
            cs, ov = (int(x) for x in cfg.split(":"))
            for ctx in args.context:
                r = run(corpus, questions, model, cs, ov, args.k, args.out, args.device, cache, ctx == "oui")
                print(f"{r['tag']}: {json.dumps(r['metrics'].get('all'), ensure_ascii=False)}")
                runs.append(r)
    table = comparison_table(runs, args.k)
    (args.out / "comparaison.md").write_text(
        f"# Recherche — {questions_label(args.questions, len(questions))}\n\n" + table + "\n",
        encoding="utf-8")
    print("\n" + table)


if __name__ == "__main__":
    main()
