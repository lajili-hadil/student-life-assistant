"""Test de fumée du pipeline par HTTP (étape 5, M5) : 3 questions par langue, dont une sans réponse.

    python -m scripts.smoke_pipeline [--api-url http://127.0.0.1:8000] [--wait 600] [--strict]

Pour chaque question : langue demandée -> reçue, refus, nombre de sources, marqueurs ([p1] ou [1]),
latence, et l'en-tête Server-Timing s'il est présent (API démarrée avec API_DEBUG_TIMINGS=1).
Code de sortie : 0 si tout est conforme ; 1 si une erreur HTTP apparaît ou si une réponse attendue
manque (question à réponse refusée, vide ou sans source) ; --strict : aussi si une question sans
réponse n'est pas refusée (sinon simple avertissement : le retriever mock ne refuse jamais).
"""

from __future__ import annotations

import argparse
import os
import re
import sys
import time

import httpx

DEFAULT_API_URL = "http://127.0.0.1:8000"
MARKER = re.compile(r"\[(p?)(\d+)\]")

# (qid DEV, langue, question, une réponse est attendue) : jeu DEV de M4, copié sans modification.
CASES = [
    ("DEV002", "fr", "Quels documents présenter à l’entreprise pour demander un stage ?", True),
    ("DEV009", "fr", "Quels documents remettre à l’administration après le stage ?", True),
    ("DEV019", "fr", "Combien de jours faut-il pour obtenir la lettre d’affectation ?", False),
    ("DEV014", "en", "What must I submit to the administration after the internship?", True),
    ("DEV015", "en", "When must I give the internship assignment document to the company?", True),
    ("DEV022", "en", "How can I replace a lost internship assignment letter?", False),
    ("DEV017", "ar", "ما هي الوثائق التي يجب تسليمها للإدارة بعد نهاية التربص؟", True),
    ("DEV018", "ar", "متى يجب تسليم وثيقة التعيين إلى المؤسسة؟", True),
    ("DEV024", "ar", "كم تبلغ رسوم التسجيل الحالية؟", False),
]


def ask(client: httpx.Client, qid: str, language: str, question: str, expect_answer: bool):
    """Pose une question ; renvoie (ligne affichée, erreurs, avertissements)."""
    head = f"{qid} {language}"
    start = time.perf_counter()
    try:
        res = client.post("/api/chat", json={"question": question, "language": language})
    except httpx.HTTPError as exc:
        return f"{head}  ERREUR {type(exc).__name__}", ["erreur HTTP"], []
    seconds = time.perf_counter() - start
    if res.status_code != 200:
        return f"{head}  ERREUR HTTP {res.status_code} ({seconds:.1f} s)", [f"HTTP {res.status_code}"], []
    try:
        body = res.json()
        text, refused = body["answer"], bool(body["refused"])
        sources, got = len(body["sources"]), body["language"]
    except (ValueError, KeyError, TypeError):
        return f"{head}  ERREUR réponse invalide ({seconds:.1f} s)", ["réponse invalide"], []
    found = list(MARKER.finditer(text))
    problems, warnings = [], []
    if expect_answer and (refused or not text.strip() or not sources):
        problems.append("réponse attendue absente (refus, texte vide ou sans source)")
    if not expect_answer and not refused:
        warnings.append("question sans réponse non refusée")
    if got != language:
        warnings.append(f"langue reçue : {got}")
    # Les marqueurs [k] numérotent les sources affichées ; [pN] est l'ancien format (non vérifiable).
    warnings += [f"marqueur {m.group(0)} sans source" for m in found
                 if not m.group(1) and int(m.group(2)) > sources]
    timing = res.headers.get("server-timing")
    line = (f"{head}->{got}  refus={'oui' if refused else 'non'}  sources={sources}  "
            f"marqueurs={''.join(m.group(0) for m in found) or '-'}  {seconds:.1f} s"
            + (f"  [{timing}]" if timing else ""))
    return line, problems, warnings


def run_cases(client: httpx.Client, cases=CASES, out=print) -> tuple[list[str], list[str]]:
    """Pose toutes les questions ; renvoie (erreurs, avertissements), préfixés par le qid."""
    errors, warnings = [], []
    for qid, language, question, expect_answer in cases:
        line, problems, notes = ask(client, qid, language, question, expect_answer)
        out(line)
        errors += [f"{qid} : {p}" for p in problems]
        warnings += [f"{qid} : {w}" for w in notes]
    return errors, warnings


def wait_ready(client: httpx.Client, seconds: float) -> bool:
    deadline = time.monotonic() + seconds
    while True:
        try:
            if client.get("/ready").status_code == 200:
                return True
        except httpx.HTTPError:
            pass
        if time.monotonic() >= deadline:
            return False
        time.sleep(2)


def main(argv=None, client: httpx.Client | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--api-url", default=os.getenv("API_URL") or DEFAULT_API_URL)
    p.add_argument("--timeout", type=float, default=120, help="timeout client par question (s)")
    p.add_argument("--wait", type=float, default=0, help="attente de /ready avant les questions (s)")
    p.add_argument("--strict", action="store_true", help="une question sans réponse non refusée échoue")
    args = p.parse_args(argv)
    client = client or httpx.Client(base_url=args.api_url, timeout=args.timeout)
    if args.wait and not wait_ready(client, args.wait):
        print(f"erreur : {args.api_url}/ready ne répond pas 200 après {args.wait:.0f} s", file=sys.stderr)
        return 1
    errors, warnings = run_cases(client)
    if args.strict:
        errors += [w for w in warnings if "non refusée" in w]
        warnings = [w for w in warnings if "non refusée" not in w]
    for kind, items in (("ECHEC", errors), ("AVERTISSEMENT", warnings)):
        for item in items:
            print(f"{kind} {item}")
    print(f"{len(CASES)} questions, {len(errors)} échec(s), {len(warnings)} avertissement(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
