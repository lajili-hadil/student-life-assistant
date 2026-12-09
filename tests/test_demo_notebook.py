"""Garde-fous de la démo Kaggle : notebook sans sortie ni secret, fichiers .env.demo-* sans secret."""

import ast
import json
import re
from pathlib import Path

import pytest

NOTEBOOK = Path("notebooks/demo_kaggle.ipynb")
SECRET = re.compile(r"hf_[A-Za-z0-9]{20,}|ghp_[A-Za-z0-9]{20,}|(?i:token|secret|password)\s*=\s*[\"'][^\"']{8,}")


def read_env(path: str) -> dict[str, str]:
    lines = (line.strip() for line in Path(path).read_text(encoding="utf-8").splitlines())
    return dict(line.split("=", 1) for line in lines if line and not line.startswith("#") and "=" in line)


@pytest.fixture(scope="module")
def cells():
    return json.loads(NOTEBOOK.read_text(encoding="utf-8"))["cells"]


def test_notebook_keeps_no_output_and_is_valid_python(cells):
    code = [cell for cell in cells if cell["cell_type"] == "code"]
    assert code
    for cell in code:
        source = "".join(cell["source"])
        assert cell["outputs"] == [] and cell["execution_count"] is None
        ast.parse(source)
        assert len(source.splitlines()) <= 30  # cellules courtes


def test_notebook_has_no_secret(cells):
    text = "\n".join("".join(cell["source"]) for cell in cells)
    assert not SECRET.search(text)
    assert 'get_secret("HF_TOKEN")' in text  # le jeton vient des secrets Kaggle


@pytest.mark.parametrize("path", [".env.demo-gpu", ".env.demo-cpu"])
def test_demo_env_files_have_no_secret_and_keep_documents_public(path):
    env = read_env(path)
    assert env["DOCUMENTS_PUBLIC_ONLY"] == "1" and env["API_URL"] == "http://127.0.0.1:8000"
    assert not [key for key, value in env.items() if value and re.search(r"TOKEN|SECRET|PASSWORD|KEY", key)]


def test_demo_gpu_env_matches_the_documented_configuration():
    env = read_env(".env.demo-gpu")
    assert (env["GENERATOR"], env["LLM_QUANT"], env["RETRIEVER"], env["RERANKER"]) == ("hf", "4bit", "dense", "cross")
    assert env["LLM_ADAPTER"] and env["API_DEBUG_TIMINGS"] == "1" and "RERANK_THRESHOLD" not in env
    assert read_env(".env.demo-cpu")["GENERATOR"] == "fake"
