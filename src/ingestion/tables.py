"""Mise en forme des feuilles Excel extraites par le membre 4 (plans d'études).

Le texte d'une feuille arrive sous forme de cellules : « B4=UML | C4=Conception… | D4=4 ».
Indexé tel quel, il est mauvais pour les embeddings (coordonnées, colonnes sans nom) et un
découpage par mots coupe les lignes de module. On le transforme en une ligne lisible par
module, avec le nom des colonnes, regroupée par semestre :

    Feuille 3A — semestre S1
    UE : Modélisation et Programmation Objet ; Module : Langage de Modélisation (UML) ; ECTS : 4 ; …

Règles prudentes : les colonnes sans en-tête sont ignorées (aucun libellé inventé) ; une UE
fusionnée sur plusieurs lignes est reportée sur les lignes suivantes ; un libellé d'UE coupé
sur deux lignes (la suite commence par une minuscule, ex. « d’applications II ») est recollé ;
les lignes « Total » sont gardées comme total du semestre ; les marqueurs de semestre
(S1, S2…) ouvrent un nouveau groupe. Sans marqueur, aucun semestre n'est attribué.
"""

from __future__ import annotations

import re

_CELL = re.compile(r"^([A-Z]{1,2})(\d+)=(.*)$")
_SEMESTER = re.compile(r"^S\d{1,2}$")
_HEADER_HINTS = {"module", "ects", "ue"}


def parse_cells(text: str) -> tuple[str | None, dict[int, dict[str, str]]]:
    """Retourne (nom de feuille, {ligne: {colonne: valeur}})."""
    sheet = None
    rows: dict[int, dict[str, str]] = {}
    for line in text.splitlines():
        line = line.strip()
        if line.lower().startswith("feuille "):
            sheet = line[8:].strip()
            continue
        for part in line.split(" | "):
            m = _CELL.match(part.strip())
            if m:
                col, row, value = m.group(1), int(m.group(2)), " ".join(m.group(3).split())
                if value:
                    rows.setdefault(row, {})[col] = value
    return sheet, rows


def render_sheet(text: str) -> list[tuple[str, list[str]]]:
    """Groupes (titre, lignes) : un groupe par semestre, une ligne lisible par module.

    Retourne [] si la feuille n'a pas d'en-tête reconnaissable (le texte brut sera utilisé).
    """
    sheet, rows = parse_cells(text)
    header_row = next((r for r in sorted(rows)
                       if sum(v.strip().lower() in _HEADER_HINTS for v in rows[r].values()) >= 2), None)
    if header_row is None:
        return []
    headers = rows[header_row]
    ue_col = next((c for c, v in headers.items() if v.strip().lower() == "ue"), None)
    label = f"Feuille {sheet}" if sheet else "Feuille"
    if ue_col:
        _join_split_labels(rows, ue_col, header_row)

    groups: list[tuple[str, list[str]]] = []
    current_title, current = label, []
    last_ue = None
    for r in sorted(rows):
        if r <= header_row:
            continue
        cells = rows[r]
        values = list(cells.values())
        if len(values) == 1 and _SEMESTER.match(values[0]):
            if current:
                groups.append((current_title, current))
            current_title, current = f"{label} — semestre {values[0]}", []
            continue
        if ue_col:
            if ue_col in cells:
                last_ue = cells[ue_col]
            elif last_ue:
                cells = {ue_col: last_ue, **cells}
        cols = sorted(cells, key=lambda c: (len(c), c))
        if any(cells[c].strip().lower() == "total" for c in cols):
            named = [(headers[c], cells[c]) for c in cols if c in headers and cells[c].strip().lower() != "total"]
            if named:
                current.append("Total du semestre ; " + " ; ".join(f"{h} : {v}" for h, v in named))
            continue
        named = [(headers[c], cells[c]) for c in cols if c in headers]
        if len(named) >= 2:
            current.append(" ; ".join(f"{h} : {v}" for h, v in named))
    if current:
        groups.append((current_title, current))
    return groups


def _join_split_labels(rows: dict[int, dict[str, str]], col: str, header_row: int) -> None:
    """Recolle un libellé coupé sur deux lignes : « Apprentissage … développement » + « d’applications II »."""
    prev = None
    for r in sorted(rows):
        if r <= header_row or col not in rows[r]:
            continue
        value = rows[r][col]
        if prev is not None and value[:1].islower():
            rows[prev][col] = f"{rows[prev][col]} {value}"
            del rows[r][col]
            continue
        prev = r


def render_pipe_table(text: str) -> list[tuple[str, list[str]]]:
    """Tableau transcrit « Colonnes : a | b | c » puis « x | y | z » (plans du cycle préparatoire).

    Chaque ligne devient « a : x ; b : y ; c : z » ; les cellules vides (« . ») sont omises.
    Retourne [] si le texte n'a pas cette forme.
    """
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    header_idx = next((i for i, ln in enumerate(lines) if ln.lower().startswith("colonnes")), None)
    if header_idx is None:
        return []
    headers = [h.strip() for h in lines[header_idx].split(":", 1)[1].split("|")]
    title = lines[0] if header_idx > 0 else "Tableau"
    rows = []
    for ln in lines[header_idx + 1:]:
        cells = [c.strip() for c in ln.split("|")]
        if len(cells) < 2:
            continue
        named = [(h, c) for h, c in zip(headers, cells) if c and c != "."]
        if cells[0].lower() == "total":
            rows.append("Total ; " + " ; ".join(f"{h} : {c}" for h, c in named[1:]))
        elif len(named) >= 2:
            rows.append(" ; ".join(f"{h} : {c}" for h, c in named))
    return [(title, rows)] if len(rows) >= 2 else []
