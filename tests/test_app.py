"""Tests de l'interface de chat (M5) : fonctions pures, sans Gradio ni rendu."""

import json
import logging
import threading

import httpx
import pytest
from fastapi.testclient import TestClient

import src.api.main as api
from src.app import logic
from src.app.i18n import TEXTS, t
from src.common.interfaces import MockGenerator, MockReranker, MockRetriever
from src.common.refusal import refusal_message
from src.common.schemas import Answer, Citation, Turn
from src.pipeline import RAGPipeline


def cite(**fields) -> Citation:
    base = {"doc_id": "DOC1", "title": "Règlement", "page": 3, "source_url": "",
            "locator_kind": "pdf_page", "locator": {"page": 3}}
    return Citation(**{**base, **fields})


EXCEL = {"doc_id": "DOC9", "title": "Plan d'études", "page": 1, "locator_kind": "xlsx_sheet_ordinal",
         "locator": {"sheet": "3A", "range": "A1:H26"}}


def turns(count: int) -> list[Turn]:
    return [Turn(role="user" if i % 2 == 0 else "assistant", content=f"m{i}") for i in range(count)]


# --- Sources ---

def test_source_with_url_is_a_link():
    out = logic.format_sources([cite(source_url="https://esprim.tn/a.pdf")], "fr")
    assert out == "**Sources**\n\n- [Règlement](https://esprim.tn/a.pdf) — p. 3"


def test_source_without_url_has_no_link():
    assert logic.format_sources([cite()], "fr") == "**Sources**\n\n- Règlement — p. 3"


def test_excel_source_shows_sheet_and_range_never_a_page():
    out = logic.format_sources([cite(**EXCEL)], "fr")
    assert "feuille 3A · A1:H26" in out and "p." not in out
    assert "sheet 3A · A1:H26" in logic.format_sources([cite(**EXCEL)], "en")


def test_other_locator_kinds():
    web = cite(locator_kind="web_text_snapshot", locator={"captured_on": "2026-11-20"})
    image = cite(locator_kind="image", locator={"image": "techno1.png"})
    unknown = cite(locator_kind="autre", locator={"x": 1})
    assert logic.locator_label(web, "fr") == "page web (2026-11-20)"
    assert logic.locator_label(image, "en") == "image techno1.png"
    assert logic.format_sources([unknown], "fr").endswith("- Règlement")  # pas de page inventée


@pytest.mark.parametrize("url", ["javascript:alert(1)", "data/raw/x.pdf", "ftp://x.org/a", "//evil.org"])
def test_only_http_urls_become_links(url):
    assert "](" not in logic.format_sources([cite(source_url=url)], "fr")


def test_title_and_url_are_escaped():
    out = logic.format_sources([cite(title="A [B] *c*", source_url="https://x.org/a b(c)")], "fr")
    assert r"[A \[B\] \*c\*](https://x.org/a%20b%28c%29)" in out


def test_duplicate_sources_are_listed_once_and_none_gives_nothing():
    assert logic.format_sources([cite(), cite()], "fr").count("- Règlement") == 1
    assert logic.format_sources([], "fr") == ""


def test_arabic_source_labels():
    out = logic.format_sources([cite(), cite(**EXCEL)], "ar")
    assert "المصادر" in out and "ص 3" in out and "ورقة 3A" in out


def test_document_link_only_for_servable_ids_and_source_url_wins(monkeypatch):
    for name in ("API_URL", "API_PUBLIC_URL"):
        monkeypatch.delenv(name, raising=False)
    sources = [cite(doc_id="DOC4"), cite(doc_id="DOC9", title="Autre"),
               cite(doc_id="DOC7", title="Officiel", source_url="https://esprim.tn/a.pdf")]
    out = logic.format_sources(sources, "fr", {"DOC4", "DOC7"})
    assert "- [Règlement](http://127.0.0.1:8000/api/documents/DOC4) — p. 3" in out
    assert "- Autre — p. 3" in out and "documents/DOC9" not in out
    assert "[Officiel](https://esprim.tn/a.pdf)" in out and "documents/DOC7" not in out


def test_document_links_use_the_public_api_url(monkeypatch):
    monkeypatch.setenv("API_URL", "http://api:8000")
    monkeypatch.delenv("API_PUBLIC_URL", raising=False)
    assert logic.document_url("DOC1") == "http://api:8000/api/documents/DOC1"
    monkeypatch.setenv("API_PUBLIC_URL", "https://demo.example.org/")
    assert logic.document_url("DOC 1/x") == "https://demo.example.org/api/documents/DOC%201%2Fx"
    assert "https://demo.example.org/api/documents/DOC1" in logic.render_answer(
        Answer(answer="Réponse", language="fr", sources=[cite()]), {"DOC1"})


def unreachable(request: httpx.Request) -> httpx.Response:
    raise httpx.ConnectError("refusé")


@pytest.mark.parametrize("handler, expected", [
    (lambda r: httpx.Response(200, json={"documents": ["DOC2", "DOC4"]}), {"DOC2", "DOC4"}),
    (lambda r: httpx.Response(200, json={"documents": []}), frozenset()),
    (lambda r: httpx.Response(404, json={"detail": "Not Found"}), None),
    (lambda r: httpx.Response(200, text="pas du json"), None),
    (lambda r: httpx.Response(200, json={"autre": 1}), None),
    (unreachable, None)])
def test_servable_documents_are_read_from_the_api(handler, expected):
    client = httpx.Client(transport=httpx.MockTransport(handler))
    assert logic.fetch_servable_documents(client=client) == expected


def test_document_links_are_read_again_until_they_succeed():
    answers = iter([None, frozenset({"A"}), frozenset({"B"})])
    links = logic.DocumentLinks(fetch=lambda: next(answers))
    assert links.ids() == frozenset()  # l'API n'est pas encore là
    assert links.ids() == frozenset({"A"})  # relue, puis gardée
    assert links.ids() == frozenset({"A"})


# --- RTL ---

def test_direction_follows_language():
    assert [logic.direction(lang) for lang in ("ar", "fr", "en")] == ["rtl", "ltr", "ltr"]


def test_arabic_message_is_wrapped_and_others_are_not():
    assert logic.wrap("مرحبا", "ar") == '<div dir="rtl">\n\nمرحبا\n\n</div>'
    assert logic.wrap("Le mot مرحبا", "fr") == "Le mot مرحبا"


def test_arabic_answer_with_french_and_digits_stays_rtl_in_one_block():
    answer = Answer(answer="DOC002 : التسجيل قبل le 15 septembre 2026 [p1]", language="ar",
                    sources=[cite(title="Règlement intérieur")])
    out = logic.render_answer(answer)
    assert out.startswith('<div dir="rtl">') and out.count("<div") == 1
    assert "DOC002" in out and "Règlement intérieur" in out


# --- Refus et erreurs affichés ---

@pytest.mark.parametrize("language", ["fr", "en", "ar"])
def test_refusal_has_distinct_style_and_no_sources(language):
    message = refusal_message(language)
    out = logic.render_answer(Answer(answer=message, language=language, refused=True,
                                     sources=[cite()]))
    assert message in out and logic.REFUSAL_STYLE in out
    assert "Sources" not in out and "المصادر" not in out
    assert f'dir="{logic.direction(language)}"' in out


def test_refusal_text_is_html_escaped():
    out = logic.render_answer(Answer(answer="<script>x</script>", language="fr", refused=True))
    assert "<script>" not in out and "&lt;script&gt;" in out


def test_every_language_has_the_same_texts():
    assert set(TEXTS["fr"]) == set(TEXTS["en"]) == set(TEXTS["ar"])


@pytest.mark.parametrize("language", ["fr", "en", "ar"])
def test_every_error_kind_has_a_message(language):
    kinds = ["loading", "timeout", "invalid", "too_long", "server", "unreachable", "bad_response"]
    for kind in kinds:
        out = logic.render_error(kind, language)
        assert t(language, f"err_{kind}") in out and logic.ERROR_STYLE in out


# --- Historique ---

def test_history_keeps_the_last_10_messages():
    history = logic.build_history(turns(12))
    assert len(history) == 10 and history[0].content == "m2" and history[0].role == "user"


def test_history_truncates_long_turns():
    long = [Turn(role="user", content="x" * 5000)]
    assert len(logic.build_history(long)[0].content) == logic.MAX_TURN_CHARS


def test_exchanges_keep_raw_text_and_stay_capped():
    conversation: list[Turn] = []
    for i in range(7):
        conversation = logic.add_exchange(conversation, f"q{i}", f"a{i}")
    assert len(conversation) == 10
    assert [turn.content for turn in conversation[:2]] == ["q2", "a2"]


def test_ask_sends_at_most_10_history_messages():
    sent = {}

    def handler(request: httpx.Request) -> httpx.Response:
        sent.update(json.loads(request.content))
        return httpx.Response(200, json={"answer": "ok", "language": "fr"})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    logic.ask("Question ?", "fr", turns(12), client=client)
    assert sent["question"] == "Question ?" and sent["language"] == "fr"
    assert len(sent["history"]) == 10


# --- Erreurs de l'API ---

def failing(handler) -> logic.ApiError:
    client = httpx.Client(transport=httpx.MockTransport(handler))
    with pytest.raises(logic.ApiError) as error:
        logic.ask("Question ?", "fr", [], client=client)
    return error.value


@pytest.mark.parametrize("status, kind", [(503, "loading"), (504, "timeout"), (422, "invalid"),
                                          (500, "server"), (404, "server")])
def test_http_errors_are_mapped(status, kind):
    assert failing(lambda r: httpx.Response(status, json={"detail": "x"})).kind == kind


def test_question_too_long_is_told_apart_from_other_422():
    detail = [{"type": "string_too_long", "loc": ["body", "question"], "msg": "trop long"}]
    assert failing(lambda r: httpx.Response(422, json={"detail": detail})).kind == "too_long"


def raising(exc):
    def handler(request):
        raise exc
    return handler


def test_unreachable_api_and_client_timeout():
    assert failing(raising(httpx.ConnectError("refusé"))).kind == "unreachable"
    assert failing(raising(httpx.ReadTimeout("lent"))).kind == "timeout"


@pytest.mark.parametrize("response", [httpx.Response(200, text="pas du json"),
                                      httpx.Response(200, json={"inattendu": 1})])
def test_unexpected_success_body(response):
    assert failing(lambda r: response).kind == "bad_response"


# --- Feedback ---

def test_feedback_record_and_rating():
    answer = Answer(answer="Réponse", language="fr", sources=[cite(), cite(**EXCEL)])
    record = logic.feedback_record("Question ?", answer)
    assert record == {"question": "Question ?", "language": "fr", "answer": "Réponse",
                      "sources": ["DOC1", "DOC9"], "refused": False}
    assert [logic.rating_from(v) for v in (True, False, None, "x")] == [1, -1, None, None]


RECORD = {"question": "Ma question", "language": "ar", "answer": "Ma réponse",
          "sources": ["DOC1"], "refused": True}


def test_send_feedback_posts_the_record_and_its_rating():
    sent = {}

    def handler(request: httpx.Request) -> httpx.Response:
        sent.update(json.loads(request.content), path=request.url.path)
        return httpx.Response(201, json={"status": "saved"})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    assert logic.send_feedback(RECORD, -1, client=client) is True
    assert sent == {**RECORD, "rating": -1, "path": "/api/feedback"}


@pytest.mark.parametrize("handler", [lambda r: httpx.Response(503, json={"detail": "x"}),
                                     lambda r: httpx.Response(422, json={"detail": []}),
                                     raising(httpx.ConnectError("refusé"))])
def test_send_feedback_failure_returns_false_and_logs_no_text(handler, caplog):
    client = httpx.Client(transport=httpx.MockTransport(handler))
    with caplog.at_level(logging.INFO, logger="src.app.logic"):
        assert logic.send_feedback(RECORD, 1, client=client) is False
    assert "WARNING" in caplog.text
    assert "Ma question" not in caplog.text and "Ma réponse" not in caplog.text


# --- Contrat avec la vraie API (pipeline simulé) ---

@pytest.fixture(autouse=True)
def mock_env(monkeypatch):
    monkeypatch.delenv("RETRIEVER", raising=False)
    monkeypatch.setenv("GENERATOR", "fake")


def serve(monkeypatch, reranker=None, build=None):
    pipeline = RAGPipeline(MockRetriever(), reranker or MockReranker(), MockGenerator())
    monkeypatch.setattr(api, "build_pipeline", build or (lambda: pipeline))
    return TestClient(api.app)


def test_ui_reads_a_real_api_answer(monkeypatch):
    with serve(monkeypatch) as client:
        api.app.state.runtime.loading.result(timeout=10)
        answer = logic.ask("Comment s'inscrire ?", "fr", [], client=client, base_url="http://testserver")
    assert not answer.refused and answer.sources[0].doc_id == "doc-demo"
    assert "doc-demo" in logic.render_answer(answer)


@pytest.mark.parametrize("language", ["fr", "en", "ar"])
def test_ui_reads_a_real_api_refusal(monkeypatch, language):
    with serve(monkeypatch, MockReranker(threshold=0.95)) as client:
        api.app.state.runtime.loading.result(timeout=10)
        answer = logic.ask("Quelle est la date limite de dépôt du rapport ?", language, [], client=client,
                           base_url="http://testserver")
    assert answer.refused and answer.answer == refusal_message(language) and not answer.sources


def test_ui_gets_503_while_the_api_loads(monkeypatch):
    release = threading.Event()
    ready = RAGPipeline(MockRetriever(), MockReranker(), MockGenerator())

    def slow_build():
        release.wait(timeout=10)
        return ready

    try:
        with serve(monkeypatch, build=slow_build) as client:
            with pytest.raises(logic.ApiError) as error:
                logic.ask("Question ?", "fr", [], client=client, base_url="http://testserver")
            assert error.value.kind == "loading"
    finally:
        release.set()
