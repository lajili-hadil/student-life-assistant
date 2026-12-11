"""Audit question leakage and a fixed BM25 diagnostic; never trains or approves rows."""

import argparse
import json
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]
CODE_ROOT = ROOT if (ROOT / "src").is_dir() else ROOT / "github_student_life_assistant"
sys.path.insert(0, str(CODE_ROOT))

from synthetic_quality import contains_term, latin_letters, surface_issues

from src.ingestion.chunking import build_chunks
from src.ingestion.loader import load_corpus
from src.retrieval.retriever import BM25Retriever
from training.embeddings.data import build_examples

DATA = ROOT / "data"


def readl(path):
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def surface_summary(rows, definitions):
    counts = Counter()
    for original in rows:
        row = dict(original)
        if "answer_aliases" not in row:
            parts = row["qid"].split("-")
            row["answer_aliases"] = definitions[parts[1]][int(parts[2]) - 1][
                "answer_aliases"
            ]
        counts.update(surface_issues(row))
    return {
        name: counts[name]
        for name in (
            "document_hint",
            "answer_named_in_question",
            "latin_in_arabic_question",
            "latin_in_arabic_answer",
        )
    }


def diagnostic(rows, accepted, chunks):
    retriever = BM25Retriever(chunks, use_context=True)
    groups = defaultdict(list)
    for row in rows:
        gold = {(page["doc_id"], page["page"]) for page in accepted[row["qid"]]}
        result = retriever.retrieve(row["question"], row["language"], k=len(chunks))
        first_rank = next(
            (
                i
                for i, passage in enumerate(result, 1)
                if (passage.chunk.doc_id, passage.chunk.page) in gold
            ),
            None,
        )
        metrics = {
            "hit@1": float(first_rank == 1),
            "mrr@10": 1 / first_rank if first_rank and first_rank <= 10 else 0.0,
            "zero_top_score": int(not result or result[0].score == 0),
        }
        for key in (row["split"] + "/all", row["split"] + "/" + row["language"]):
            groups[key].append(metrics)
    return {
        key: {
            "n": len(values),
            "hit@1": mean(value["hit@1"] for value in values),
            "mrr@10": mean(value["mrr@10"] for value in values),
            "zero_top_score_count": sum(value["zero_top_score"] for value in values),
        }
        for key, values in groups.items()
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--before-archive", type=Path)
    parser.add_argument(
        "--before-ref",
        help="Read the previous version from Git, e.g. 205d523; no archive needed.",
    )
    args = parser.parse_args()
    rows = readl(DATA / "training/train_synthetic_DRAFT.jsonl") + readl(
        DATA / "training/validation_synthetic_DRAFT.jsonl"
    )
    definitions = json.loads(
        Path(__file__).with_name("synthetic_rewrites.json").read_text(encoding="utf-8")
    )
    corpus = load_corpus(DATA, source_ids=list(definitions))
    chunks = build_chunks(corpus.pages, chunk_size=300, overlap=50)
    accepted = {
        row["qid"]: row["gold_pages"] + row["alternative_supporting_pages"]
        for row in rows
    }
    report = {
        "date": "2026-11-24",
        "dataset_version": "2026-11-24-v2",
        "after_surface": surface_summary(rows, definitions),
        "count": len(rows),
        "by_split_language": dict(
            Counter(row["split"] + "/" + row["language"] for row in rows)
        ),
        "all_approval_flags_false": all(
            row["approved_for_training"] is False for row in rows
        ),
        "arabic_questions_and_answers_latin_free": all(
            not latin_letters(row["question"] + row["reference_answer"])
            for row in rows
            if row["language"] == "ar"
        ),
        "retrieval_collection": {
            "doc_ids": list(definitions),
            "pages": len(corpus.pages),
            "chunks": len(chunks),
            "chunk_size_words": 300,
            "overlap_words": 50,
            "context_in_index": True,
            "validation_only_single_document_index": False,
        },
        "after_bm25": diagnostic(rows, accepted, chunks),
        "benchmark_gold_policy": "Same equivalence-aware gold pages for before/after; additional explicit occurrences outside the row's split are accepted only in this diagnostic, not added to train pairs.",
        "interpretation": "Fixed lexical sanity check, not a model-selection result. Arabic zero-score ties are not semantic success. Fifteen validation questions cover only five fact slots from one source. No goal of reaching a chosen lower score; no fine-tuning executed.",
    }
    assert report["all_approval_flags_false"]
    assert not any(report["after_surface"].values())
    if args.before_archive and args.before_ref:
        raise ValueError("Choose a before archive or a Git ref, not both.")
    if args.before_archive or args.before_ref:
        before = []
        if args.before_ref:
            for split in ("train", "validation"):
                payload = subprocess.check_output(
                    [
                        "git",
                        "show",
                        args.before_ref
                        + f":data/training/{split}_synthetic_DRAFT.jsonl",
                    ],
                    cwd=ROOT,
                ).decode("utf-8")
                before += [
                    json.loads(line) for line in payload.splitlines() if line.strip()
                ]
            report["before_git_ref"] = args.before_ref
        else:
            with ZipFile(args.before_archive) as archive:
                for split in ("train", "validation"):
                    before += [
                        json.loads(line)
                        for line in archive.read(
                            f"data/training/{split}_synthetic_DRAFT.jsonl"
                        )
                        .decode("utf-8")
                        .splitlines()
                        if line.strip()
                    ]
        assert {row["qid"] for row in before} == {row["qid"] for row in rows}
        report["before_surface"] = surface_summary(before, definitions)
        report["before_bm25"] = diagnostic(before, accepted, chunks)
    rejected, skipped = build_examples(rows, chunks)
    assert not rejected and len(skipped) == 75
    preview, failed = build_examples(rows, chunks, include_unapproved=True)
    assert len(preview) == 75 and not failed
    report["hadil_loader_smoke"] = {
        "default_accepted": 0,
        "default_skipped_unapproved": 75,
        "explicit_preview_mapped": 75,
        "training_executed": False,
    }
    chunk_lookup = {
        chunk["chunk_id"]: chunk
        for chunk in readl(DATA / "training/chunks_snapshot.jsonl")
    }
    by_id = {row["qid"]: row for row in rows}
    for split in ("train", "validation"):
        for mapped in readl(DATA / f"training/{split}_pairs_mapped_DRAFT.jsonl"):
            question = by_id[mapped["qid"]]
            gold = {(page["doc_id"], page["page"]) for page in question["gold_pages"]}
            for chunk_id in mapped["pair"]["hard_negative_chunk_ids"]:
                chunk = chunk_lookup[chunk_id]
                assert (chunk["doc_id"], chunk["page"]) not in gold
                assert not contains_term(chunk["text"], question["expected_term"])
    report["hard_negatives_exclude_known_positives"] = True
    out = ROOT / "docs/results/synthetic_hadil_2026-11-24"
    out.mkdir(parents=True, exist_ok=True)
    (out / "audit.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    lines = [
        "# Revue du synthétique après le retour de Hadil",
        "",
        "Les 75 questions ont été reformulées sans préfixe documentaire ni terme-réponse nommé. Les 25 questions arabes et leurs réponses sont entièrement en arabe ; les preuves originales restent en français. Les identifiants et la séparation de génération train/validation sont conservés. Toutes les approbations restent à false.",
        "",
        "Les noms présents dans plusieurs sources ont plusieurs pages positives dans leur split. Aucun chunk de ces pages ne sert de négatif. Les équivalences de l'autre split sont signalées pour l'audit, sans réutilisation dans l'entraînement.",
        "",
        "## Contrôles de surface",
        "",
        "| Problème | Avant | Après |",
        "|---|---:|---:|",
    ]
    for key in report["after_surface"]:
        lines.append(
            f"| {key} | {report.get('before_surface', {}).get(key, 'non mesuré')} | {report['after_surface'][key]} |"
        )
    lines += [
        "",
        "Le détecteur vérifie aussi les alias traduits : son décompte avant correction peut différer des 14 cas repérés manuellement par Hadil.",
        "",
        "## Diagnostic lexical fixe",
        "",
        "Recherche sur les cinq documents, avec le même index et les mêmes pages positives avant/après. Les paramètres n'ont pas été choisis sur ces scores. Un index contenant le seul document de validation rendrait tout Hit@1 trivial ; il n'est pas utilisé ici.",
        "",
        "| Validation | Hit@1 avant | Hit@1 après | MRR@10 avant | MRR@10 après | Meilleur score nul après |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for lang in ("fr", "en", "ar"):
        key = "validation/" + lang
        before = report.get("before_bm25", {}).get(key, {})
        after = report["after_bm25"][key]
        lines.append(
            f"| {lang} | {before.get('hit@1', 'non mesuré')} | {after['hit@1']:.3f} | {before.get('mrr@10', 'non mesuré')} | {after['mrr@10']:.3f} | {after['zero_top_score_count']}/{after['n']} |"
        )
    lines += [
        "",
        report["interpretation"],
        "",
        "Compatibilité avec le loader de Hadil : 75 lignes ignorées par défaut car non approuvées ; 75 lignes mappables en aperçu explicite. Aucun entraînement ni approbation humaine n'a été exécuté. Les noms des disciplines et outils dans les sources ne suffisent pas à garantir tous les détails pédagogiques suggérés par une question : la revue sémantique finale reste nécessaire.",
    ]
    (out / "REVUE_SYNTHETIQUE.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                "after_surface": report["after_surface"],
                "hadil_loader_smoke": report["hadil_loader_smoke"],
                "after_validation": {
                    lang: report["after_bm25"]["validation/" + lang]
                    for lang in ("fr", "en", "ar")
                },
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
