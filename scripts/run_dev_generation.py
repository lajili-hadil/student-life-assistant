"""Évaluation du générateur du membre 3 sur les questions DEV et de calibration.

Exemples :
    # sans modèle ni GPU : vérifie le contrat de bout en bout (CI, développement)
    python -m scripts.run_dev_generation --generator fake

    # LLM quantifié sur GPU, passages DEV précalculés + recherche dense pour la calibration
    python -m scripts.run_dev_generation --generator hf \
        --model Qwen/Qwen2.5-7B-Instruct --quant 4bit --retriever dense

Questions (par défaut) : DEV (24) et calibration approuvée v1_r2 (30, dont 15 refus proches).
Le jeu de test final n'est jamais lu par ce script.

Passages : top-k du fichier --passages (top-20 bge-m3 précalculé par le membre 1) ;
pour les questions absentes de ce fichier, recherche dense si --retriever dense,
sinon la question est ignorée et comptée dans config.json.

Sorties dans --out (défaut docs/results/dev_generation) :
    <tag>/resultats_dev.jsonl   réponses au format du contrat + métriques par question
    <tag>/metrics.json          métriques globales et par langue, refus, latence
    <tag>/config.json           configuration de l'exécution
    comparaison.md              une ligne par configuration exécutée
"""

from __future__ import annotations

import argparse
import json
import os
import re
import time
from pathlib import Path
from statistics import mean

from src.common.interfaces import MockRetriever
from src.common.schemas import Answer, Chunk, Passage
from src.generation import FakeGenerator

DEFAULT_QUESTIONS = (
    Path("data/evaluation/dev/questions_dev.jsonl"),
    Path("data/evaluation/calibration/v1_r2/calibration_core_gold_pages.jsonl"),
)
DEFAULT_PASSAGES = Path(
    "docs/results/dev_review_k20/bge-m3__cs300_ov50_ctx/resultats_dev.jsonl"
)
FORBIDDEN_DIR = "data/evaluation/test"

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

METRIC_KEYS = ("language_ok", "has_sources", "citations_ok", "refusal_ok", "supported",
               "valid_json")

_ARABIC = re.compile(r"[؀-ۿ]")
_LATIN = re.compile(r"[A-Za-zÀ-ÿ]")
# Marqueur de citation : [pN] (sortie du LLM) ou [N] (après renumérotation)
_CITATION_MARKER = re.compile(r"\[p?\d+\]")
_FR_WORDS = {"le", "la", "les", "des", "est", "et", "du", "une", "pour", "dans", "vous", "il"}
_EN_WORDS = {"the", "is", "and", "of", "to", "for", "in", "you", "a", "an", "be", "it"}


# --- Chargement ------------------------------------------------------------


def normalize_question(raw: dict) -> dict:
    """Ramène les formats DEV, calibration et démonstration à un seul format."""
    question = dict(raw)
    question["id"] = raw.get("qid") or raw.get("id")
    gold = raw.get("gold_pages")
    if gold is None and raw.get("source_id"):
        gold = [{"doc_id": raw["source_id"], "page": raw.get("page")}]
    question["gold_pages"] = gold or []
    question["answerable"] = bool(raw.get("answerable", True))
    return question


def load_questions(paths: list[Path] | None) -> list[dict]:
    """Charge les questions des fichiers JSONL, ou le petit jeu de démonstration."""
    files = [path for path in (paths or []) if path.exists()]
    if not files:
        return [normalize_question(question) for question in DEMO_QUESTIONS]
    questions: list[dict] = []
    for path in files:
        if FORBIDDEN_DIR in path.as_posix():
            raise SystemExit("Le jeu de test final ne sert pas au développement.")
        with open(path, encoding="utf-8") as handle:
            questions += [normalize_question(json.loads(line)) for line in handle if line.strip()]
    return questions


def passage_from_record(record: dict, language: str) -> Passage:
    """Construit un Passage à partir d'une ligne du top-k précalculé."""
    chunk = Chunk(
        chunk_id=record["chunk_id"],
        doc_id=record.get("source_id") or record.get("doc_id"),
        page=int(record["page"]),
        language=record.get("language") or language,
        text=record["text"],
        source_url=record.get("source_url"),
        file=record.get("file"),
        warning=record.get("warning"),
        title=record.get("title"),
        locator_kind=record.get("locator_kind"),
        locator=record.get("locator"),
    )
    return Passage(chunk=chunk, score=float(record.get("score", 0.0)), stage="dense")


def load_precomputed(path: Path | None) -> dict[str, list[dict]]:
    """question_id -> liste ordonnée des passages retrouvés."""
    if path is None or not path.exists():
        return {}
    with open(path, encoding="utf-8") as handle:
        rows = [json.loads(line) for line in handle if line.strip()]
    return {row["question_id"]: row["results"] for row in rows}


def build_passage_provider(args: argparse.Namespace, demo: bool):
    """Retourne une fonction question -> passages (ou None si indisponible)."""
    if demo:
        retriever = MockRetriever()
        return lambda q: retriever.retrieve(q["question"], q["language"], args.k)

    precomputed = load_precomputed(args.passages)
    dense = None
    if args.retriever == "dense":
        from src.retrieval.service import build_retriever

        dense = build_retriever(
            args.corpus_dir,
            model=os.getenv("EMBEDDING_MODEL") or "bge-m3",
            index_dir=os.getenv("INDEX_DIR") or None,
            snapshot=args.snapshot or None,
        )

    def provide(question: dict) -> list[Passage] | None:
        records = precomputed.get(question["id"])
        if records:
            return [passage_from_record(r, question["language"]) for r in records[: args.k]]
        if dense is not None:
            return dense.retrieve(question["question"], question["language"], args.k)
        return None

    return provide


def make_generator(args: argparse.Namespace):
    """Instancie le générateur demandé."""
    if args.generator == "fake":
        return FakeGenerator()
    from src.generation.generator import HFGenerator

    return HFGenerator(
        model_id=args.model,
        quant=args.quant,
        adapter=args.adapter,
        max_new_tokens=args.max_new_tokens,
        device=args.device,
    )


# --- Métriques -------------------------------------------------------------


def detect_language(text: str) -> str | None:
    """Détection légère fr/en/ar ; None quand le texte ne permet pas de trancher."""
    arabic, latin = len(_ARABIC.findall(text)), len(_LATIN.findall(text))
    if arabic + latin == 0:
        return None
    if arabic / (arabic + latin) > 0.5:
        return "ar"
    words = re.findall(r"[a-zà-ÿ]+", text.lower())
    fr, en = sum(w in _FR_WORDS for w in words), sum(w in _EN_WORDS for w in words)
    if fr == en:
        return None
    return "fr" if fr > en else "en"


def sentence_support(text: str) -> float:
    """Heuristique : part des phrases portant au moins un marqueur [pN] ou [N]."""
    sentences = [part for part in re.split(r"[.!?؟\n]", text)
                 if _CITATION_MARKER.sub("", part).strip()]
    if not sentences:
        return 0.0
    return sum(bool(_CITATION_MARKER.search(s)) for s in sentences) / len(sentences)


def is_valid_json(raw: str | None) -> bool | None:
    """La sortie brute du LLM est-elle un objet JSON ? None pour le générateur fake."""
    if raw is None:
        return None
    text = raw.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    try:
        return isinstance(json.loads(text), dict)
    except ValueError:
        return False


def evaluate_answer(answer: Answer, question: dict, passages: list[Passage],
                    raw: str | None = None) -> dict:
    """Métriques d'une réponse. Une métrique sans objet vaut None."""
    answerable = bool(question.get("answerable", True))
    detected = detect_language(answer.answer)
    language_ok = answer.language == question["language"] and detected in (
        question["language"], None)

    gold = {(g["doc_id"], g["page"]) for g in question.get("gold_pages") or []}
    cited = {(c.doc_id, c.page) for c in answer.sources}
    if answer.refused or not answerable:
        citations_ok = None
    elif gold:
        citations_ok = bool(cited & gold)
    else:
        valid_pages = {(p.chunk.doc_id, p.chunk.page) for p in passages}
        citations_ok = bool(cited) and cited <= valid_pages

    return {
        "language_ok": language_ok,
        "has_sources": bool(answer.sources),
        "citations_ok": citations_ok,
        "refusal_ok": answer.refused == (not answerable),
        "supported": None if answer.refused else sentence_support(answer.answer),
        "valid_json": is_valid_json(raw),
    }


def _mean(rows: list[dict], key: str) -> float | None:
    values = [row["metrics"].get(key) for row in rows]
    values = [float(v) for v in values if v is not None]
    return round(mean(values), 3) if values else None


def refusal_scores(rows: list[dict]) -> dict:
    """Précision et rappel du refus (positif = question sans réponse)."""
    refused = [row for row in rows if row.get("refused")]
    unanswerable = [row for row in rows if row.get("answerable") is False]
    hits = [row for row in refused if row.get("answerable") is False]
    return {
        "precision": round(len(hits) / len(refused), 3) if refused else None,
        "recall": round(len(hits) / len(unanswerable), 3) if unanswerable else None,
        "n_unanswerable": len(unanswerable),
    }


def summarize(rows: list[dict]) -> dict:
    """Agrège les métriques globalement et par langue, avec refus et latence."""
    summary: dict = {}
    groups = {lang: [r for r in rows if r["language"] == lang]
              for lang in sorted({r["language"] for r in rows})}
    groups["all"] = rows
    for name, subset in groups.items():
        summary[name] = {key: _mean(subset, key) for key in METRIC_KEYS} | {"n": len(subset)}
        if any("answerable" in r for r in subset):
            summary[name]["refusal"] = refusal_scores(subset)

    latencies = sorted(row["latency_ms"] for row in rows)
    p50 = latencies[len(latencies) // 2]
    p95 = latencies[min(len(latencies) - 1, int(0.95 * len(latencies)))]
    summary["latency_ms"] = {"mean": round(mean(latencies), 1), "p50": round(p50, 1),
                             "p95": round(p95, 1)}
    return summary


TABLE_HEAD = ("| Configuration | n | langue OK | citations OK | refus OK | refus P / R "
              "| JSON valide | phrases avec marqueur (heuristique) | p50 (ms) | p95 (ms) |")


def comparison_row(name: str, summary: dict) -> str:
    all_metrics = summary["all"]
    refusal = all_metrics.get("refusal") or {}
    return (
        f"| {name} | {all_metrics['n']} | {all_metrics['language_ok']} "
        f"| {all_metrics['citations_ok']} | {all_metrics['refusal_ok']} "
        f"| {refusal.get('precision')} / {refusal.get('recall')} "
        f"| {all_metrics['valid_json']} | {all_metrics['supported']} "
        f"| {summary['latency_ms'].get('p50')} | {summary['latency_ms']['p95']} |"
    )


def comparison_table(name: str, summary: dict) -> str:
    """Tableau Markdown d'une configuration."""
    return "\n".join([TABLE_HEAD, "|---|" + "---|" * 9, comparison_row(name, summary)])


def update_comparison(out: Path) -> str:
    """Réécrit comparaison.md avec une ligne par configuration présente dans out."""
    lines = [TABLE_HEAD, "|---|" + "---|" * 9]
    for metrics_file in sorted(out.glob("*/metrics.json")):
        summary = json.loads(metrics_file.read_text(encoding="utf-8"))
        if "all" in summary and "p50" in summary.get("latency_ms", {}):
            lines.append(comparison_row(metrics_file.parent.name, summary))
    text = (
        "# Génération : questions DEV et calibration\n\n"
        "Métriques globales ; le détail par langue (fr, en, ar) est dans chaque metrics.json. "
        "Refus P / R : précision et rappel sur les questions sans réponse.\n\n"
        + "\n".join(lines) + "\n"
    )
    (out / "comparaison.md").write_text(text, encoding="utf-8")
    return text


# --- Exécution -------------------------------------------------------------


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--questions", type=Path, nargs="*", default=list(DEFAULT_QUESTIONS),
                        help="fichiers JSONL de questions (DEV, calibration)")
    parser.add_argument("--demo", action="store_true",
                        help="6 questions de démonstration et MockRetriever")
    parser.add_argument("--passages", type=Path, default=DEFAULT_PASSAGES,
                        help="top-k précalculé (resultats_dev.jsonl du membre 1)")
    parser.add_argument("--retriever", choices=["none", "dense"], default="none",
                        help="dense : recherche bge-m3 pour les questions sans passages")
    parser.add_argument("--corpus-dir", default="data")
    parser.add_argument("--snapshot", default="core",
                        help="snapshot du corpus pour la recherche dense (core, review)")
    parser.add_argument("--generator", choices=["fake", "hf"], default="fake")
    parser.add_argument("--model", default=None, help="identifiant Hugging Face (mode hf)")
    parser.add_argument("--adapter", default=None,
                        help="adaptateur LoRA à charger sur le modèle (extension QLoRA)")
    parser.add_argument("--quant", choices=["4bit", "8bit", "fp16"], default="4bit")
    parser.add_argument("--no-4bit", action="store_true", help="alias de --quant fp16")
    parser.add_argument("--max-new-tokens", type=int, default=256)
    parser.add_argument("--device", default=None, help="cuda, cpu… (auto par défaut)")
    parser.add_argument("--k", type=int, default=5)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--out", type=Path, default=Path("docs/results/dev_generation"))
    parser.add_argument("--suffix", default="",
                        help="texte ajouté à la fin du tag de l'exécution (ex. __prompt_v2)")
    args = parser.parse_args()
    if args.no_4bit:
        args.quant = "fp16"

    try:
        import torch

        torch.manual_seed(args.seed)
    except ImportError:
        pass

    demo = args.demo or not any(path.exists() for path in args.questions)
    questions = load_questions(None if demo else args.questions)
    passages_for = build_passage_provider(args, demo)
    generator = make_generator(args)

    rows: list[dict] = []
    skipped: list[str] = []
    for question in questions:
        passages = passages_for(question)
        if passages is None:
            skipped.append(question["id"])
            continue
        start = time.perf_counter()
        answer = generator.generate(question["question"], question["language"], passages, [])
        latency = (time.perf_counter() - start) * 1000
        raw = getattr(generator, "last_raw", None)
        rows.append({
            "question_id": question["id"],
            "language": question["language"],
            "answerable": question["answerable"],
            "refused": answer.refused,
            "question": question["question"],
            "answer": answer.model_dump(mode="json"),
            "raw_output": raw,
            "metrics": evaluate_answer(answer, question, passages, raw),
            "latency_ms": round(latency, 1),
        })
    if not rows:
        raise SystemExit("Aucune question avec passages : utiliser --retriever dense.")

    summary = summarize(rows)
    name = args.model or getattr(generator, "name", args.generator)
    suffix = f"__{args.quant}" if args.generator == "hf" else ""
    tag = f"gen_{args.generator}__{name.replace('/', '_')}{suffix}" + ("__demo" if demo else "") + args.suffix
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
        "quant": args.quant if args.generator == "hf" else None,
        "adapter": args.adapter,
        "max_new_tokens": args.max_new_tokens,
        "k": args.k,
        "seed": args.seed,
        "questions": [] if demo else [p.as_posix() for p in args.questions],
        "passages": None if demo else args.passages.as_posix(),
        "retriever": args.retriever,
        "snapshot": args.snapshot if args.retriever == "dense" else None,
        "n_questions": len(rows),
        "skipped_without_passages": skipped,
    }
    (run_dir / "config.json").write_text(
        json.dumps(config, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    update_comparison(args.out)
    print(comparison_table(tag, summary))
    if skipped:
        print(f"{len(skipped)} questions sans passages ignorées (voir config.json).")


if __name__ == "__main__":
    main()
