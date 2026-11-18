"""Fine-tuning contrastif du modèle d'embeddings (membre 1).

Perte : MultipleNegativesRankingLoss (InfoNCE) avec négatifs du batch + négatifs difficiles.
Le batch sampler NO_DUPLICATES évite qu'un même passage serve à la fois de positif et de
négatif dans un batch (fréquent ici : beaucoup de questions partagent le même passage).

Exemples :
    # vérifier que tout tourne (paires factices, pas de résultats publiables)
    python -m training.embeddings.train_contrastive --pack data/raw/handoff_membre1 --smoke

    # vrai entraînement, avec les paires du membre 4 (Colab, GPU)
    python -m training.embeddings.train_contrastive --pack data/raw/handoff_membre1 \
        --pairs data/processed/train_pairs.jsonl --base bge-m3 --epochs 2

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
from src.ingestion.loader import load_dev_questions, load_pages
from src.retrieval.embedders import SentenceTransformerEmbedder
from src.retrieval.retriever import DenseRetriever, index_text, to_contract
from training.embeddings.data import (
    as_eval_questions,
    build_examples,
    group_split,
    load_pairs,
    mine_hard_negatives,
    smoke_pairs,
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


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pack", type=Path, required=True, help="dossier handoff_membre1 (corpus + DEV)")
    ap.add_argument("--pairs", type=Path, help="paires d'entraînement (format du membre 4)")
    ap.add_argument("--smoke", action="store_true", help="paires factices pour tester le script")
    ap.add_argument("--base", default="bge-m3", help="clé (bge-m3, e5-base…) ou id Hugging Face")
    ap.add_argument("--base-path", default=None, help="chemin local du modèle de base (optionnel)")
    ap.add_argument("--chunk-size", type=int, default=120)
    ap.add_argument("--overlap", type=int, default=30)
    ap.add_argument("--no-context", action="store_true", help="indexer sans titre de contexte")
    ap.add_argument("--hard-negatives", type=int, default=1)
    ap.add_argument("--dup-threshold", type=float, default=0.5,
                    help="Jaccard au-delà duquel un négatif est considéré comme doublon du positif")
    ap.add_argument("--val-ratio", type=float, default=0.2)
    ap.add_argument("--epochs", type=int, default=2)
    ap.add_argument("--batch-size", type=int, default=16)
    ap.add_argument("--lr", type=float, default=1e-5)
    ap.add_argument("--max-seq-length", type=int, default=256)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--run-name", default=None)
    ap.add_argument("--models-dir", type=Path, default=Path("models"))
    ap.add_argument("--results-dir", type=Path, default=Path("docs/results/finetune"))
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

    # 1. Corpus et données
    chunks = build_chunks(load_pages(args.pack), args.chunk_size, args.overlap)
    pairs = smoke_pairs(chunks) if args.smoke else load_pairs(args.pairs)
    examples, skipped = build_examples(pairs, chunks)
    train, val = group_split(examples, args.val_ratio, args.seed)
    print(f"{len(examples)} exemples ({len(skipped)} ignorés) → train {len(train)}, validation {len(val)}")
    for s in skipped[:10]:
        print("   ignoré :", s)
    if not train:
        raise SystemExit("Aucun exemple d'entraînement.")

    # 2. Modèle de base
    base = SentenceTransformerEmbedder(args.base, model_path=args.base_path)
    base.model.max_seq_length = args.max_seq_length
    spec = base.spec

    dev = load_dev_questions(args.pack)
    before = {"validation": score(base, chunks, as_eval_questions(val), use_context) if val else None,
              "dev": score(base, chunks, dev, use_context)}
    print("Avant — validation :", (before["validation"] or {}).get("all"), "| DEV :", before["dev"].get("all"))

    # 3. Négatifs difficiles extraits avec le modèle de base
    mining = mine_hard_negatives(train, DenseRetriever(base, chunks, use_context),
                                 n=args.hard_negatives, dup_threshold=args.dup_threshold, seed=args.seed)
    print("Négatifs :", mining)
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
             "dev": score(tuned, chunks, dev, use_context)}
    print("Après — validation :", (after["validation"] or {}).get("all"), "| DEV :", after["dev"].get("all"))

    report = {
        "run": run_name,
        "smoke_test": args.smoke,
        "base_model": spec.hf_id if not args.base_path else args.base_path,
        "config": {k: (str(v) if isinstance(v, Path) else v) for k, v in vars(args).items()},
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
