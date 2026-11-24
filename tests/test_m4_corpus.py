"""Tests de l'intégration du corpus du membre 4 (snapshots, tableaux, nouveaux formats)."""

import json

from src.ingestion.chunking import build_chunks, chunk_page
from src.ingestion.loader import (
    load_corpus,
    load_questions,
    normalize_question,
    snapshot_for,
)
from src.ingestion.tables import render_pipe_table, render_sheet
from src.retrieval.retriever import BM25Retriever, to_m4_prediction
from training.embeddings.data import build_examples, split_examples

LETTERHEAD = "ECOLE SUPERIEURE PRIVEE\nwww.esprim.tn\n"
SHEET = (
    "Feuille 4CC\nB2=UE | C2=Module | D2=ECTS | F2=Vol. Hor.\nB3=S1\n"
    "B4=Apprentissage automatique | C4=Machine learning | D4=2 | E4=7 | F4=42\n"
    "C5=Deep learning avancé | D5=3 | F5=21\n"
    "B6=Total | D6=28.5 | F6=363\nB7=S2\n"
    "B8=Architecture n tiers et | C8=DEVOPS | D8=2 | F8=21\n"
    "B9=développement II | C9=Archi web | D9=3 | F9=30\n"
)
PIPE = ("Transcription visuelle de techno1.png\nColonnes : matière | coefficient | TP\n"
        "Mathématiques | 10 | .\nPhysique | 8 | 01h00\nTotal | 44 | 02h30\n")


def write_pack(root, pages, manifest, snapshot=None):
    (root / "corpus").mkdir(parents=True)
    (root / "corpus" / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    (root / "corpus" / "pages.jsonl").write_text(
        "\n".join(json.dumps(p, ensure_ascii=False) for p in pages), encoding="utf-8")
    if snapshot:
        (root / "corpus" / "corpus_snapshot.json").write_text(json.dumps(snapshot), encoding="utf-8")
    return root


def m4_pack(tmp_path):
    manifest = [
        {"source_id": "DOC002", "title": "Stage de perfectionnement", "family": "stages_pfe", "index_default": True},
        {"source_id": "DOC005", "title": "Plans du cycle ingénieur", "family": "plans_etudes", "index_default": False},
        {"source_id": "DOC001", "title": "Variante archivée", "index_default": False},
    ]
    pages = [
        {"source_id": "DOC002", "page": 3, "text": LETTERHEAD + "INSTRUCTIONS POUR LES STAGES\n6. Remettre "
         "une attestation et un rapport de stage.", "locator_kind": "pdf_page", "source_locator": {"page": 3}},
        {"source_id": "DOC005", "page": 5, "text": SHEET, "locator_kind": "xlsx_sheet_ordinal",
         "source_locator": {"sheet": "4CC", "range": "A1:H9"}},
        {"source_id": "DOC005", "page": 6, "text": "", "content_usable": False},
        {"source_id": "DOC001", "page": 1, "text": "Ancienne version.", "locator_kind": "pdf_page"},
    ]
    snapshot = {"core_corpus_id": "C-core", "core_sources": [{"doc_id": "DOC002"}],
                "review_corpus_id": "C-review", "review_sources": [{"doc_id": "DOC002"}, {"doc_id": "DOC005"}]}
    return write_pack(tmp_path / "data", pages, manifest, snapshot)


def test_snapshots_select_sources_and_skip_unusable_pages(tmp_path):
    pack = m4_pack(tmp_path)
    core = load_corpus(pack, snapshot="core")
    assert core.corpus_id == "C-core" and core.source_ids == ["DOC002"]
    review = load_corpus(pack, snapshot="review")
    assert review.source_ids == ["DOC002", "DOC005"]
    assert [p.page for p in review.pages if p.source_id == "DOC005"] == [5]  # page 6 non exploitable
    assert load_corpus(pack).source_ids == ["DOC002"]  # défaut : index_default
    assert snapshot_for(pack, {"C-review"}) == "review"


def test_sheet_rows_are_readable_and_semesters_kept():
    groups = dict(render_sheet(SHEET))
    s1, s2 = groups["Feuille 4CC — semestre S1"], groups["Feuille 4CC — semestre S2"]
    assert s1[0] == "UE : Apprentissage automatique ; Module : Machine learning ; ECTS : 2 ; Vol. Hor. : 42"
    assert s1[1].startswith("UE : Apprentissage automatique ; Module : Deep learning avancé")  # UE reportée
    assert s1[2] == "Total du semestre ; ECTS : 28.5 ; Vol. Hor. : 363"
    assert "E4" not in " ".join(s1) and ": 7" not in s1[0]  # colonne sans en-tête ignorée
    assert all(line.startswith("UE : Architecture n tiers et développement II") for line in s2)  # recollée


def test_pipe_table_rows_name_their_columns_and_skip_empty_cells():
    (title, rows), = render_pipe_table(PIPE)
    assert title.startswith("Transcription visuelle")
    assert rows[0] == "matière : Mathématiques ; coefficient : 10"
    assert rows[1] == "matière : Physique ; coefficient : 8 ; TP : 01h00"
    assert rows[2] == "Total ; coefficient : 44 ; TP : 02h30"


def test_chunks_carry_title_and_locator_and_keep_table_rows_whole(tmp_path):
    chunks = build_chunks(load_corpus(m4_pack(tmp_path), snapshot="review").pages, chunk_size=12, overlap=0)
    sheet = [c for c in chunks if c.doc_id == "DOC005"]
    assert sheet and all(c.text.startswith("Feuille 4CC — semestre") for c in sheet)
    assert all(c.locator == {"sheet": "4CC", "range": "A1:H9"} for c in sheet)
    assert all(line.startswith(("Feuille", "UE :", "Total")) for c in sheet for line in c.text.splitlines())
    stage = next(c for c in chunks if c.doc_id == "DOC002")
    assert stage.title == "Stage de perfectionnement"
    assert stage.context.startswith("Stage de perfectionnement")


def test_long_regulation_line_is_cut_at_articles():
    text = ("Article 1 – " + "mot " * 70 + "fin. Article 2 – " + "autre " * 70 + "fin.")
    chunks = chunk_page(text, chunk_size=80, overlap=0)
    assert chunks[0].startswith("Article 1") and chunks[1].startswith("Article 2")


def test_questions_v1_and_v2_are_normalized():
    v1 = normalize_question({"id": "Q1", "question": "q", "language": "fr", "answerable": True,
                             "source_id": "DOC002", "page": 3})
    v2 = normalize_question({"qid": "Q2", "question": "q", "language": "ar", "answerable": False,
                             "gold_pages": [], "corpus_id": "C-core"})
    assert v1["gold_pages"] == [{"doc_id": "DOC002", "page": 3}] and v1["id"] == "Q1"
    assert v2["id"] == "Q2" and v2["gold_pages"] == [] and v2["corpus_id"] == "C-core"


def test_m4_prediction_format(tmp_path):
    corpus = load_corpus(m4_pack(tmp_path), snapshot="core")
    passages = BM25Retriever(build_chunks(corpus.pages)).retrieve("rapport de stage", k=1)
    pred = to_m4_prediction("DEV009", corpus.corpus_id, passages, 3.2)
    assert pred["qid"] == "DEV009" and pred["corpus_id"] == "C-core" and "refused" not in pred
    assert pred["results"][0]["doc_id"] == "DOC002" and pred["results"][0]["page"] == 3


def test_unapproved_pairs_are_excluded_unless_requested(tmp_path):
    chunks = build_chunks(load_corpus(m4_pack(tmp_path), snapshot="review").pages)
    pair = {"qid": "SYN1-FR", "question": "Quels documents remettre ?", "language": "fr",
            "gold_pages": [{"doc_id": "DOC002", "page": 3}],
            "evidence": [{"doc_id": "DOC002", "page": 3, "quote": "une attestation et un rapport"}],
            "intent_group": "g1", "split": "train", "approved_for_training": False}
    examples, skipped = build_examples([pair], chunks)
    assert examples == [] and "non approuvée" in skipped[0]
    examples, _ = build_examples([pair, {**pair, "qid": "SYN1-EN", "split": "validation"}], chunks,
                                 include_unapproved=True)
    assert examples[0].positive.doc_id == "DOC002"
    train, val, method = split_examples(examples)
    assert [e.id for e in train] == ["SYN1-FR"] and [e.id for e in val] == ["SYN1-EN"]
    assert method == "split du membre 4"


def test_questions_file_with_bom(tmp_path):
    path = tmp_path / "q.jsonl"
    path.write_text("﻿" + json.dumps({"qid": "D1", "question": "x", "language": "en",
                                           "answerable": True, "gold_pages": [{"doc_id": "A", "page": 1}]}),
                    encoding="utf-8")
    assert load_questions(path)[0]["gold_pages"] == [{"doc_id": "A", "page": 1}]
