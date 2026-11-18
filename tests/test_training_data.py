"""Tests de la préparation des données de fine-tuning (sans torch)."""

from src.ingestion.chunking import build_chunks
from src.ingestion.loader import Page
from src.retrieval.embedders import HashingEmbedder
from src.retrieval.retriever import DenseRetriever
from training.embeddings.data import (
    build_examples,
    group_split,
    is_false_negative,
    match_positive,
    mine_hard_negatives,
)

STEPS = ("1. Remplir la fiche d’accord.\n2. Transmettre la demande et la fiche à l’entreprise.\n"
         "3. Présenter la fiche d’accord à l’ESPRIM.\n4. Récupérer la fiche d’affectation.")


def corpus():
    return build_chunks([
        Page("STAGE", 3, "INSTRUCTIONS POUR LES STAGES\n" + STEPS + "\n5. Remettre le rapport de stage."),
        Page("PFE", 1, "INSTRUCTIONS POUR LES PFE\n" + STEPS.replace("fiche d’accord", "fiche d’accord de PFE")),
        Page("FORM", 2, "FICHE DE PROPOSITION DE SUJET\nTitre du sujet …\nObjectifs du projet …"),
        Page("LETTRE", 1, "Objet : Demande de stage\nNous comptons sur votre collaboration."),
    ], chunk_size=200, overlap=0)


def pair(pid, source, page, evidence, group, lang="fr", answerable=True):
    return {"id": pid, "question": f"question {pid}", "language": lang, "source_id": source,
            "page": page, "evidence": evidence, "intent_group": group, "answerable": answerable}


def test_positive_found_from_evidence_despite_quotes_and_dots():
    chunks = corpus()
    c = match_positive(pair("A", "FORM", 2, "Titre du sujet ………", "g"), chunks)
    assert c is not None and c.doc_id == "FORM"
    c = match_positive(pair("B", "STAGE", 3, "Remettre le rapport de stage", "g"), chunks)
    assert c.doc_id == "STAGE"


def test_missing_page_and_unanswerable_are_skipped():
    examples, skipped = build_examples(
        [pair("A", "STAGE", 9, "x", "g"), pair("B", "STAGE", 3, "", "g", answerable=False)], corpus())
    assert examples == [] and len(skipped) == 2


def test_translations_stay_on_the_same_side_of_the_split():
    pairs = [pair(f"{g}-{lang}", "STAGE", 3, "rapport", g, lang)
             for g in "abcdefghij" for lang in ("fr", "en", "ar")]
    examples, _ = build_examples(pairs, corpus())
    train, val = group_split(examples, val_ratio=0.2)
    assert {e.group for e in train}.isdisjoint({e.group for e in val})
    assert len(val) == 6 and len(train) == 24


def test_stage_and_pfe_duplicates_are_not_used_as_negatives():
    chunks = corpus()
    stage = next(c for c in chunks if c.doc_id == "STAGE")
    pfe = next(c for c in chunks if c.doc_id == "PFE")
    assert is_false_negative(pfe, stage, dup_threshold=0.5)
    examples, _ = build_examples([pair("A", "STAGE", 3, "Récupérer la fiche d’affectation", "g")], chunks)
    stats = mine_hard_negatives(examples, DenseRetriever(HashingEmbedder(), chunks), n=2)
    assert all(n.doc_id not in ("STAGE", "PFE") for n in examples[0].negatives)
    assert len(examples[0].negatives) == 2 and stats["rejected_duplicates"] >= 1
