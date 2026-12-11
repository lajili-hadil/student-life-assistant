"""Tests de scripts/latency_report.py : calculs et rapport Markdown (aucun réseau)."""

import numpy as np
import pytest

from scripts import latency_report as lr


def measure(language="fr", kind="generated", latency_ms=100.0, stages=None) -> lr.Measure:
    return lr.Measure("Q", "dev", language, True, 1, kind, 200, latency_ms, stages or {})


META = {"config": "test", "date": "2026-05-01", "commit": "abc1234", "hardware": "machine de test",
        "api": "http://127.0.0.1:8000", "timeout": 90, "repeat": 1, "target_s": 8.0, "waited": 3.2,
        "warmup": [measure("fr", latency_ms=1200)], "env": {"LLM_MODEL": "qwen", "K_RETRIEVE": "20"},
        "files": ["`dev.jsonl` : 3 questions, sha256 0123456789ab"]}


@pytest.mark.parametrize("q", [0, 50, 95, 100])
def test_percentile_matches_numpy(q):
    values = list(np.random.default_rng(0).uniform(0, 10_000, size=37))
    assert lr.percentile(values, q) == pytest.approx(float(np.percentile(values, q)))


def test_percentile_edge_cases():
    assert lr.percentile([], 95) is None and lr.percentile([42.0], 95) == 42.0
    assert lr.stats([]) == {"n": 0, "p50": None, "p95": None, "max": None}
    assert lr.stats([1, 3, 2]) == {"n": 3, "p50": 2, "p95": pytest.approx(2.9), "max": 3}


def test_rows_separate_refusals_and_generated_answers_per_language():
    measures = [measure("fr", "generated", 100), measure("fr", "generated", 300), measure("fr", "refused", 20),
                measure("en", "generated", 900), measure("en", "timeout", 90_000), measure("ar", "error", 5)]
    rows = {(lang, kind): st for lang, kind, st in lr.latency_rows(measures)}
    assert rows["fr", "generated"]["n"] == 2 and rows["fr", "generated"]["p50"] == 200
    assert rows["fr", "refused"]["max"] == 20
    assert rows["en", "generated"]["n"] == 1 and rows["en", "refused"]["n"] == 0
    assert rows["ar", "generated"]["n"] == 0  # erreurs et timeouts hors percentiles
    assert rows["toutes", "generated"]["n"] == 3
    counts = lr.failure_counts(measures)
    assert counts["en"] == {"sent": 2, "error": 0, "timeout": 1} and counts["toutes"]["error"] == 1


def test_stage_rows_only_use_received_stages():
    measures = [measure(stages={"retrieve": 10, "rerank": 30}), measure(stages={"retrieve": 20, "rerank": 50}),
                measure(kind="refused", stages={"retrieve": 5}), measure()]
    rows = {(kind, stage): st for kind, stage, st in lr.stage_rows(measures)}
    assert set(rows) == {("generated", "retrieve"), ("generated", "rerank"), ("refused", "retrieve")}
    assert rows["generated", "rerank"]["p50"] == 40


def test_env_snapshot_is_a_whitelist_without_secrets_or_local_paths():
    env = {"DATABASE_URL": "postgresql://u:pw@h/db", "HF_TOKEN": "hf_x", "RETRIEVER": "dense",
           "LLM_MODEL": "C:\\Users\\moi\\models\\qwen", "LLM_ADAPTER": "/kaggle/working/lora", "K_RETRIEVE": "",
           "EMBEDDING_MODEL": "BAAI/bge-m3"}
    assert lr.env_snapshot(env) == {"RETRIEVER": "dense", "LLM_MODEL": "qwen", "LLM_ADAPTER": "lora",
                                    "EMBEDDING_MODEL": "BAAI/bge-m3"}


def test_api_label_does_not_report_remote_hosts_or_credentials():
    assert lr.describe_api("http://127.0.0.1:8000") == "http://127.0.0.1:8000"
    assert lr.describe_api("http://moi:pw@localhost:8051") == "http://localhost:8051"
    assert "tunnel" not in lr.describe_api("https://user:pw@tunnel.example.com/x")


def test_report_without_stage_times_says_so_and_levers_have_no_measure():
    report = lr.render_markdown([measure(latency_ms=2000), measure("en", "refused", 50)], META)
    assert "non exposés (lancer l'API avec API_DEBUG_TIMINGS=1)" in report and "## Temps par étage" not in report
    assert "| fr | generated | 1 | 2000 | 2000* | 2000 |" in report  # * : n < 20
    assert "p95 des réponses générées, toutes langues : 2.0 s, objectif de 8 s tenu" in report
    levers = report.split("## Leviers pour passer sous 8 s")[1]
    assert levers.count("à chiffrer après la mesure réelle") == len(lr.LEVERS) and "| n/d |" in levers
    assert [t for t in report.splitlines() if t.startswith("## ")][-1].startswith("## Leviers")


def test_report_with_stage_times_and_missed_target():
    measures = [measure(latency_ms=9000, stages={"retrieve": 10, "rerank": 300, "generate": 8500}),
                measure(latency_ms=9500, stages={"retrieve": 30, "rerank": 500, "generate": 8900})]
    report = lr.render_markdown(measures, META)
    assert "9.5 s, objectif de 8 s dépassé" in report and "## Temps par étage" in report
    assert "| K_RETRIEVE plus petit | retrieve + rerank | 420 |" in report  # p50 retrieve 20 + rerank 400
    assert "| Reranker sur GPU | rerank | 400 |" in report
    assert "- Modèles : LLM_MODEL=qwen" in report and "- K_RETRIEVE=20" in report
