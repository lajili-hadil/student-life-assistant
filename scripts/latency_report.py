"""Calculs et rapport Markdown de scripts/measure_latency.py (étape 8, M5). Aucun accès réseau."""

from __future__ import annotations

import math
import os
import platform
import re
import subprocess
from dataclasses import dataclass, field
from urllib.parse import urlsplit

LANGS = ("fr", "en", "ar")
STAGES = ("retrieve", "rerank", "generate")
KINDS = ("generated", "refused")  # les autres types de mesure : timeout, error
MIN_N_P95 = 20  # en dessous, le p95 n'est qu'indicatif
# Variables décrites dans le rapport (liste blanche : jamais DATABASE_URL, HF_TOKEN, mots de passe)
ENV_WHITELIST = ("RETRIEVER", "RERANKER", "RERANK_THRESHOLD", "GENERATOR", "LLM_MODEL", "LLM_QUANT",
                 "LLM_ADAPTER", "EMBEDDING_MODEL", "RERANKER_MODEL", "K_RETRIEVE", "CORPUS_SNAPSHOT",
                 "API_TIMEOUT_S")
MODEL_VARS = ("LLM_MODEL", "LLM_ADAPTER", "LLM_QUANT", "EMBEDDING_MODEL", "RERANKER_MODEL")
LEVERS = (  # (levier, étages visés, à vérifier)
    ("Reranker sur GPU", ("rerank",), "Relancer la mesure avec le reranker sur GPU et comparer `rerank`."),
    ("K_RETRIEVE plus petit", ("retrieve", "rerank"),
     "Le reranker traite K_RETRIEVE passages ; vérifier le rappel (évaluation M1/M2) avant de le baisser."),
    ("Fusion de l'adaptateur LoRA dans le modèle", ("generate",),
     "Comparer `generate` avec LLM_ADAPTER et avec le modèle fusionné, à réponses égales."),
    ("max_new_tokens=256", ("generate",), "Vérifier que les réponses et leurs citations ne sont pas tronquées."),
    ("LLM servi sur une machine distante", ("generate",),
     "Ajoute le temps réseau ; comparer la latence client à `generate`."),
)


@dataclass
class Measure:
    qid: str
    source: str
    language: str
    answerable: bool | None
    run: int
    kind: str  # generated, refused, timeout ou error
    http_status: int | None
    latency_ms: float
    stages: dict[str, float] = field(default_factory=dict)


# --- Calculs -------------------------------------------------------------------------------------

def percentile(values: list[float], q: float) -> float | None:
    """Percentile q (0 à 100) par interpolation linéaire (comme numpy) ; None si `values` est vide."""
    if not values:
        return None
    xs = sorted(values)
    pos = (len(xs) - 1) * q / 100
    low, high = math.floor(pos), math.ceil(pos)
    return xs[low] + (xs[high] - xs[low]) * (pos - low)


def stats(values: list[float]) -> dict:
    return {"n": len(values), "p50": percentile(values, 50), "p95": percentile(values, 95),
            "max": max(values) if values else None}


def _in_lang(m: Measure, lang: str) -> bool:
    return lang == "toutes" or m.language == lang


def latency_rows(measures: list[Measure]) -> list[tuple[str, str, dict]]:
    """(langue, type, stats) : une ligne par langue et « toutes », refus séparés des réponses générées."""
    return [(lang, kind, stats([m.latency_ms for m in measures if m.kind == kind and _in_lang(m, lang)]))
            for lang in (*LANGS, "toutes") for kind in KINDS]


def failure_counts(measures: list[Measure]) -> dict[str, dict[str, int]]:
    out = {}
    for lang in (*LANGS, "toutes"):
        ms = [m for m in measures if _in_lang(m, lang)]
        out[lang] = {"sent": len(ms), "error": sum(m.kind == "error" for m in ms),
                     "timeout": sum(m.kind == "timeout" for m in ms)}
    return out


def stage_rows(measures: list[Measure]) -> list[tuple[str, str, dict]]:
    """(type, étage, stats) pour les étages reçus (toutes langues)."""
    rows = []
    for kind in KINDS:
        for stage in STAGES:
            values = [m.stages[stage] for m in measures if m.kind == kind and stage in m.stages]
            if values:
                rows.append((kind, stage, stats(values)))
    return rows


# --- Description de l'environnement ----------------------------------------------------------------

def safe_value(value: str) -> str:
    """Un chemin local est réduit à son nom (pas de dossier personnel dans un rapport versionné)."""
    if re.match(r"^([A-Za-z]:[\\/]|[\\/]|~)", value):
        return re.split(r"[\\/]", value.rstrip("\\/"))[-1]
    return value


def env_snapshot(environ) -> dict[str, str]:
    return {key: safe_value(environ[key]) for key in ENV_WHITELIST if environ.get(key)}


def describe_api(url: str) -> str:
    """Adresse locale telle quelle ; une adresse distante (tunnel) n'est pas écrite dans le rapport."""
    parts = urlsplit(url)
    if parts.hostname in ("127.0.0.1", "localhost", "::1"):
        return f"{parts.scheme}://{parts.netloc.rpartition('@')[2]}"
    return f"{parts.scheme}, hôte distant (adresse non reportée)"


def _run(*cmd: str) -> str:
    return subprocess.run(cmd, capture_output=True, text=True, check=True, timeout=10).stdout.strip()


def describe_hardware() -> str:
    parts = [platform.platform(), f"{os.cpu_count()} CPU logiques", f"Python {platform.python_version()}"]
    try:
        parts.append("GPU : " + " ; ".join(
            _run("nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader").splitlines()))
    except (OSError, subprocess.SubprocessError):
        parts.append("pas de GPU NVIDIA détecté")
    return ", ".join(parts)


def git_commit() -> str:
    try:
        dirty = _run("git", "status", "--porcelain", "--untracked-files=no")
        return _run("git", "rev-parse", "--short", "HEAD") + (" (arbre modifié)" if dirty else "")
    except (OSError, subprocess.SubprocessError):
        return "inconnu"


# --- Rapport -------------------------------------------------------------------------------------

def _cells(st: dict) -> list[str]:
    star = "*" if st["n"] < MIN_N_P95 else ""
    return [str(st["n"]), f"{st['p50']:.0f}", f"{st['p95']:.0f}{star}", f"{st['max']:.0f}"]


def _stage_p50(measures: list[Measure], stages: tuple[str, ...]) -> float | None:
    p50 = {stage: st["p50"] for kind, stage, st in stage_rows(measures) if kind == "generated"}
    return sum(p50[s] for s in stages) if all(s in p50 for s in stages) else None


def render_markdown(measures: list[Measure], meta: dict) -> str:
    """`meta` : config, date, commit, hardware, api, timeout, repeat, target_s, waited, warmup (mesures),
    env (env_snapshot), files (descriptions des fichiers de questions)."""
    target_ms = meta["target_s"] * 1000
    out = [f"# Mesure de latence : {meta['config']} ({meta['date']})", "",
           f"- Commit : {meta['commit']}", f"- Matériel : {meta['hardware']}",
           f"- API : {meta['api']} ; timeout client {meta['timeout']:.0f} s ; {meta['repeat']} passe(s)",
           *(f"- Questions, {info}" for info in meta["files"]),
           f"- Préchauffage : API prête après {meta['waited']:.0f} s d'attente ; "
           + ", ".join(f"{m.language} {m.latency_ms:.0f} ms ({m.kind})" for m in meta["warmup"])
           + " (hors statistiques)",
           "- Temps par étage : " + ("reçus (Server-Timing)" if any(m.stages for m in measures)
                                     else "non exposés (lancer l'API avec API_DEBUG_TIMINGS=1)"),
           "", "## Latence de bout en bout (ms)", "",
           "| Langue | Type | n | p50 | p95 | max |", "|---|---|---|---|---|---|"]
    out += [f"| {lang} | {kind} | " + " | ".join(_cells(st)) + " |"
            for lang, kind, st in latency_rows(measures) if st["n"]]
    out += ["", f"\\* n < {MIN_N_P95} : p95 indicatif. Erreurs et timeouts sont exclus des percentiles.",
            "", "## Erreurs et timeouts", "", "| Langue | Envoyées | Erreurs | Timeouts |", "|---|---|---|---|"]
    out += [f"| {lang} | {c['sent']} | {c['error']} | {c['timeout']} |"
            for lang, c in failure_counts(measures).items()]
    rows = stage_rows(measures)
    if rows:
        out += ["", "## Temps par étage (ms, toutes langues)", "", "| Type | Étage | n | p50 | p95 | max |",
                "|---|---|---|---|---|---|"]
        out += [f"| {kind} | {stage} | " + " | ".join(_cells(st)) + " |" for kind, stage, st in rows]
    out += ["", "## Verdict", ""]
    for label, kinds in (("des réponses générées", ("generated",)), ("de toutes les réponses", KINDS)):
        p95 = percentile([m.latency_ms for m in measures if m.kind in kinds], 95)
        verdict = ("aucune mesure" if p95 is None else f"{p95 / 1000:.1f} s, objectif de {meta['target_s']:g} s "
                   + ("tenu" if p95 <= target_ms else "dépassé"))
        out.append(f"- p95 {label}, toutes langues : {verdict}")
    out += ["", "## Environnement du script (sans secret)", "",
            "- Modèles : " + (", ".join(f"{k}={v}" for k, v in meta["env"].items() if k in MODEL_VARS)
                             or "non définis (valeurs par défaut du code)"),
            *(f"- {k}={v}" for k, v in meta["env"].items() if k not in MODEL_VARS)]
    out += ["", f"## Leviers pour passer sous {meta['target_s']:g} s", "",
            ("Aucun gain n'est chiffré ici : il sera à estimer après la mesure réelle (Kaggle, étape 5). "
             "La durée mesurée de l'étage visé donne la borne haute du gain."), "",
            "| Levier | Étage visé | p50 mesuré (ms) | Gain estimé | À vérifier |", "|---|---|---|---|---|"]
    for lever, stages, check in LEVERS:
        p50 = _stage_p50(measures, stages)
        out.append(f"| {lever} | {' + '.join(stages)} | {'n/d' if p50 is None else f'{p50:.0f}'} "
                   f"| à chiffrer après la mesure réelle | {check} |")
    return "\n".join(out) + "\n"
