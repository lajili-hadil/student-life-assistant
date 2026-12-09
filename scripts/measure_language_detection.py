"""Mesure la détection de langue (src/api/language.py) sur les questions DEV et de calibration de M4.

    python -m scripts.measure_language_detection [--dev CHEMIN] [--calibration CHEMIN]

Les deux jeux sont lus sans être modifiés ; la langue attendue est le champ `language` de chaque
question. Affiche un tableau Markdown (justes / questions, par langue et par jeu) à coller dans une
description de PR, puis les questions mal ou pas détectées (identifiants seulement, pas de texte).
Une question ambiguë (None) n'est pas comptée juste ; sans historique, l'API la traiterait comme du
français : la dernière ligne donne l'exactitude avec ce repli.
Code de sortie : 0 si la mesure est faite, 2 si un jeu est illisible.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from src.api.language import detect_language, resolve_language

DEFAULT_DEV = "data/evaluation/dev/questions_dev.jsonl"
DEFAULT_CALIBRATION = "data/evaluation/calibration/v1_r2/calibration_annotations.jsonl"
LANGS = ("fr", "en", "ar")


def load_questions(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as file:
        return [json.loads(line) for line in file if line.strip()]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--dev", type=Path, default=Path(DEFAULT_DEV))
    parser.add_argument("--calibration", type=Path, default=Path(DEFAULT_CALIBRATION))
    args = parser.parse_args(argv)

    results = []  # (jeu, question, langue détectée)
    for name, path in (("DEV", args.dev), ("Calibration", args.calibration)):
        try:
            results += [(name, row, detect_language(row["question"])) for row in load_questions(path)]
        except (OSError, ValueError, KeyError) as error:
            print(f"jeu {name} illisible ({path}) : {error!r}", file=sys.stderr)
            return 2

    columns = ("DEV", "Calibration", "Total")
    print("| Langue | " + " | ".join(columns) + " |")
    print("|---|" + "---|" * len(columns))
    for lang in (*LANGS, None):
        cells = []
        for column in columns:
            wanted = [(row, found) for name, row, found in results
                      if column in (name, "Total") and lang in (None, row["language"])]
            cells.append(f"{sum(found == row['language'] for row, found in wanted)}/{len(wanted)}")
        print(f"| {lang or 'Toutes'} | " + " | ".join(cells) + " |")

    misses = [(name, row, found) for name, row, found in results if found != row["language"]]
    print()
    if misses:
        print("Non détectées ou fausses :")
        for name, row, found in misses:
            print(f"- {name} {row['qid']} : attendue {row['language']}, détectée {found or 'ambiguë'}")
    else:
        print("Aucune question non détectée ou fausse.")
    fallback = sum(resolve_language(row["question"], [], None).language == row["language"]
                   for _, row, _ in results)
    print(f"\nSans historique, avec repli sur fr : {fallback}/{len(results)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
