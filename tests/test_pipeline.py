import pytest
from fastapi.testclient import TestClient

from src.api.main import app
from src.common.interfaces import MockGenerator, MockReranker, MockRetriever
from src.common.schemas import Passage
from src.evaluation.metrics import mrr_at_k, recall_at_k, refusal_scores
from src.pipeline import RAGPipeline, build_demo_pipeline
from src.reranking.adapter import CrossEncoderReranker


@pytest.fixture(autouse=True)
def mock_reranker_env(monkeypatch):
    """build_pipeline() en mode mock ne doit jamais charger le vrai cross-encoder."""
    monkeypatch.delenv("RERANKER", raising=False)
    monkeypatch.delenv("RERANK_THRESHOLD", raising=False)


class AlwaysRefuse:
    def rerank(self, query, passages, k=5):
        return passages

    def should_refuse(self, passages: list[Passage]) -> bool:
        return True


def test_demo_pipeline_returns_sources():
    answer = build_demo_pipeline().answer("Comment s'inscrire ?", "fr")
    assert not answer.refused
    assert answer.sources


def test_refusal_in_each_language():
    pipe = RAGPipeline(MockRetriever(), AlwaysRefuse(), MockGenerator())
    for lang in ("fr", "en", "ar"):
        answer = pipe.answer("une question précise hors du corpus", lang)
        assert answer.refused and answer.language == lang and not answer.sources


class SpyReranker:
    def __init__(self):
        self.calls = []

    def set_language(self, language):
        self.calls.append(("set_language", language))

    def rerank(self, query, passages, k=5):
        self.calls.append(("rerank", query))
        return passages

    def should_refuse(self, passages: list[Passage]) -> bool:
        return False


def test_pipeline_sends_the_language_to_the_reranker_before_reranking():
    spy = SpyReranker()
    pipe = RAGPipeline(MockRetriever(), spy, MockGenerator())
    for lang in ("fr", "en", "ar"):
        spy.calls.clear()
        pipe.answer("Library opening hours?", lang)
        assert spy.calls == [("set_language", lang), ("rerank", "Library opening hours?")]


def test_cross_encoder_threshold_follows_the_language_sent_to_the_pipeline():
    class FakeModel:
        def predict(self, pairs):
            return [0.01 for _ in pairs]

    reranker = CrossEncoderReranker(model=FakeModel(), thresholds={"fr": 0.5, "en": 0.005})
    pipe = RAGPipeline(MockRetriever(), reranker, MockGenerator())
    assert not pipe.answer("Library opening hours?", "en").refused  # seuil EN
    assert pipe.answer("Library opening hours?", "fr").refused  # même score, seuil FR


def test_chat_endpoint():
    with TestClient(app) as client:
        app.state.runtime.loading.result(timeout=10)
        res = client.post("/api/chat", json={"question": "Inscription ?", "language": "fr"})
    assert res.status_code == 200
    assert "sources" in res.json()


def test_metrics():
    assert recall_at_k(["a", "b", "c"], ["b", "z"], k=2) == 0.5
    assert mrr_at_k(["a", "b", "c"], ["c"], k=3) == 1 / 3
    scores = refusal_scores(refused=[True, True, False], answerable=[False, True, False])
    assert scores == {"precision": 0.5, "recall": 0.5}


def test_generator_from_env(monkeypatch):
    from src.generation.fake import FakeGenerator
    from src.pipeline import build_generator, build_pipeline

    monkeypatch.setenv("GENERATOR", "mock")
    assert isinstance(build_generator(), MockGenerator)
    monkeypatch.setenv("GENERATOR", "fake")
    assert isinstance(build_generator(), FakeGenerator)
    answer = build_pipeline().answer("Comment s'inscrire ?", "fr")
    assert answer.sources and "[p1]" in answer.answer


def test_mock_retriever_follows_rerank_threshold(monkeypatch):
    from src.pipeline import build_pipeline

    monkeypatch.setenv("RETRIEVER", "mock")
    monkeypatch.setenv("GENERATOR", "mock")
    monkeypatch.setenv("RERANK_THRESHOLD", "0.95")  # score du MockRetriever : 0,9
    for lang in ("fr", "en", "ar"):
        answer = build_pipeline().answer("Comment faut-il s'inscrire à l'école ?", lang)
        assert answer.refused and answer.language == lang and not answer.sources
    monkeypatch.delenv("RERANK_THRESHOLD")
    assert not build_pipeline().answer("Comment s'inscrire ?", "fr").refused


def test_unknown_generator(monkeypatch):
    from src.pipeline import build_generator

    monkeypatch.setenv("GENERATOR", "inconnu")
    with pytest.raises(RuntimeError):
        build_generator()


def test_pipeline_fills_the_optional_timings_per_executed_stage():
    pipe = RAGPipeline(MockRetriever(), MockReranker(), MockGenerator())
    timings: dict[str, float] = {}
    assert not pipe.answer("Comment s'inscrire ?", "fr", timings=timings).refused
    assert list(timings) == ["retrieve", "rerank", "generate"] and min(timings.values()) >= 0
    refused: dict[str, float] = {}
    RAGPipeline(MockRetriever(), AlwaysRefuse(), MockGenerator()).answer("Hors corpus", "fr", timings=refused)
    assert list(refused) == ["retrieve", "rerank"]


def test_build_reranker_branche_la_traduction_llm_et_le_seuil_arabe(monkeypatch):
    from src.pipeline import build_reranker
    from src.reranking import adapter

    class Gen:
        def translate_to_french(self, text):
            return "fr"

    monkeypatch.setenv("RERANKER", "cross")
    monkeypatch.delenv("RERANK_THRESHOLD", raising=False)
    monkeypatch.delenv("RERANK_THRESHOLD_AR", raising=False)
    monkeypatch.setattr(adapter, "LLM_TRANSLATE_LANGS", ("ar",))
    monkeypatch.setattr(adapter.CrossEncoderReranker, "__init__",
                        lambda self, **kw: self.__dict__.update(kw) or None)
    with_llm = build_reranker(Gen())
    assert with_llm.llm_langs == ("ar",) and with_llm.thresholds["ar"] == adapter.LLM_LANG_THRESHOLDS["ar"]
    without = build_reranker(None)  # générateur sans traduction : opus-mt et seuil habituel
    assert without.llm_translator is None and without.thresholds["ar"] == adapter.LANG_THRESHOLDS["ar"]


def test_short_question_under_threshold_gets_a_clarification_with_the_documents_found():
    from src.common.clarification import ASK, INTRO

    pipe = RAGPipeline(MockRetriever(), AlwaysRefuse(), MockGenerator())
    for lang in ("fr", "en", "ar"):
        answer = pipe.answer("plan d'étude", lang)
        assert answer.refused and answer.language == lang
        assert answer.answer.startswith(INTRO[lang]) and answer.answer.endswith(ASK[lang])
        assert answer.sources and "[1]" in answer.answer  # documents retrouvés, cliquables


def test_clarification_lists_each_document_once_and_can_be_disabled(monkeypatch):
    from src import pipeline
    from src.common.clarification import clarification_answer, is_vague
    from src.common.refusal import refusal_message
    from src.common.schemas import Chunk

    def p(doc, page, score=0.1):
        return Passage(chunk=Chunk(chunk_id=f"{doc}{page}", doc_id=doc, page=page, language="fr", text="t",
                                   title=f"Titre {doc}"), score=score, stage="rerank")

    answer = clarification_answer("fr", [p("DOC005", 1), p("DOC005", 4), p("IMG001", 1), p("DOC004", 2), p("X", 1)])
    assert [c.doc_id for c in answer.sources] == ["DOC005", "IMG001", "DOC004"]
    assert "1. Titre DOC005 [1]" in answer.answer
    assert clarification_answer("fr", []) is None
    # documents trop éloignés (« paiement » : 0.0039 et moins) : pas de liste, refus habituel
    assert clarification_answer("fr", [p("DOC003", 1, 0.0039), p("DOC002", 2, 0.0005)]) is None
    from src.common.clarification import REPHRASE

    class FarPassages(AlwaysRefuse):  # « paiement » : documents retrouvés, tous sans rapport
        def rerank(self, query, passages, k=5):
            return [p("DOC003", 1, 0.0039)]

    far = RAGPipeline(MockRetriever(), FarPassages(), MockGenerator())
    for lang in ("fr", "en", "ar"):
        short = far.answer("paiement", lang)
        assert short.refused and not short.sources
        assert short.answer == f"{refusal_message(lang)}\n\n{REPHRASE[lang]}"
    assert far.answer("Quel est le prix du ticket de bus pour aller à l'école ?", "fr").answer == refusal_message("fr")
    mixed = clarification_answer("fr", [p("DOC004", 3, 0.186), p("DOC006", 5, 0.0101)])
    assert [c.doc_id for c in mixed.sources] == ["DOC004"]
    assert is_vague("plan d'étude") and is_vague("الجدول الزمني") and not is_vague("Quels sont les modules du S1 ?")
    monkeypatch.setattr(pipeline, "CLARIFY", False)
    refused = RAGPipeline(MockRetriever(), AlwaysRefuse(), MockGenerator()).answer("plan d'étude", "fr")
    assert refused.answer == refusal_message("fr") and not refused.sources
