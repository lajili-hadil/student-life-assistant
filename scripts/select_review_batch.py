"""Sous-lot de questions à relire, tiré du pré-tri de la banque (scan_a_relire.csv).

Demande du membre 4 (7 décembre) : 40 questions, en priorité les `Not_Documented` à score
élevé (étiquette peut-être fausse), complétées par des questions utiles aux étudiants.

Règle de sélection (déterministe, sans modèle) :
1. toutes les questions étiquetées Not_Documented en tranche haute ;
2. complément jusqu'à --size parmi les questions étiquetées Answerable en tranche haute,
   une seule par intention, en servant d'abord les langues puis les catégories les moins
   représentées dans le lot, et à égalité le score le plus élevé.

Les propositions et les scores restent une aide au tri : aucune réponse n'est validée
automatiquement. Exemple :
    python -m scripts.select_review_batch
"""

from __future__ import annotations

import argparse
import csv
from collections import Counter
from pathlib import Path

DEFAULT_IN = Path("docs/results/question_bank_scan/scan_a_relire.csv")
# Optional selection experiment. The sole annotation lot is M4's LOT_40_A_ANNOTER.csv.
DEFAULT_OUT = Path("tmp/question_bank_selection_proposal.csv")


def read_rows(path: Path) -> list[dict]:
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def labels(row: dict) -> set[str]:
    return {x.strip() for x in row["submitted_answerability"].split(";") if x.strip()}


def select(rows: list[dict], size: int = 40) -> list[dict]:
    priority = [r for r in rows if "Not_Documented" in labels(r) and r["band"] == "haut"]
    priority.sort(key=lambda r: -float(r["top_score"]))
    chosen = [{**r, "motif_selection": "Not_Documented à score élevé : étiquette à vérifier"}
              for r in priority[:size]]
    taken = {r["qid"] for r in chosen}
    intents = {r["intent"] for r in chosen}
    pool = [r for r in rows if r["qid"] not in taken and "Answerable" in labels(r) and r["band"] == "haut"]
    while len(chosen) < size:
        langs = Counter(r["language"] for r in chosen)
        cats = Counter(r["category"] for r in chosen)
        candidates = [r for r in pool if r["intent"] not in intents]
        if not candidates:
            break
        best = min(candidates, key=lambda r: (langs[r["language"]], cats[r["category"]],
                                              -float(r["top_score"]), r["qid"]))
        chosen.append({**best, "motif_selection": "Complément : question étudiante Answerable, "
                                                   "langue et catégorie peu représentées"})
        intents.add(best["intent"])
        pool.remove(best)
    return chosen


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--scan", type=Path, default=DEFAULT_IN)
    ap.add_argument("--size", type=int, default=40)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = ap.parse_args()

    rows = read_rows(args.scan)
    batch = select(rows, args.size)
    cols = ["motif_selection", *rows[0].keys()]
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with open(args.out, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(batch)
    print(f"{len(batch)} questions -> {args.out}")
    print("Langues :", dict(Counter(r["language"] for r in batch)))
    print("Motifs :", dict(Counter(r["motif_selection"].split(" :")[0] for r in batch)))


if __name__ == "__main__":
    main()
