"""Construit (ou vérifie) l'index de recherche et pose une question de test.

    python -m scripts.build_index --corpus data/raw/handoff_membre1 --out data/index/bge-m3 \
        --question "Quels documents remettre après le stage ?"
"""

from __future__ import annotations

import argparse
import time

from src.retrieval.service import (
    DEFAULT_CHUNK_SIZE,
    DEFAULT_MODEL,
    DEFAULT_OVERLAP,
    build_retriever,
)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--corpus", required=True)
    ap.add_argument("--out", required=True, help="dossier de l'index (ex. data/index/bge-m3)")
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--model-path", default=None, help="modèle affiné local (optionnel)")
    ap.add_argument("--chunk-size", type=int, default=DEFAULT_CHUNK_SIZE)
    ap.add_argument("--overlap", type=int, default=DEFAULT_OVERLAP)
    ap.add_argument("--device", default=None)
    ap.add_argument("--snapshot", default=None, help="core, review (défaut : sources index_default)")
    ap.add_argument("--question", default=None)
    args = ap.parse_args()

    t0 = time.perf_counter()
    retriever = build_retriever(args.corpus, args.model, args.chunk_size, args.overlap,
                                index_dir=args.out, device=args.device, model_path=args.model_path,
                                snapshot=args.snapshot)
    print(f"Index prêt ({retriever.corpus_id}) : {len(retriever.chunks)} chunks, {time.perf_counter() - t0:.1f} s → {args.out}")
    if args.question:
        for p in retriever.retrieve(args.question, k=3):
            print(f"  {p.score:.3f}  {p.chunk.chunk_id}  {p.chunk.text[:90]!r}")


if __name__ == "__main__":
    main()
