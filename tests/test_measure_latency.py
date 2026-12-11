"""Tests de scripts/measure_latency.py avec une API simulée (aucun réseau, rien écrit hors de tmp_path)."""

import csv
import datetime as dt
import json
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from scripts import measure_latency as ml
from src.api.main import app


def api(handler) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler), base_url="http://api.test")


def write_questions(path: Path, rows, bom=True) -> str:
    text = "\n\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n"
    path.write_text(text, encoding="utf-8-sig" if bom else "utf-8")
    return str(path)


def test_parse_server_timing():
    assert ml.parse_server_timing("retrieve;dur=12.3, rerank;dur=310.0;desc=x, generate;dur=2500") == {
        "retrieve": 12.3, "rerank": 310.0, "generate": 2500.0}
    assert ml.parse_server_timing("cache;dur=1, retrieve;dur=abc, ;dur=, rerank") == {}
    assert ml.parse_server_timing(None) == {}


def test_output_names_never_overwrite(tmp_path):
    assert ml.safe_name("Kaggle T4 / GPU!") == "Kaggle-T4-GPU" and ml.safe_name("///") == "mesure"
    (tmp_path / "2026-01-01_a.md").write_text("x")
    assert ml.unique_stem(tmp_path, "2026-01-01_a") == "2026-01-01_a-2"


def test_load_questions_reads_bom_and_validates(tmp_path):
    rows = [{"qid": "D1", "question": "Où ?", "language": "fr", "answerable": False, "extra": 1}]
    assert ml.load_questions(write_questions(tmp_path / "a.jsonl", rows), "dev") == [
        {"qid": "D1", "question": "Où ?", "language": "fr", "answerable": False, "source": "dev"}]
    with pytest.raises(ValueError, match="champ 'qid' manquant"):
        ml.load_questions(write_questions(tmp_path / "b.jsonl", [{"question": "?", "language": "fr"}]), "dev")
    with pytest.raises(ValueError, match="langue inconnue"):
        ml.load_questions(write_questions(tmp_path / "c.jsonl", [{**rows[0], "language": "es"}]), "dev")


@pytest.mark.skipif(not Path(ml.DEFAULT_DEV).exists() or not Path(ml.DEFAULT_CALIBRATION).exists(),
                    reason="données de M4 absentes")
def test_default_question_files_are_readable():
    for path in (ml.DEFAULT_DEV, ml.DEFAULT_CALIBRATION):
        rows = ml.load_questions(path, "x")
        assert rows and {r["language"] for r in rows} == set(ml.LANGS)


def test_ask_classifies_answers_errors_and_timeouts():
    question = {"qid": "Q1", "question": "?", "language": "fr", "answerable": True, "source": "dev"}

    def handler(request):
        what = request.headers["x-case"]
        if what == "timeout":
            raise httpx.ReadTimeout("lent", request=request)
        if what == "down":
            raise httpx.ConnectError("refusé", request=request)
        if what == "html":
            return httpx.Response(200, text="<html>")
        status, body = {"ok": (200, {"refused": False}), "refused": (200, {"refused": True}),
                        "504": (504, {"detail": "délai"}), "500": (500, {}), "422": (422, {})}[what]
        headers = {"server-timing": "retrieve;dur=5.0, generate;dur=7.5"} if what == "ok" else {}
        return httpx.Response(status, json=body, headers=headers)

    results = {}
    for case in ("ok", "refused", "504", "timeout", "500", "422", "down", "html"):
        client = api(handler)
        client.headers["x-case"] = case
        results[case] = ml.ask(client, question, 1, iter([10.0, 10.25]).__next__)
    assert {c: m.kind for c, m in results.items()} == {
        "ok": "generated", "refused": "refused", "504": "timeout", "timeout": "timeout",
        "500": "error", "422": "error", "down": "error", "html": "error"}
    assert results["ok"].latency_ms == 250 and results["ok"].stages == {"retrieve": 5.0, "generate": 7.5}
    assert results["500"].http_status == 500 and results["down"].http_status is None


class FakeTime:
    def __init__(self):
        self.now, self.sleeps = 0.0, []

    def clock(self):
        return self.now

    def sleep(self, seconds):
        self.sleeps.append(seconds)
        self.now += seconds


def test_wait_ready_polls_until_200_and_gives_up():
    calls = []

    def handler(request):
        calls.append(request.url.path)
        return httpx.Response(503 if len(calls) < 3 else 200)

    time = FakeTime()
    assert ml.wait_ready(api(handler), 60, 2.0, clock=time.clock, sleep=time.sleep) == 4.0
    assert time.sleeps == [2.0, 2.0] and set(calls) == {"/ready"}
    never = FakeTime()
    assert ml.wait_ready(api(lambda r: httpx.Response(503)), 5, 2.0, clock=never.clock, sleep=never.sleep) is None
    assert never.now == 6.0  # abandon à la première vérification après 5 s


def fake_api(request):
    if request.url.path == "/ready":
        return httpx.Response(200)
    question = json.loads(request.content)["question"]
    if "lent" in question:
        return httpx.Response(504, json={"detail": "délai"})
    body = {"answer": "RÉPONSE-SECRÈTE", "refused": "hors" in question}
    return httpx.Response(200, json=body, headers={"server-timing": "retrieve;dur=5.0, rerank;dur=20.0"})


def run_main(tmp_path, client, *extra):
    dev = write_questions(tmp_path / "dev.jsonl", [
        {"qid": "D1", "question": "Question FR ?", "language": "fr", "answerable": True},
        {"qid": "D2", "question": "Sujet hors corpus ?", "language": "fr", "answerable": False},
        {"qid": "D3", "question": "Question lent ?", "language": "fr", "answerable": True}])
    cal = write_questions(tmp_path / "cal.jsonl", [
        {"qid": "C1", "question": "English question?", "language": "en", "answerable": True}], bom=False)
    return ml.main(["--dev", dev, "--calibration", cal, "--out-dir", str(tmp_path / "out"), "--config", "T4 test",
                    "--hardware", "machine de test", *extra], client=client, sleep=lambda s: None,
                   now=lambda: dt.datetime(2026, 5, 1))


def test_main_writes_csv_and_markdown_without_texts_or_secrets(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("DATABASE_URL", "postgresql://u:MOTDEPASSE@h/db")
    monkeypatch.setenv("LLM_MODEL", "/home/moi/models/qwen")
    assert run_main(tmp_path, api(fake_api), "--repeat", "2") == 0
    out = tmp_path / "out"
    rows = list(csv.DictReader((out / "2026-05-01_T4-test.csv").open(encoding="utf-8")))
    assert tuple(rows[0]) == ml.CSV_COLUMNS and len(rows) == 8  # 4 questions x 2 passes, préchauffage exclu
    assert [r["kind"] for r in rows[:4]] == ["generated", "refused", "timeout", "generated"]
    assert rows[0]["retrieve_ms"] == "5.0" and rows[0]["generate_ms"] == "" and rows[0]["run"] == "1"
    report = (out / "2026-05-01_T4-test.md").read_text(encoding="utf-8")
    text = report + "".join(p.read_text(encoding="utf-8") for p in out.glob("*.csv")) + capsys.readouterr().out
    for forbidden in ("Question FR", "English question", "RÉPONSE-SECRÈTE", "MOTDEPASSE", "/home/moi"):
        assert forbidden not in text
    assert "machine de test" in report and "LLM_MODEL=qwen" in report and "## Erreurs et timeouts" in report
    assert "| fr | refused |" in report and "| en | generated |" in report
    assert "sha256" in report and "`dev.jsonl` : 3 questions" in report and "`cal.jsonl` : 1 questions" in report
    assert run_main(tmp_path, api(fake_api)) == 0 and (out / "2026-05-01_T4-test-2.md").exists()  # pas d'écrasement


def test_main_failure_exit_codes(tmp_path):
    assert run_main(tmp_path, api(lambda r: httpx.Response(503)), "--ready-timeout", "0") == 3
    assert ml.main(["--dev", str(tmp_path / "absent.jsonl")]) == 2
    assert not (tmp_path / "out").exists()


@pytest.fixture
def mock_api_env(monkeypatch):
    for name in ("RETRIEVER", "RERANKER", "RERANK_THRESHOLD", "API_TIMEOUT_S"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("GENERATOR", "fake")


def test_script_against_the_mock_api_reads_the_stage_timings(tmp_path, monkeypatch, mock_api_env):
    monkeypatch.setenv("API_DEBUG_TIMINGS", "1")
    with TestClient(app) as client:
        app.state.runtime.loading.result(timeout=10)
        assert run_main(tmp_path, client) == 0
    rows = list(csv.DictReader((tmp_path / "out" / "2026-05-01_T4-test.csv").open(encoding="utf-8")))
    assert [r["kind"] for r in rows] == ["generated"] * 4 and all(r["generate_ms"] for r in rows)
    assert "## Temps par étage" in (tmp_path / "out" / "2026-05-01_T4-test.md").read_text(encoding="utf-8")
