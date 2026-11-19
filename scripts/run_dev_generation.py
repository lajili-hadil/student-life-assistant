"""Baseline de génération du membre 3 sur les questions de développement.

Exemples :
    # sans modèle ni données, pour vérifier le contrat de bout en bout
    python -m scripts.run_dev_generation --generator fake

    # avec le pack du membre 4 et un LLM quantifié (GPU)
    python -m scripts.run_dev_generation --pack data/raw/handoff_membre3 \
        --generator hf --model Qwen/Qwen2.5-7B-Instruct

Sorties dans --out (défaut docs/results/dev_generation) :
    resultats_dev.jsonl   réponses au format du contrat + métriques par question
    metrics.json          taux par langue et latence
    config.json           configuration de l'exécution
    comparaison.md        tableau récapitulatif
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path
from statistics import mean

from src.common.interfaces import MockRetriever
from src.common.schemas import Answer, Passage
from src.generation import FakeGenerator
from src.ingestion.chunking import build_chunks
from src.ingestion.loader import load_dev_questions, load_pages

DEMO_QUESTIONS: list[dict] = [
    {"id": "DEMO-FR-01", "question": "Comment s'inscrire ?", "language": "fr",
     "answerable": True, "source_id": "DOC002", "page": 3},
    {"id": "DEMO-FR-02", "question": "Quelle est la date limite des bourses ?", "language": "fr",
     "answerable": True, "source_id": "DOC003", "page": 1},
    {"id": "DEMO-EN-01", "question": "How do I register?", "language": "en",
     "answerable": True, "source_id": "DOC002", "page": 3},
    {"id": "DEMO-EN-02", "question": "What is the 2027 housing deadline?", "language": "en",
     "answerable": False, "source_id": None, "page": None},
    {"id": "DEMO-AR-01", "question": "كيف أقدم طلب المنحة؟", "language": "ar",
     "answerable": True, "source_id": "DOC003", "page": 1},
    {"id": "DEMO-AR-02", "question": "ما هو موعد التسجيل؟", "language": "ar",
     "answerable": True, "source_id": "DOC002", "page": 3},
]

METRIC_KEYS = ("language_ok", "has_sources", "citations_ok", "refusal_ok", "supported")


def load_questions(pack: Path | None) -> list[dict]:
    """Charge les questions du pack M4, ou un petit jeu de démonstration."""
    if pack is None:
        return [dict(question) for question in DEMO_QUESTIONS]
    return load_dev_questions(pack)


def lexical_passages(chunks: list, query: str, k: int) -> list[Passage]:
    """Sélecteur lexical simplifié pour le développement, sans dépendance."""
    tokens = {token for token in query.lower().split() if len(token) > 2}
    ranked: list[Passage] = []
    for chunk in chunks:
        words = set(chunk.text.lower().split())
        score = len(tokens & words) / len(tokens) if tokens else 0.0
        ranked.append(Passage(chunk=chunk, score=score, stage="dense"))
    ranked.sort(key=lambda passage: passage.score, reverse=True)
    return ranked[:k]


def build_passage_provider(pack: Path | None, k: int):
    """Retourne une fonction (question, langue) -> passages."""
    if pack is None:
        retriever = MockRetriever()
        return lambda query, language: retriever.retrieve(query, language, k)
    chunks = build_chunks(load_pages(pack))
    return lambda query, language: lexical_passages(chunks, query, k)


def make_generator(args: argparse.Namespace):
    """Instancie le générateur demandé."""
    if args.generator == "fake":
        return FakeGenerator()
    from src.generation.generator import HFGenerator

    return HFGenerator(
        model_id=args.model,
        load_in_4bit=not args.no_4bit,
        max_new_tokens=args.max_new_tokens,
        device=args.device,
    )


def sentence_support(text: str) -> float:
    """Heuristique de dev : part des phrases portant au moins un marqueur [pN]."""
    sentences = [part for part in text.replace("\n", " ").split(".") if part.strip()]
    if not sentences:
        return 0.0
    return sum("[p" in sentence for sentence in sentences) / len(sentences)


def evaluate_answer(answer: Answer, question: dict, passages: list[Passage]) -> dict:
    """Calcule les métriques primaires d'une réponse."""
    valid_pages = {(passage.chunk.doc_id, passage.chunk.page) for passage in passages}
    citations_ok = bool(answer.sources) and all(
        (citation.doc_id, citation.page) in valid_pages for citation in answer.sources
    )
    answerable = bool(question.get("answerable", True))
    return {
        "language_ok": answer.language == question["language"],
        "has_sources": bool(answer.sources),
        "citations_ok": citations_ok,
        "refusal_ok": answer.refused == (not answerable),
        "supported": sentence_support(answer.answer),
    }


def summarize(rows: list[dict]) -> dict:
    """Agrège les métriques par langue et calcule la latence."""
    summary: dict = {}
    languages = sorted({row["language"] for row in rows})
    for language in languages:
        subset = [row for row in rows if row["language"] == language]
        summary[language] = {
            key: round(mean(row["metrics"][key] for row in subset), 3) for key in METRIC_KEYS
        } | {"n": len(subset)}
    summary["all"] = {
        key: round(mean(row["metrics"][key] for row in rows), 3) for key in METRIC_KEYS
    } | {"n": len(rows)}

    latencies = sorted(row["latency_ms"] for row in rows)
    p95 = latencies[min(len(latencies) - 1, int(0.95 * len(latencies)))]
    summary["latency_ms"] = {"mean": round(mean(latencies), 1), "p95": round(p95, 1)}
    return summary


def comparison_table(name: str, summary: dict) -> str:
    """Tableau Markdown récapitulatif."""
    head = ("| Configuration | n | langue OK | citations OK | refus OK "
            "| phrases soutenues | p95 (ms) |")
    all_metrics = summary["all"]
    row = (
        f"| {name} | {all_metrics['n']} | {all_metrics['language_ok']} "
        f"| {all_metrics['citations_ok']} | {all_metrics['refusal_ok']} "
        f"| {all_metrics['supported']} | {summary['latency_ms']['p95']} |"
    )
    return "\n".join([head, "|---|" + "---|" * 6, row])


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--pack", type=Path, help="dossier handoff_membre3 (optionnel)")
    parser.add_argument("--generator", choices=["fake", "hf"], default="fake")
    parser.add_argument("--model", default=None, help="identifiant Hugging Face (mode hf)")
    parser.add_argument("--no-4bit", action="store_true", help="désactive la quantification")
    parser.add_argument("--max-new-tokens", type=int, default=256)
    parser.add_argument("--device", default=None, help="cuda, cpu… (auto par défaut)")
    parser.add_argument("--k", type=int, default=5)
    parser.add_argument("--out", type=Path, default=Path("docs/results/dev_generation"))
    args = parser.parse_args()

    questions = load_questions(args.pack)
    passages_for = build_passage_provider(args.pack, args.k)
    generator = make_generator(args)

    rows: list[dict] = []
    for question in questions:
        start = time.perf_counter()
        passages = passages_for(question["question"], question["language"])
        answer = generator.generate(question["question"], question["language"], passages, [])
        latency = (time.perf_counter() - start) * 1000
        rows.append({
            "question_id": question["id"],
            "language": question["language"],
            "answerable": question.get("answerable", True),
            "answer": answer.model_dump(mode="json"),
            "metrics": evaluate_answer(answer, question, passages),
            "latency_ms": round(latency, 1),
        })

    summary = summarize(rows)
    name = args.model or getattr(generator, "name", args.generator)
    tag = f"gen_{args.generator}__{name.replace('/', '_')}"
    run_dir = args.out / tag
    run_dir.mkdir(parents=True, exist_ok=True)

    with open(run_dir / "resultats_dev.jsonl", "w", encoding="utf-8") as handle:
        handle.writelines(
            json.dumps(row, ensure_ascii=False, default=str) + "\n" for row in rows
        )
    (run_dir / "metrics.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    config = {
        "generator": args.generator,
        "model": name,
        "load_in_4bit": not args.no_4bit,
        "max_new_tokens": args.max_new_tokens,
        "k": args.k,
        "pack": str(args.pack) if args.pack else None,
        "n_questions": len(questions),
    }
    (run_dir / "config.json").write_text(
        json.dumps(config, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    table = comparison_table(tag, summary)
    note = ""
    if args.pack is None:
        note = (
            "\n\nJeu de démonstration : le `MockRetriever` renvoie toujours un passage. "
            "Le refus sur la question sans réponse ne peut donc pas être reproduit, "
            "et le taux de phrases soutenues ne mesure que la présence des marqueurs. "
            "Ces chiffres valident le contrat, pas la qualité du modèle.\n"
        )
    (args.out / "comparaison.md").write_text(
        "# Génération — questions de développement\n\n" + table + note, encoding="utf-8"
    )
    print(table)


if __name__ == "__main__":
    main()
