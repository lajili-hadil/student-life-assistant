"""Interface React servie par l'API : repli index.html, routes de l'API intactes, DEMO_MODE."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.api.frontend import docs_kwargs, is_front_route, mount_frontend

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def dist(tmp_path):
    (tmp_path / "secret.txt").write_text("hors du dossier servi", encoding="utf-8")
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<!doctype html><title>Esprimo</title>", encoding="utf-8")
    (dist / "assets" / "app-1a2b.js").write_text("console.log(1)", encoding="utf-8")
    (dist / "favicon-32.png").write_bytes(b"png")
    return dist


def build_app(dist, **kwargs):
    app = FastAPI(**kwargs)
    for path in ("/health", "/ready", "/api/ping"):
        app.get(path)(lambda: {"status": "ok"})
    mount_frontend(app, dist)  # en dernier, comme dans src/api/main.py
    return TestClient(app)


def test_serves_index_and_files_with_their_cache_rules(dist):
    client = build_app(dist)
    home = client.get("/")
    assert home.status_code == 200 and "Esprimo" in home.text and home.headers["cache-control"] == "no-cache"
    asset = client.get("/assets/app-1a2b.js")
    assert asset.status_code == 200 and "immutable" in asset.headers["cache-control"]
    assert client.get("/favicon-32.png").content == b"png"


@pytest.mark.parametrize("path", ["/conversation", "/a/b/c"])
def test_front_routes_get_index(dist, path):
    response = build_app(dist).get(path)
    assert response.status_code == 200 and "Esprimo" in response.text


def test_api_routes_are_not_masked(dist):
    client = build_app(dist)
    for path in ("/health", "/ready", "/api/ping"):
        assert client.get(path).json() == {"status": "ok"}
    for response in (client.get("/api/unknown"), client.get("/api/documents/x/y"), client.post("/api/unknown")):
        assert response.status_code in (404, 405) and "Esprimo" not in response.text
    assert "swagger" in client.get("/docs").text.lower()  # hors DEMO_MODE, /docs reste la route FastAPI


def test_missing_files_stay_404_and_nothing_outside_dist_is_served(dist):
    client = build_app(dist)
    for path in ("/assets/missing.js", "/missing.png", "/%2e%2e/secret.txt", "/../secret.txt", "/assets/../../secret.txt"):
        response = client.get(path)
        assert response.status_code == 404 and "hors du dossier" not in response.text


def test_without_dist_the_api_runs_alone(tmp_path, dist):
    assert not mount_frontend(FastAPI(), tmp_path / "absent")
    assert not mount_frontend(FastAPI(), tmp_path)  # dossier sans index.html
    app = FastAPI()
    assert mount_frontend(app, dist) and any(route.path == "" for route in app.routes)  # le Mount de « / »


@pytest.mark.parametrize(("path", "expected"), [
    ("", True), ("conversation", True), ("a/b", True),
    ("api", False), ("api/chat", False), ("health", False), ("ready", False), ("docs", False), ("redoc", False),
    ("assets/app.js", False), ("openapi.json", False), ("favicon.ico", False),
])
def test_is_front_route(path, expected):
    assert is_front_route(path) is expected


@pytest.mark.parametrize(("value", "expected"), [("1", True), ("true", True), (" ON ", True), ("", False), ("0", False), ("no", False)])
def test_demo_mode_values(monkeypatch, value, expected):
    monkeypatch.setenv("DEMO_MODE", value)
    assert bool(docs_kwargs()) is expected


def test_demo_mode_removes_docs_and_openapi_even_with_the_front_mounted(monkeypatch, dist):
    monkeypatch.setenv("DEMO_MODE", "1")
    client = build_app(dist, **docs_kwargs())
    assert [client.get(p).status_code for p in ("/docs", "/redoc", "/openapi.json")] == [404, 404, 404]
    assert client.get("/health").status_code == 200 and client.get("/").status_code == 200


PROBE = """
import json
from fastapi.testclient import TestClient
from src.api.main import app
with TestClient(app) as client:
    print(json.dumps({p: client.get(p).status_code for p in ("/", "/chat/1", "/health", "/api/nope", "/docs", "/openapi.json")}))
"""


def probe_real_app(demo, dist):
    """Statuts de la vraie application, importée dans un processus à part (DEMO_MODE et FRONTEND_DIST sont lus à l'import)."""
    env = {**os.environ, "GENERATOR": "fake", "DEMO_MODE": demo, "FRONTEND_DIST": str(dist)}
    done = subprocess.run([sys.executable, "-c", PROBE], check=False, cwd=ROOT, env=env, capture_output=True, text=True, timeout=120)
    assert done.returncode == 0, done.stderr[-800:]
    return json.loads(done.stdout.splitlines()[-1])


def test_real_app_serves_the_front_and_demo_mode_hides_the_docs(dist):
    front = {"/": 200, "/chat/1": 200, "/health": 200, "/api/nope": 404}
    assert probe_real_app("", dist) == {**front, "/docs": 200, "/openapi.json": 200}
    assert probe_real_app("1", dist) == {**front, "/docs": 404, "/openapi.json": 404}


def test_real_app_without_dist_answers_404_on_root(tmp_path):
    assert probe_real_app("", tmp_path / "absent") == {
        "/": 404, "/chat/1": 404, "/health": 200, "/api/nope": 404, "/docs": 200, "/openapi.json": 200}
