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


def test_passage_containing_the_answer_is_never_a_negative():
    from training.embeddings.data import contains_term

    assert contains_term("UE : Programmation ; Module : Conception par Objet et Prog. JAVA", "Java")
    assert contains_term("Machine learning et Deep Learning", "deep learning")
    assert not contains_term("Taux cumulé des absences", "UML")  # mot entier uniquement

    chunks = build_chunks([
        Page("BROCHURE", 1, "Génie informatique : on y apprend le langage Java et UML."),
        Page("PLAN", 3, "UE : Programmation ; Module : Conception par Objet et Prog. JAVA ; ECTS : 3"),
        Page("CLUB", 1, "Le club organise des hackathons et des sorties."),
    ], chunk_size=200, overlap=0)
    pair = {"qid": "Q-FR", "question": "Quel langage objet apprend-on ?", "language": "fr",
            "gold_pages": [{"doc_id": "BROCHURE", "page": 1}],
            "evidence": [{"doc_id": "BROCHURE", "page": 1, "quote": "le langage Java"}],
            "expected_term": "Java", "intent_group": "g", "approved_for_training": True}
    examples, _ = build_examples([pair], chunks)
    plan = next(c for c in chunks if c.doc_id == "PLAN")
    assert is_false_negative(plan, examples[0].positive, 0.5, examples[0].gold_pages,
                             examples[0].answer_terms) == "contient_reponse"
    stats = mine_hard_negatives(examples, DenseRetriever(HashingEmbedder(), chunks), n=1)
    assert [c.doc_id for c in examples[0].negatives] == ["CLUB"]
    assert stats["rejected_contains_answer"] >= 0


def test_answer_aliases_also_exclude_negatives():
    """Régression signalée par le membre 4 : « machine learning » a pour alias
    « apprentissage automatique », présent dans le plan d'études (DOC005)."""
    chunks = build_chunks([
        Page("DOC011", 1, "Spécialité : modules de machine learning et de vision."),
        Page("DOC005", 4, "UE : Apprentissage Automatique ; Module : Méthodes d'apprentissage ; ECTS : 4"),
        Page("CLUB", 1, "Le club organise des hackathons et des sorties."),
    ], chunk_size=200, overlap=0)
    pair = {"qid": "SYN-DOC011-04-FR", "question": "Apprend-on à faire apprendre les machines ?",
            "language": "fr", "gold_pages": [{"doc_id": "DOC011", "page": 1}],
            "evidence": [{"doc_id": "DOC011", "page": 1, "quote": "machine learning"}],
            "expected_term": "machine learning",
            "answer_aliases": ["machine learning", "apprentissage automatique", "تعلم الآلة"],
            "intent_group": "g", "approved_for_training": True}
    examples, _ = build_examples([pair], chunks)
    assert examples[0].answer_terms == ["machine learning", "apprentissage automatique", "تعلم الآلة"]
    plan = next(c for c in chunks if c.doc_id == "DOC005")
    assert is_false_negative(plan, examples[0].positive, 0.5, examples[0].gold_pages,
                             examples[0].answer_terms) == "contient_reponse"
    mine_hard_negatives(examples, DenseRetriever(HashingEmbedder(), chunks), n=1)
    assert [c.doc_id for c in examples[0].negatives] == ["CLUB"]


def test_negatives_only_from_train_partition_and_pair_policy(tmp_path):
    """Jamais de négatif tiré d'un document de test, de validation ou de DEV ;
    politique `negative_source_policy` du membre 4 respectée (liste fermée, source positive exclue)."""
    import json as _json

    from training.embeddings.data import load_partitions, source_allowed

    (tmp_path / "evaluation").mkdir()
    (tmp_path / "evaluation" / "split_manifest.json").write_text(_json.dumps(
        {"train": ["GI", "MECA"], "validation": ["VAL"], "test_reserved": ["TEST"], "status": "x"}),
        encoding="utf-8")
    parts = load_partitions(tmp_path)
    assert parts["train"] == ["GI", "MECA"] and "status" not in parts
    assert load_partitions(tmp_path / "absent") is None

    chunks = build_chunks([
        Page("GI", 1, "Génie informatique : intelligence artificielle et réseaux."),
        Page("GI", 2, "Génie informatique : stages en entreprise et projets."),
        Page("MECA", 1, "Génie mécanique : conception et fabrication."),
        Page("TEST", 1, "Règlement : intelligence artificielle, examens et passage."),
        Page("VAL", 1, "Brochure de validation : intelligence artificielle appliquée."),
    ], chunk_size=200, overlap=0)
    policy = {"allowed_doc_ids": ["GI", "MECA"], "exclude_positive_source": True}
    pair = {"qid": "P1", "question": "Y a-t-il de l'intelligence artificielle en GI ?", "language": "fr",
            "gold_pages": [{"doc_id": "GI", "page": 1}],
            "evidence": [{"doc_id": "GI", "page": 1, "quote": "intelligence artificielle"}],
            "intent_group": "g", "approved_for_training": True, "negative_source_policy": policy}
    examples, _ = build_examples([pair], chunks)
    stats = mine_hard_negatives(examples, DenseRetriever(HashingEmbedder(), chunks), n=1,
                                allowed_doc_ids=set(parts["train"]))
    assert [c.doc_id for c in examples[0].negatives] == ["MECA"]  # ni TEST, ni VAL, ni GI (source positive)
    assert stats["rejected_source_policy"] >= 2 and stats["examples_without_answer_terms"] == 1
    assert not source_allowed("TEST", set(parts["train"]))
    assert not source_allowed("GI", None, policy, {"GI"})
    assert source_allowed("MECA", None, policy, {"GI"})
