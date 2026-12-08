"""Construction des exemples supervisés pour l'adaptation QLoRA du LLM (membre 3).

Source : lot approuvé par le membre 4 (data/training/answer_terms_v1_2026-12-06),
60 questions train et 15 validation, FR/EN/AR, sur les plans d'études (DOC009 à DOC013).
Ces documents sont distincts de ceux des questions DEV et de calibration (DOC002,
DOC003...), ce qui sépare entraînement et évaluation par document source.

Pour chaque question approuvée, deux exemples au format du prompt v2 :
- réponse citée : le passage positif est mélangé à des passages sans la réponse ;
  la cible est la réponse de référence terminée par son marqueur [pN] ;
- refus : uniquement des passages hors des pages gold et des pages alternatives ;
  la cible est un refus.

Usage :
    python -m training.llm_lora.build_examples --out data/training/llm_lora
"""

from __future__ import annotations

import argparse
import json
import random
from pathlib import Path

from src.common.refusal import refusal_message
from src.common.schemas import Chunk, Passage
from src.generation.prompts import build_messages

DATA_DIR = Path("data/training/answer_terms_v1_2026-12-06")
SPLITS = {"train": "train_synthetic_DRAFT.jsonl", "validation": "validation_synthetic_DRAFT.jsonl"}
K = 5


def read_jsonl(path: Path) -> list[dict]:
    with open(path, encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def load_chunks(data_dir: Path) -> dict[str, Chunk]:
    rows = read_jsonl(data_dir / "chunks_snapshot.jsonl")
    return {row["chunk_id"]: Chunk(**{k: row[k] for k in
                                      ("chunk_id", "doc_id", "page", "language", "text")})
            for row in rows}


def answer_pages(question: dict) -> set[tuple[str, int]]:
    """Pages qui contiennent la réponse : gold et pages alternatives."""
    pages = {(g["doc_id"], int(g["page"])) for g in question.get("gold_pages") or []}
    for alt in question.get("alternative_supporting_pages") or []:
        if isinstance(alt, dict) and "doc_id" in alt and "page" in alt:
            pages.add((alt["doc_id"], int(alt["page"])))
    return pages


def mentions_answer(chunk: Chunk, question: dict) -> bool:
    """Le passage cite-t-il le terme attendu ou l'un de ses alias ?"""
    terms = [question.get("expected_term") or ""] + list(question.get("answer_aliases") or [])
    text = chunk.text.lower()
    return any(term and term.lower() in text for term in terms)


def target_json(answer: str, language: str, sources: list[str], refused: bool) -> str:
    return json.dumps({"answer": answer, "language": language, "sources": sources,
                       "confidence": 0.2 if refused else 0.9, "refused": refused},
                      ensure_ascii=False)


def make_example(question: dict, passages: list[Chunk], target: str, kind: str) -> dict:
    wrapped = [Passage(chunk=c, score=1.0, stage="rerank") for c in passages]
    messages = build_messages(question["question"], question["language"], wrapped, [])
    return {"qid": question["qid"], "kind": kind, "language": question["language"],
            "messages": messages + [{"role": "assistant", "content": target}]}


def build_for_question(question: dict, chunks: dict[str, Chunk], positive_id: str,
                       rng: random.Random) -> list[dict]:
    """Un exemple de réponse citée et un exemple de refus pour une question."""
    if not question.get("approved_for_training"):
        raise SystemExit(f"{question['qid']} n'est pas approuvée pour l'entraînement.")
    with_answer = answer_pages(question)
    negatives = [c for c in chunks.values()
                 if (c.doc_id, c.page) not in with_answer and not mentions_answer(c, question)]
    rng.shuffle(negatives)
    examples: list[dict] = []

    positive = chunks[positive_id]
    passages = [positive] + negatives[: K - 1]
    rng.shuffle(passages)
    marker = f"p{passages.index(positive) + 1}"
    answer = question["reference_answer"].rstrip().rstrip(".") + f" [{marker}]."
    examples.append(make_example(
        question, passages, target_json(answer, question["language"], [marker], False),
        "answer"))

    if len(negatives) >= 2:
        examples.append(make_example(
            question, negatives[:K],
            target_json(refusal_message(question["language"]), question["language"], [], True),
            "refusal"))
    return examples


def build(data_dir: Path, seed: int = 42) -> dict[str, list[dict]]:
    chunks = load_chunks(data_dir)
    rng = random.Random(seed)
    out: dict[str, list[dict]] = {}
    for split, name in SPLITS.items():
        questions = read_jsonl(data_dir / name)
        pairs = {row["qid"]: row["pair"]
                 for row in read_jsonl(data_dir / name.replace("synthetic", "pairs_mapped"))}
        out[split] = [example for q in questions
                      for example in build_for_question(q, chunks,
                                                        pairs[q["qid"]]["positive_chunk_id"], rng)]
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--data-dir", type=Path, default=DATA_DIR)
    parser.add_argument("--out", type=Path, default=Path("data/training/llm_lora"))
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    args.out.mkdir(parents=True, exist_ok=True)
    for split, examples in build(args.data_dir, args.seed).items():
        path = args.out / f"{split}.jsonl"
        with open(path, "w", encoding="utf-8") as handle:
            handle.writelines(json.dumps(e, ensure_ascii=False) + "\n" for e in examples)
        kinds = {k: sum(e["kind"] == k for e in examples) for k in ("answer", "refusal")}
        print(f"{split}: {len(examples)} exemples {kinds} -> {path}")


if __name__ == "__main__":
    main()
