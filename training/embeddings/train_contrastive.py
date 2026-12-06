"""Fine-tuning contrastif du modèle d'embeddings (membre 1).

Perte : MultipleNegativesRankingLoss (InfoNCE) avec négatifs du batch + négatifs difficiles.
Le batch sampler NO_DUPLICATES évite qu'un même passage serve à la fois de positif et de
négatif dans un batch (fréquent ici : beaucoup de questions partagent le même passage).

Exemples :
    # vérifier que tout tourne (paires factices, pas de résultats publiables)
    python -m training.embeddings.train_contrastive --pack data/raw/handoff_membre1 --smoke

    # paires APPROUVÉES du membre 4 (PR #18) : train + validation, snapshot « review »
    python -m training.embeddings.train_contrastive --pack data \
        --pairs data/training/answer_terms_v1_2026-12-06/train_synthetic_DRAFT.jsonl \
                data/training/answer_terms_v1_2026-12-06/validation_synthetic_DRAFT.jsonl

    Les paires non relues (approved_for_training=false) sont refusées ; --include-unapproved
    permet un essai technique, marqué comme tel dans le rapport (résultats non publiables).

Sorties :
    models/<run>/                        modèle affiné (non versionné : trop lourd)
    docs/results/finetune/<run>/report.json  config, données, métriques avant / après
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

from src.evaluation.retrieval_eval import evaluate
from src.ingestion.chunking import build_chunks
from src.ingestion.loader import load_corpus, load_dev_questions, snapshot_for
from src.retrieval.embedders import SentenceTransformerEmbedder
from src.retrieval.retriever import DenseRetriever, index_text, to_contract
from training.embeddings.data import (
    as_eval_questions,
    build_examples,
    load_pairs,
    load_partitions,
    mine_hard_negatives,
    negative_source_sets,
    smoke_pairs,
    split_examples,
)


def score(embedder, chunks, questions: list[dict], use_context: bool, k: int = 5) -> dict:
    retriever = DenseRetriever(embedder, chunks, use_context)
    results = [to_contract(q["id"], retriever.retrieve(q["question"], q["language"], k))
               for q in questions]
    return evaluate(results, questions, k)


def to_dataset(examples, spec, use_context: bool, n_neg: int):
    from datasets import Dataset

    cols: dict[str, list[str]] = {"anchor": [], "positive": []}
    for i in range(n_neg):
        cols[f"negative_{i + 1}"] = []
    for e in examples:
        cols["anchor"].append(spec.query_prefix + e.question)
        cols["positive"].append(spec.passage_prefix + index_text(e.positive, use_context))
        for i in range(n_neg):
            cols[f"negative_{i + 1}"].append(spec.passage_prefix + index_text(e.negatives[i], use_context))
    return Dataset.from_dict(cols)


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pack", type=Path, required=True, help="dossier handoff_membre1 (corpus + DEV)")
    ap.add_argument("--pairs", type=Path, nargs="+", help="fichier(s) de paires (format du membre 4)")
    ap.add_argument("--include-unapproved", action="store_true",
                    help="garder les paires non relues : essai technique uniquement")
    ap.add_argument("--snapshot", default=None,
                    help="corpus d'entraînement (défaut : celui des paires, ex. review)")
    ap.add_argument("--smoke", action="store_true", help="paires factices pour tester le script")
    ap.add_argument("--base", default="bge-m3", help="clé (bge-m3, e5-base…) ou id Hugging Face")
    ap.add_argument("--base-path", default=None, help="chemin local du modèle de base (optionnel)")
    ap.add_argument("--chunk-size", type=int, default=300)
    ap.add_argument("--overlap", type=int, default=50)
    ap.add_argument("--no-context", action="store_true", help="indexer sans titre de contexte")
    ap.add_argument("--hard-negatives", type=int, default=1)
    ap.add_argument("--negative-partition", choices=["train", "all"], default="train",
                    help="sources autorisées pour les négatifs : partition train du membre 4 "
                         "(défaut : jamais test, validation ou DEV) ou tout le corpus (déconseillé)")
    ap.add_argument("--dup-threshold", type=float, default=0.5,
                    help="Jaccard au-delà duquel un négatif est considéré comme doublon du positif")
    ap.add_argument("--val-ratio", type=float, default=0.2)
    ap.add_argument("--epochs", type=int, default=2)
    ap.add_argument("--batch-size", type=int, default=16)
    ap.add_argument("--lr", type=float, default=1e-5)
    ap.add_argument("--max-seq-length", type=int, default=512,
                    help="tokens par texte ; doit couvrir les passages de 300 mots (~400-500 tokens). "
                         "Avec 256, les passages sont tronqués et le modèle se dégrade (essai du 6 décembre)")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--run-name", default=None)
    ap.add_argument("--models-dir", type=Path, default=Path("models"))
    ap.add_argument("--results-dir", type=Path, default=Path("docs/results/finetune"))
    return ap


def main() -> None:
    ap = build_parser()
    args = ap.parse_args()
    if not args.pairs and not args.smoke:
        ap.error("donner --pairs (données du membre 4) ou --smoke (test)")

    import torch
    from sentence_transformers import (
        SentenceTransformer,
        SentenceTransformerTrainer,
        SentenceTransformerTrainingArguments,
    )
    try:  # sentence-transformers ≥ 6
        from sentence_transformers.sentence_transformer.losses import (
            MultipleNegativesRankingLoss,
        )
        from sentence_transformers.sentence_transformer.training_args import (
            BatchSamplers,
        )
    except ImportError:  # versions 3 à 5 (Colab)
        from sentence_transformers.losses import MultipleNegativesRankingLoss
        from sentence_transformers.training_args import BatchSamplers

    use_context = not args.no_context
    run_name = args.run_name or f"{args.base.replace('/', '_')}-ft-{time.strftime('%Y%m%d-%H%M')}"
    if args.smoke:
        run_name += "-SMOKE"
    elif args.include_unapproved:
        run_name += "-ESSAI-NON-RELU"

    # 1. Corpus et données
    pairs = [] if args.smoke else [p for f in args.pairs for p in load_pairs(f)]
    snapshot = args.snapshot or snapshot_for(args.pack, {p.get("corpus_id") for p in pairs} - {None})
    corpus = load_corpus(args.pack, snapshot=snapshot)
    chunks = build_chunks(corpus.pages, args.chunk_size, args.overlap)
    if args.smoke:
        pairs = smoke_pairs(chunks)
    examples, skipped = build_examples(pairs, chunks, include_unapproved=args.include_unapproved)
    train, val, split_method = split_examples(examples, args.val_ratio, args.seed)
    unapproved_used = args.include_unapproved and any(p.get("approved_for_training") is False for p in pairs)
    print(f"Corpus {corpus.corpus_id} ({len(chunks)} chunks) | {len(examples)} exemples "
          f"({len(skipped)} ignorés) → train {len(train)}, validation {len(val)} [{split_method}]")
    if unapproved_used:
        print("ESSAI TECHNIQUE : paires non relues incluses, résultats non publiables.")
    for s_ in skipped[:10]:
        print("   ignoré :", s_)
    # Sources des négatifs, vérifiées AVANT de charger le modèle : partition train du membre 4,
    # moins les sources de la validation retenue ici (arrêt si la partition est introuvable)
    try:
        allowed_docs, excluded_docs = negative_source_sets(load_partitions(args.pack), args.negative_partition, val)
    except ValueError as err:
        raise SystemExit(f"Arrêt : {err}") from err
    print("Sources autorisées pour les négatifs :", sorted(allowed_docs) if allowed_docs is not None else "toutes",
          "| exclues (validation) :", sorted(excluded_docs) or "aucune")
    if not train:
        raise SystemExit("Aucun exemple d'entraînement. Si les paires ne sont pas encore relues "
                         "(approved_for_training=false), attendre la relecture ou ajouter "
                         "--include-unapproved pour un essai technique.")

    # Questions DEV : évaluées sur leur propre corpus (core), comparable à la baseline
    dev = load_dev_questions(args.pack)
    dev_snapshot = snapshot_for(args.pack, {q.get("corpus_id") for q in dev} - {None})
    dev_chunks = build_chunks(load_corpus(args.pack, snapshot=dev_snapshot).pages,
                              args.chunk_size, args.overlap) if dev_snapshot != snapshot else chunks

    # 2. Modèle de base
    base = SentenceTransformerEmbedder(args.base, model_path=args.base_path)
    base.model.max_seq_length = args.max_seq_length
    spec = base.spec

    before = {"validation": score(base, chunks, as_eval_questions(val), use_context) if val else None,
              "dev": score(base, dev_chunks, dev, use_context)}
    print("Avant — validation :", (before["validation"] or {}).get("all"), "| DEV :", before["dev"].get("all"))

    # 3. Négatifs difficiles extraits avec le modèle de base, dans les sources autorisées (étape 1)
    mining = mine_hard_negatives(train, DenseRetriever(base, chunks, use_context),
                                 n=args.hard_negatives, dup_threshold=args.dup_threshold, seed=args.seed,
                                 allowed_doc_ids=allowed_docs, excluded_doc_ids=excluded_docs)
    print("Négatifs :", mining)
    if mining["examples_without_answer_terms"]:
        print(f"ATTENTION : {mining['examples_without_answer_terms']} paire(s) sans terme-réponse ni alias : "
              "le contrôle des faux négatifs par la réponse ne s'applique pas à elles.")
    train = [e for e in train if len(e.negatives) == args.hard_negatives]

    # 4. Entraînement
    model: SentenceTransformer = base.model
    out_dir = args.models_dir / run_name
    cuda = torch.cuda.is_available()
    training_args = SentenceTransformerTrainingArguments(
        output_dir=str(out_dir / "checkpoints"),
        num_train_epochs=args.epochs,
        per_device_train_batch_size=args.batch_size,
        learning_rate=args.lr,
        warmup_ratio=0.1,
        fp16=cuda,
        batch_sampler=BatchSamplers.NO_DUPLICATES,
        save_strategy="no",
        logging_steps=10,
        seed=args.seed,
        report_to="none",
    )
    trainer = SentenceTransformerTrainer(
        model=model,
        args=training_args,
        train_dataset=to_dataset(train, spec, use_context, args.hard_negatives),
        loss=MultipleNegativesRankingLoss(model),
    )
    t0 = time.time()
    trainer.train()
    train_seconds = round(time.time() - t0, 1)
    model.save(str(out_dir))

    # 5. Évaluation après
    tuned = SentenceTransformerEmbedder(args.base, model=model)
    after = {"validation": score(tuned, chunks, as_eval_questions(val), use_context) if val else None,
             "dev": score(tuned, dev_chunks, dev, use_context)}
    print("Après — validation :", (after["validation"] or {}).get("all"), "| DEV :", after["dev"].get("all"))

    report = {
        "run": run_name,
        "smoke_test": args.smoke,
        "unapproved_data_used": unapproved_used,
        "publishable": not args.smoke and not unapproved_used,
        "train_corpus": {"snapshot": snapshot, "corpus_id": corpus.corpus_id, "n_chunks": len(chunks)},
        "dev_corpus": {"snapshot": dev_snapshot, "n_chunks": len(dev_chunks)},
        "split_method": split_method,
        "negative_sources": {"partition": args.negative_partition,
                             "allowed_doc_ids": sorted(allowed_docs) if allowed_docs is not None else None,
                             "excluded_validation_doc_ids": sorted(excluded_docs)},
        "base_model": spec.hf_id if not args.base_path else args.base_path,
        "config": json.loads(json.dumps(vars(args), default=str)),
        "data": {"pairs": len(pairs), "examples": len(examples), "skipped": skipped,
                 "train": len(train), "validation": len(val),
                 "train_groups": len({e.group for e in train}), "negatives": mining},
        "train_seconds": train_seconds,
        "device": "cuda" if cuda else "cpu",
        "before": before,
        "after": after,
        "model_dir": str(out_dir),
    }
    res_dir = args.results_dir / run_name
    res_dir.mkdir(parents=True, exist_ok=True)
    (res_dir / "report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Modèle : {out_dir}\nRapport : {res_dir / 'report.json'}")


if __name__ == "__main__":
    main()
