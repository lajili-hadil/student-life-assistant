"""Tests de l'ingestion et de la recherche (membre 1), sur un mini-corpus synthétique."""

import json

from src.evaluation.retrieval_eval import evaluate
from src.ingestion.chunking import build_chunks, chunk_page
from src.ingestion.cleaning import clean_page, find_boilerplate, normalize_line
from src.ingestion.loader import Page, load_pages
from src.retrieval.embedders import HashingEmbedder
from src.retrieval.retriever import BM25Retriever, DenseRetriever, to_contract

HEADER = "ECOLE SUPERIEURE PRIVEE D’INGENIEURS DE MONASTIR\nwww.esprim.tn\n"
P1 = HEADER + "INSTRUCTIONS POUR LES STAGES\n1. Remplir la fiche d’accord.\n2. Transmettre la demande à l’entreprise."
P2 = HEADER + "FICHE DE PROPOSITION DE SUJET\nNom de l’étudiant ………………………\nTitre du sujet ………"
P3 = HEADER + "Après le stage, remettre une attestation, un journal et un rapport de stage."


def pages():
    meta = {"source_url": "https://example.org/doc.pdf", "file": "documents/doc.pdf"}
    return [Page("DOC1", 1, P1, meta=meta), Page("DOC1", 2, P2, meta=meta), Page("DOC2", 1, P3, meta=meta)]


def test_dot_leaders_are_collapsed():
    assert normalize_line("Nom ……………… Identifiant ……") == "Nom … Identifiant …"


def test_repeated_header_is_removed_but_content_kept():
    texts = [P1, P2, P3]
    cleaned = clean_page(P1, find_boilerplate(texts))
    assert "MONASTIR" not in cleaned and "esprim.tn" not in cleaned
    assert "1. Remplir la fiche d’accord." in cleaned


def test_chunks_never_mix_pages_and_keep_metadata():
    chunks = build_chunks(pages(), chunk_size=8, overlap=2)
    ids = [c.chunk_id for c in chunks]
    assert len(ids) == len(set(ids))
    for c in chunks:
        assert c.chunk_id.startswith(f"{c.doc_id}:p{c.page}:c")
        assert c.source_url == "https://example.org/doc.pdf"
    assert not any("ATTESTATION" in c.text.upper() and c.doc_id == "DOC1" for c in chunks)


def test_numbered_steps_are_not_split():
    text = "1. Remplir la fiche d’accord.\n2. Transmettre la demande à l’entreprise."
    for chunk in chunk_page(text, chunk_size=6, overlap=0):
        assert chunk.startswith(("1.", "2."))


def test_bm25_and_dense_find_the_right_page():
    chunks = build_chunks(pages(), chunk_size=50, overlap=0)
    for retriever in (BM25Retriever(chunks), DenseRetriever(HashingEmbedder(), chunks)):
        top = retriever.retrieve("rapport de stage attestation journal", "fr", k=2)
        assert top[0].chunk.doc_id == "DOC2"
        assert top[0].score >= top[1].score


def test_contract_and_evaluation():
    chunks = build_chunks(pages(), chunk_size=50, overlap=0)
    passages = BM25Retriever(chunks).retrieve("rapport de stage", "fr", k=3)
    res = to_contract("Q1", passages, latency_ms=1.0)
    assert set(res["results"][0]) >= {"chunk_id", "source_id", "page", "text", "score", "source_url"}
    questions = [{"id": "Q1", "language": "fr", "answerable": True, "source_id": "DOC2", "page": 1}]
    m = evaluate([res], questions, k=3)
    assert m["all"]["hit@1"] == 1.0 and m["fr"]["mrr"] == 1.0


def test_loader_skips_archived_sources(tmp_path):
    (tmp_path / "corpus").mkdir()
    manifest = [{"source_id": "OLD", "index_default": False}, {"source_id": "NEW", "index_default": True}]
    (tmp_path / "corpus" / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    recs = [{"source_id": s, "page": 1, "text": "x"} for s in ("OLD", "NEW")]
    (tmp_path / "corpus" / "pages.jsonl").write_text("\n".join(json.dumps(r) for r in recs), encoding="utf-8")
    assert [p.source_id for p in load_pages(tmp_path)] == ["NEW"]
    assert len(load_pages(tmp_path, include_archived=True)) == 2


def test_context_header_has_family_and_page_title():
    meta = {"family": "PFE"}
    page = Page("DOC3", 3, HEADER + "FICHE DE PROPOSITION DE SUJET\nTitre du sujet ………", meta=meta)
    other = Page("DOC3", 1, HEADER + "Objet : Demande de stage PFE\nTexte.", meta=meta)
    third = Page("DOC3", 2, HEADER + "Fiche d’accord\nNom de l’entreprise …", meta=meta)
    chunks = build_chunks([page, other, third], chunk_size=50, overlap=0)
    assert chunks[0].context == "Projet de fin d'études (PFE) — FICHE DE PROPOSITION DE SUJET"
    assert chunks[1].context.endswith("Demande de stage PFE")
    assert "PFE" not in chunks[0].text.split("\n")[1]  # le texte affiché n'est pas modifié


def test_context_is_used_for_indexing_only():
    chunks = build_chunks(pages(), chunk_size=50, overlap=0)
    for c in chunks:
        c.context = "Projet de fin d'études" if c.doc_id == "DOC2" else "Stage d'été"
    top = BM25Retriever(chunks, use_context=True).retrieve("projet fin études", "fr", k=1)[0]
    assert top.chunk.doc_id == "DOC2"
    assert "Projet" not in top.chunk.text
    assert BM25Retriever(chunks, use_context=False).retrieve("projet fin études", "fr", k=1)[0].score == 0


def test_hybrid_fuses_rankings_and_ignores_empty_bm25():
    from src.retrieval.hybrid import HybridRetriever

    chunks = build_chunks(pages(), chunk_size=50, overlap=0)
    dense = DenseRetriever(HashingEmbedder(), chunks)
    hybrid = HybridRetriever(dense, BM25Retriever(chunks))
    top = hybrid.retrieve("rapport de stage attestation journal", "fr", k=3)
    assert top[0].chunk.doc_id == "DOC2" and top[0].stage == "hybrid"
    assert [p.score for p in top] == sorted((p.score for p in top), reverse=True)
    # aucun mot en commun avec le corpus : BM25 ne doit pas changer le classement dense
    query = "ما هي الوثائق المطلوبة"
    dense_ids = [p.chunk.chunk_id for p in dense.retrieve(query, "ar", k=3)]
    assert [p.chunk.chunk_id for p in hybrid.retrieve(query, "ar", k=3)] == dense_ids
