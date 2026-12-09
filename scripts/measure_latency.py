"""Mesure la latence de bout en bout de l'API (étape 8, M5). Seul /api/chat est appelé, par HTTP.

    python -m scripts.measure_latency --config kaggle-t4 [--api-url http://127.0.0.1:8000]

Déroulé : attente de /ready, préchauffage (une question par langue, hors statistiques), puis les
questions DEV et de calibration de M4 (lues sans être modifiées), une par une, `--repeat` fois.
Sorties dans docs/results/latency/<date>_<config>.csv (une ligne par question, sans texte de question
ni de réponse) et .md (voir scripts/latency_report.py). Les durées par étage viennent de l'en-tête
Server-Timing : l'API doit tourner avec API_DEBUG_TIMINGS=1. Matériel, commit et variables
d'environnement décrits sont ceux de la machine qui lance le script : le lancer à côté de l'API
(ou décrire le matériel avec --hardware).
Code de sortie : 0 si le rapport est écrit (même avec des erreurs mesurées), 2 si les entrées sont
inutilisables, 3 si l'API n'est jamais prête.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import json
import os
import re
import sys
import time
from pathlib import Path

import httpx

from scripts.latency_report import (
    LANGS,
    STAGES,
    Measure,
    describe_api,
    describe_hardware,
    env_snapshot,
    git_commit,
    render_markdown,
    safe_value,
)

DEFAULT_API_URL = "http://127.0.0.1:8000"
DEFAULT_DEV = "data/evaluation/dev/questions_dev.jsonl"
DEFAULT_CALIBRATION = "data/evaluation/calibration/v1_r2/calibration_annotations.jsonl"
DEFAULT_OUT_DIR = "docs/results/latency"
WARMUP = {"fr": "Comment s'inscrire ?", "en": "How do I register?", "ar": "كيف أسجل؟"}
CSV_COLUMNS = ("run", "qid", "source", "language", "answerable", "kind", "http_status", "latency_ms",
               *(f"{s}_ms" for s in STAGES))


def parse_server_timing(header: str | None) -> dict[str, float]:
    """`retrieve;dur=12.3, rerank;dur=310.0` -> {"retrieve": 12.3, "rerank": 310.0} (étages connus)."""
    out = {}
    for part in (header or "").split(","):
        name, _, rest = part.strip().partition(";dur=")
        try:
            out[name] = float(rest.split(";")[0])
        except ValueError:
            continue
    return {name: ms for name, ms in out.items() if name in STAGES}


def load_questions(path: str | Path, source: str) -> list[dict]:
    rows = []
    with open(path, encoding="utf-8-sig") as f:
        for number, line in enumerate(f, 1):
            if not line.strip():
                continue
            row = json.loads(line)
            try:
                question = {"qid": row["qid"], "question": row["question"], "language": row["language"],
                            "answerable": row.get("answerable"), "source": source}
            except KeyError as e:
                raise ValueError(f"{path}:{number}: champ {e} manquant") from None
            if question["language"] not in LANGS:
                raise ValueError(f"{path}:{number}: langue inconnue {question['language']!r}")
            rows.append(question)
    return rows


def ask(client: httpx.Client, q: dict, run: int, clock=time.perf_counter) -> Measure:
    kind, status, stages = "error", None, {}
    start = clock()
    try:
        res = client.post("/api/chat", json={"question": q["question"], "language": q["language"]})
        status = res.status_code
        if status == 200:
            kind = "refused" if res.json().get("refused") else "generated"
            stages = parse_server_timing(res.headers.get("server-timing"))
        elif status == 504:
            kind = "timeout"
    except httpx.TimeoutException:
        kind = "timeout"
    except (httpx.HTTPError, ValueError, AttributeError):  # connexion, JSON invalide
        kind = "error"
    return Measure(q["qid"], q["source"], q["language"], q["answerable"], run, kind, status,
                   (clock() - start) * 1000, stages)


def wait_ready(client: httpx.Client, timeout_s: float, interval_s: float = 2.0,
               clock=time.monotonic, sleep=time.sleep) -> float | None:
    """Attend que /ready réponde 200 ; renvoie le temps attendu (s), ou None après `timeout_s`."""
    start = clock()
    while True:
        try:
            if client.get("/ready").status_code == 200:
                return clock() - start
        except httpx.HTTPError:
            pass
        if clock() - start >= timeout_s:
            return None
        sleep(interval_s)


def file_info(path: str, count: int) -> str:
    digest = hashlib.sha256(Path(path).read_bytes()).hexdigest()[:12]
    return f"`{safe_value(path)}` : {count} questions, sha256 {digest}"


def write_csv(path: Path, measures: list[Measure]) -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(CSV_COLUMNS)
        for m in measures:
            writer.writerow([m.run, m.qid, m.source, m.language,
                             "" if m.answerable is None else int(m.answerable), m.kind,
                             m.http_status or "", f"{m.latency_ms:.1f}",
                             *(f"{m.stages[s]:.1f}" if s in m.stages else "" for s in STAGES)])


def safe_name(config: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "-", config).strip("-") or "mesure"


def unique_stem(out_dir: Path, stem: str) -> str:
    candidate, n = stem, 1
    while any((out_dir / f"{candidate}{ext}").exists() for ext in (".csv", ".md")):  # jamais d'écrasement
        n += 1
        candidate = f"{stem}-{n}"
    return candidate


def parse_args(argv) -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--api-url", default=DEFAULT_API_URL)
    p.add_argument("--dev", default=DEFAULT_DEV, help="questions DEV de M4 (JSONL)")
    p.add_argument("--calibration", default=DEFAULT_CALIBRATION, help="questions de calibration de M4 (JSONL)")
    p.add_argument("--out-dir", default=DEFAULT_OUT_DIR)
    p.add_argument("--config", default="local", help="nom de la configuration, dans les noms de fichiers")
    p.add_argument("--hardware", help="description du matériel de l'API (sinon celui de cette machine)")
    p.add_argument("--repeat", type=int, default=1, help="nombre de passes sur les questions")
    p.add_argument("--timeout", type=float, default=90, help="timeout client par question (s)")
    p.add_argument("--ready-timeout", type=float, default=600, help="attente maximale de /ready (s)")
    p.add_argument("--target", type=float, default=8.0, help="objectif de p95 (s)")
    args = p.parse_args(argv)
    if args.repeat < 1:
        p.error("--repeat doit être au moins 1")
    return args


def main(argv=None, client=None, clock=time.perf_counter, sleep=time.sleep, now=dt.datetime.now) -> int:
    args = parse_args(argv)
    try:
        sets = [(path, load_questions(path, source)) for source, path in
                (("dev", args.dev), ("calibration", args.calibration))]
    except (OSError, ValueError) as e:
        print(f"erreur : {e}", file=sys.stderr)
        return 2
    questions = [q for _, rows in sets for q in rows]
    client = client or httpx.Client(base_url=args.api_url, timeout=args.timeout)
    waited = wait_ready(client, args.ready_timeout, sleep=sleep)
    if waited is None:
        print(f"erreur : {args.api_url}/ready ne répond pas 200 après {args.ready_timeout:.0f} s", file=sys.stderr)
        return 3
    warmup = [ask(client, {"qid": f"warmup-{lang}", "source": "warmup", "language": lang,
                           "question": text, "answerable": None}, 0, clock)
              for lang, text in WARMUP.items()]
    measures: list[Measure] = []
    for run in range(1, args.repeat + 1):
        for q in questions:
            measures.append(ask(client, q, run, clock))
            print(f"[{len(measures)}/{len(questions) * args.repeat}] {q['language']} "
                  f"{measures[-1].kind} {measures[-1].latency_ms:.0f} ms")
    date = now().strftime("%Y-%m-%d")
    meta = {"config": args.config, "date": date, "commit": git_commit(), "api": describe_api(args.api_url),
            "hardware": args.hardware or describe_hardware(), "timeout": args.timeout, "repeat": args.repeat,
            "target_s": args.target, "waited": waited, "warmup": warmup, "env": env_snapshot(os.environ),
            "files": [file_info(path, len(rows)) for path, rows in sets]}
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = unique_stem(out_dir, f"{date}_{safe_name(args.config)}")
    write_csv(out_dir / f"{stem}.csv", measures)
    (out_dir / f"{stem}.md").write_text(render_markdown(measures, meta), encoding="utf-8", newline="\n")
    print(f"rapport : {out_dir / stem}.md et .csv")
    return 0


if __name__ == "__main__":
    sys.exit(main())
