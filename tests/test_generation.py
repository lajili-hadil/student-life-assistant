"""Tests du module de génération, sans GPU ni téléchargement."""

from __future__ import annotations

import importlib
import json
from pathlib import Path

from scripts.run_dev_generation import (
    comparison_table,
    evaluate_answer,
    sentence_support,
    summarize,
)
from src.common.schemas import Chunk, Passage, Turn
from src.generation import FakeGenerator
from src.generation.citations import build_citations, markers_to_chunk_ids, title_for
from src.generation.prompts import SYSTEM_PROMPTS, build_messages
from src.generation.query_rewrite import rewrite_query
from src.generation.structured_output import parse_answer, strip_fences


def make_passages() -> list[Passage]:
    """Deux passages conformes au contrat, sans données du projet."""
    return [
        Passage(
            chunk=Chunk(
                chunk_id="DOC002:p3:c01",
                doc_id="DOC002",
                page=3,
                language="fr",
                text="L'inscription se fait en ligne avant le 15 septembre.",
                source_url="https://univ.example/inscriptions",
            ),
            score=0.9,
            stage="rerank",
        ),
        Passage(
            chunk=Chunk(
                chunk_id="DOC003:p1:c01",
                doc_id="DOC003",
                page=1,
                language="fr",
                text="Les bourses sont ouvertes jusqu'au 31 mars.",
                file="guide_bourses.pdf",
            ),
            score=0.7,
            stage="rerank",
        ),
    ]


def test_fake_generator_honors_contract() -> None:
    answer = FakeGenerator().generate("Comment s'inscrire ?", "fr", make_passages(), [])
    assert answer.language == "fr"
    assert not answer.refused
    assert "[p1]" in answer.answer
    assert [citation.doc_id for citation in answer.sources] == ["DOC002"]
    assert 0.0 <= answer.confidence <= 1.0


def test_fake_generator_refuses_without_passages() -> None:
    answer = FakeGenerator().generate("question hors corpus", "ar", [], [])
    assert answer.refused
    assert answer.language == "ar"
    assert not answer.sources


def test_parse_answer_uses_markers_and_clamps_confidence() -> None:
    raw = json.dumps({
        "answer": "Étape 1 [p1]. Étape 2 [p2].",
        "language": "fr",
        "sources": ["DOC003:p1:c01"],
        "confidence": 1.4,
    }, ensure_ascii=False)
    answer = parse_answer(raw, "fr", make_passages())
    assert answer.confidence == 1.0
    assert {citation.doc_id for citation in answer.sources} == {"DOC002", "DOC003"}


def test_parse_answer_refusal() -> None:
    answer = parse_answer('{"answer": "ignoré", "refused": true}', "en", make_passages())
    assert answer.refused
    assert answer.language == "en"
    assert not answer.sources


def test_parse_answer_malformed_fallback() -> None:
    answer = parse_answer("réponse brute", "ar", make_passages())
    assert answer.answer == "réponse brute"
    assert answer.confidence == 0.3
    assert len(answer.sources) == 2


def test_strip_fences() -> None:
    assert strip_fences('```json\n{"a": 1}\n```') == '{"a": 1}'


def test_citation_title_fallback() -> None:
    passages = make_passages()
    assert title_for(passages[0]) == "DOC002"
    assert title_for(passages[1]) == "guide_bourses.pdf"
    citations = build_citations(passages, {passages[1].chunk.chunk_id})
    assert [citation.doc_id for citation in citations] == ["DOC003"]


def test_markers_to_chunk_ids() -> None:
    assert markers_to_chunk_ids("texte [p2] et [p9]", make_passages()) == {"DOC003:p1:c01"}


def test_rewrite_query() -> None:
    history = [
        Turn(role="user", content="Comment demander une bourse ?"),
        Turn(role="assistant", content="Déposez le dossier avant le 31 mars."),
    ]
    rewritten = rewrite_query("Et pour les étudiants internationaux ?", history)
    assert "contexte" in rewritten and "bourse" in rewritten
    assert rewrite_query("Quelle est la date ?", []) == "Quelle est la date ?"


def test_build_messages_contains_passages_and_language() -> None:
    messages = build_messages("Comment s'inscrire ?", "ar", make_passages())
    assert messages[0]["role"] == "system"
    assert "العربية" in SYSTEM_PROMPTS["ar"]
    assert "PASSAGES:" in messages[1]["content"]
    assert "[p1]" in messages[1]["content"]
    assert "doc=DOC002 page=3" in messages[1]["content"]


def test_generator_module_imports_without_torch() -> None:
    module = importlib.import_module("src.generation.generator")
    assert hasattr(module, "HFGenerator")
    assert hasattr(module, "load_generator")


def test_hf_generator_configuration_without_loading() -> None:
    from src.generation.generator import HFGenerator

    generator = HFGenerator(model_id="modele/fictif", load_in_4bit=False, max_new_tokens=64)
    assert generator.name == "modele/fictif"
    assert generator.max_new_tokens == 64
    assert generator._model is None


def test_hf_generator_render_fallback() -> None:
    from src.generation.generator import HFGenerator

    class MinimalTokenizer:
        def __getattr__(self, name: str) -> object:
            raise AttributeError(name)

    generator = HFGenerator(model_id="modele/fictif")
    generator._tokenizer = MinimalTokenizer()
    rendered = generator._render([
        {"role": "system", "content": "regles"},
        {"role": "user", "content": "question"},
    ])
    assert "regles" in rendered
    assert "assistant:" in rendered


def test_sentence_support() -> None:
    assert sentence_support("Un fait [p1]. Un autre fait [p2].") == 1.0
    assert sentence_support("Un fait sans marqueur.") == 0.0
    assert sentence_support("") == 0.0


def test_evaluate_answer_metrics() -> None:
    passages = make_passages()
    answer = FakeGenerator().generate("question", "fr", passages, [])
    metrics = evaluate_answer(answer, {"language": "fr", "answerable": True}, passages)
    assert metrics["language_ok"]
    assert metrics["citations_ok"]
    assert metrics["refusal_ok"]

    other = FakeGenerator().generate("question", "ar", passages, [])
    wrong = evaluate_answer(other, {"language": "fr", "answerable": True}, passages)
    assert not wrong["language_ok"]


def test_summarize_and_comparison_table() -> None:
    base = {
        "language_ok": 1,
        "has_sources": 1,
        "citations_ok": 1,
        "refusal_ok": 1,
        "supported": 1,
    }
    rows = [
        {"language": "fr", "metrics": dict(base), "latency_ms": 10.0},
        {"language": "ar", "metrics": dict(base, language_ok=0), "latency_ms": 30.0},
    ]
    summary = summarize(rows)
    assert summary["all"]["n"] == 2
    assert summary["latency_ms"]["p95"] == 30.0
    assert "| candidat-a |" in comparison_table("candidat-a", summary)


def test_hf_generator_quant_levels() -> None:
    import pytest

    from src.generation.generator import HFGenerator

    assert HFGenerator(model_id="m", quant="8bit").quant == "8bit"
    assert HFGenerator(model_id="m", load_in_4bit=False).quant == "fp16"
    with pytest.raises(ValueError):
        HFGenerator(model_id="m", quant="2bit")


def test_output_format_uses_passage_markers() -> None:
    from src.generation.prompts import OUTPUT_FORMAT

    assert '"sources": ["p1", "p3"]' in OUTPUT_FORMAT
    assert "DOC002:p3:c01" not in OUTPUT_FORMAT
    assert "[pN]" in OUTPUT_FORMAT
    for prompt in SYSTEM_PROMPTS.values():
        assert OUTPUT_FORMAT in prompt


def test_build_messages_ends_with_language_reminder() -> None:
    expected = {
        "fr": "Réponds uniquement en français.",
        "en": "Answer only in English, even if the passages are in French.",
        "ar": "أجب باللغة العربية فقط حتى لو كانت المقاطع بالفرنسية.",
    }
    for language, line in expected.items():
        history = [Turn(role="user", content="Bonjour")]
        user = build_messages("question", language, make_passages(), history)[1]["content"]
        assert user.endswith("\n" + line)
        assert user.count(line) == 1


def make_passages_same_page() -> list[Passage]:
    """Les passages de base plus un second chunk de la page DOC002 p3."""
    extra = Passage(
        chunk=Chunk(
            chunk_id="DOC002:p3:c02",
            doc_id="DOC002",
            page=3,
            language="fr",
            text="Le paiement des frais suit l'inscription.",
        ),
        score=0.5,
        stage="rerank",
    )
    return make_passages() + [extra]


def test_source_to_chunk_ids_formats() -> None:
    from src.generation.citations import source_to_chunk_ids

    passages = make_passages_same_page()
    assert source_to_chunk_ids("p2", passages) == {"DOC003:p1:c01"}
    assert source_to_chunk_ids("[p1]", passages) == {"DOC002:p3:c01"}
    assert source_to_chunk_ids("p9", passages) == set()
    assert source_to_chunk_ids("DOC002:p3", passages) == {"DOC002:p3:c01", "DOC002:p3:c02"}
    assert source_to_chunk_ids("DOC002:p3:c02", passages) == {
        "DOC002:p3:c01", "DOC002:p3:c02"}
    assert source_to_chunk_ids("DOC002:p4", passages) == set()
    assert source_to_chunk_ids("inconnu", passages) == set()


def test_parse_answer_sources_by_marker() -> None:
    raw = json.dumps({
        "answer": "Les bourses ferment le 31 mars.",
        "language": "fr",
        "sources": ["p2"],
        "confidence": 0.8,
    }, ensure_ascii=False)
    answer = parse_answer(raw, "fr", make_passages())
    assert [(c.doc_id, c.page) for c in answer.sources] == [("DOC003", 1)]


def test_parse_answer_sources_by_doc_page() -> None:
    passages = make_passages_same_page()
    for source in ("DOC003:p1", "DOC003:p1:c07"):
        raw = json.dumps({"answer": "Fait.", "sources": [source]})
        answer = parse_answer(raw, "fr", passages)
        assert [(c.doc_id, c.page) for c in answer.sources] == [("DOC003", 1)]

    raw = json.dumps({"answer": "Fait.", "sources": ["DOC999:p1", "p7"]})
    fallback = parse_answer(raw, "fr", passages)
    assert {(c.doc_id, c.page) for c in fallback.sources} == {("DOC002", 3), ("DOC003", 1)}


def test_dev_questions_and_refusal_scores() -> None:
    from scripts.run_dev_generation import (
        detect_language,
        load_questions,
        refusal_scores,
    )

    questions = load_questions(None)
    assert len(questions) == 6 and all("gold_pages" in q for q in questions)
    assert detect_language("كيف أقدم طلب المنحة") == "ar"
    assert detect_language("The internship is for the students") == "en"
    assert detect_language("Le stage est pour les étudiants") == "fr"
    rows = [{"refused": True, "answerable": False}, {"refused": True, "answerable": True},
            {"refused": False, "answerable": False}]
    assert refusal_scores(rows) == {"precision": 0.5, "recall": 0.5, "n_unanswerable": 2}


def test_qlora_examples_are_approved_and_balanced() -> None:
    import json as _json

    from training.llm_lora.build_examples import DATA_DIR, build

    examples = build(DATA_DIR)
    assert len(examples["train"]) == 120 and len(examples["validation"]) == 30
    for split in examples.values():
        for example in split:
            roles = [m["role"] for m in example["messages"]]
            assert roles == ["system", "user", "assistant"]
            target = _json.loads(example["messages"][-1]["content"])
            if example["kind"] == "answer":
                marker = target["sources"][0]
                assert f"[{marker}]" in target["answer"] and not target["refused"]
            else:
                assert target["refused"] and target["sources"] == []
    dev = (Path("data/evaluation/dev/questions_dev.jsonl").read_text(encoding="utf-8"))
    assert not any(e["qid"] in dev for s in examples.values() for e in s)


def test_hf_generator_adapter_option(monkeypatch) -> None:
    from src.generation.generator import HFGenerator

    assert HFGenerator(model_id="m").adapter is None
    monkeypatch.setenv("LLM_ADAPTER", "models/lora")
    generator = HFGenerator(model_id="m")
    assert generator.adapter == "models/lora" and generator._model is None
