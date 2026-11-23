"""Rebuild the local M4 handoff without network access or overwriting raw sources."""

from __future__ import annotations
import csv, hashlib, io, json, re, shutil, unicodedata
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
from pypdf import PdfReader
from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
DATE = "2026-11-23"
ARCHIVE = ROOT / "archives_nettoyage/data_avant_nettoyage_20261123_091056.zip"


def dump(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def jsonl(path, values):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in values),
        encoding="utf-8",
    )


def readl(path):
    return [
        json.loads(x)
        for x in path.read_text(encoding="utf-8-sig").splitlines()
        if x.strip()
    ]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def csvout(path, rows, fields=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(
            f, fieldnames=fields or list(dict.fromkeys(k for row in rows for k in row))
        )
        w.writeheader()
        for row in rows:
            w.writerow(
                {
                    k: json.dumps(v, ensure_ascii=False)
                    if isinstance(v, (list, dict))
                    else v
                    for k, v in row.items()
                }
            )


def clean(text):
    return "\n".join(
        re.sub(r"[ \t\u00a0]+", " ", x).strip()
        for x in unicodedata.normalize("NFC", text).splitlines()
        if x.strip()
    )


def organize():
    loose = [
        p
        for p in DATA.iterdir()
        if p.is_file() and p.suffix.lower() in {".pdf", ".png", ".jpg", ".xlsx"}
    ]
    if loose:
        target = (
            ROOT
            / "archives_nettoyage"
            / (
                "data_avant_organisation_m4_"
                + datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
                + ".zip"
            )
        )
        with ZipFile(target, "w", ZIP_DEFLATED) as z:
            for p in sorted(DATA.rglob("*")):
                if p.is_file():
                    z.write(p, p.relative_to(ROOT))
        with ZipFile(target) as z:
            assert z.testzip() is None
    for p in loose:
        name = p.name
        category = (
            "reglement"
            if name.startswith("Reglement")
            else "mobilite"
            if name.startswith("Mobilite")
            else "clubs_evenements"
            if name.startswith("Clubs")
            else "plans_etudes/ingenieur"
            if p.suffix == ".xlsx"
            else "plans_etudes/preparatoire"
            if name.startswith(("techno", "physique", "chimie"))
            else "captures"
            if name.startswith("affectation")
            else "stages_pfe"
            if name.startswith(("pfe", "stage"))
            else "questionnaire"
            if name.startswith("formulaire")
            else "formations"
        )
        dst = DATA / "raw" / category / name
        dst.parent.mkdir(parents=True, exist_ok=True)
        assert p.resolve().is_relative_to(
            DATA.resolve()
        ) and dst.resolve().is_relative_to(DATA.resolve())
        if dst.exists():
            if sha(dst) != sha(p):
                raise ValueError("Destination différente: " + str(dst))
            raise ValueError("Doublon à résoudre sans écrasement: " + str(p))
        before = sha(p)
        shutil.move(str(p), str(dst))
        assert sha(dst) == before
    restore = {
        "data/handoff_membre1/qa/questions_reponses_dev.jsonl": "evaluation/dev/questions_dev_v1_original.jsonl",
        "data/handoff_membre1/besoins/questions_etudiants.csv": "evaluation/besoins/questions_etudiants_releve_initial.csv",
        "data/calibration_v1/calibration_annotations.jsonl": "evaluation/calibration/v1/calibration_annotations.jsonl",
        "data/calibration_v1/calibration_core_gold_pages.jsonl": "evaluation/calibration/v1/calibration_core_gold_pages.jsonl",
        "data/calibration_v1/corpus_snapshot.json": "evaluation/calibration/v1/corpus_snapshot.json",
        "data/calibration_v1/LIRE_AVANT_CALIBRATION.txt": "evaluation/calibration/v1/LIRE_AVANT_CALIBRATION.txt",
        "data/ESPRIM_REGLEMENT_PLANS/sources/texte_page_preparatoire.txt": "raw/reglement/Regles_preparatoire_extrait_web_2026-11-20.txt",
        "data/ESPRIM_REGLEMENT_PLANS/sources/registre_telechargements.json": "provenance/registre_site_2026-11-20.json",
        "data/ESPRIM_REGLEMENT_PLANS/sources/composant_page_preparatoire.js": "provenance/composant_preparatoire_2026-11-20.js",
    }
    missing = [
        (entry, rel) for entry, rel in restore.items() if not (DATA / rel).exists()
    ]
    if missing:
        with ZipFile(ARCHIVE) as z:
            for entry, rel in missing:
                path = DATA / rel
                path.parent.mkdir(parents=True, exist_ok=True)
                if not path.exists():
                    path.write_bytes(z.read(entry))


def make_sources():
    urls = {
        Path(x["file"].replace("\\", "/")).name: x["source_url"]
        for x in json.loads(
            (DATA / "provenance/registre_site_2026-11-20.json").read_text(
                encoding="utf-8"
            )
        )
    }
    configs = [
        (
            "DOC001",
            "stage_ete_version_2023_2024.pdf",
            "Stage été variante archivée",
            "stages_pfe",
            "2023-2024",
            "fr",
            "archive",
            "Variante de DOC002, ne pas indexer en double.",
        ),
        (
            "DOC002",
            "stage_perfectionnement_site.pdf",
            "Stage de perfectionnement",
            "stages_pfe",
            "2024-2025",
            "fr",
            "core",
            "Actualité confirmée par utilisateur. Dates imprimées 2025 non transposables.",
        ),
        (
            "DOC003",
            "pfe_2025.pdf",
            "Demande et proposition PFE",
            "stages_pfe",
            "2025",
            "fr",
            "core",
            "Page 1 annonce une fiche accord page 3, laquelle est une proposition de sujet.",
        ),
        (
            "DOC004",
            "Reglement_interne_ESPRIM.pdf",
            "Extrait du règlement interne ESPRIM",
            "reglement",
            "2018",
            "fr",
            "review",
            "Actualité confirmée par utilisateur. Titre Extrait, pied de page erroné x/2. Montants/réductions à confirmer avec le financier.",
        ),
        (
            "DOC005",
            "PE_ESPRIM_Cycle_Inge.xlsx",
            "Plans du cycle ingénieur",
            "plans_etudes",
            "non précisée",
            "fr",
            "review",
            "Transmis par le directeur selon utilisateur. Année et certaines limites de semestres à confirmer. ECTS distincts des coefficients.",
        ),
        (
            "DOC006",
            "Mobilite_internationale_Octobre_2024.pdf",
            "Présentation mobilité ESPRIT",
            "mobilite",
            "2024-10-23",
            "fr",
            "historical",
            "Présentation ESPRIT, pas de confirmation du périmètre ESPRIM. Page 43: informations indicatives; offres et modalités variables.",
        ),
        (
            "DOC007",
            "Clubs 25-26 (1).pdf",
            "Liste clubs ESPRIM",
            "clubs_evenements",
            "2025-2026",
            "fr",
            "duplicate",
            "Même liste que DOC008 page 1; provenance de transmission à préciser.",
        ),
        (
            "DOC008",
            "Clubs 25-26.pdf",
            "Clubs et activités ESPRIM",
            "clubs_evenements",
            "2025-2026",
            "en",
            "historical",
            "Liste en français, activités en anglais. Ne pas présenter comme calendrier 2026-2027. Dates/années parfois incohérentes.",
        ),
        (
            "DOC009",
            "Génie_INFORMATIQUE.13817d56.pdf",
            "Brochure génie informatique",
            "formations",
            "non précisée",
            "fr",
            "review",
            "Présentation de domaines; pas un plan semestriel ni une garantie de certification.",
        ),
        (
            "DOC010",
            "Génie_Mécatronique.b55972f6.pdf",
            "Brochure génie mécatronique",
            "formations",
            "non précisée",
            "fr",
            "review",
            "Brochure non datée, applicable comme description seulement après relecture.",
        ),
        (
            "DOC011",
            "Génie_ElectroniqueEmbarquée&télécommunications.e927bcc8.pdf",
            "Brochure électronique embarquée et télécom",
            "formations",
            "non précisée",
            "fr",
            "review",
            "Brochure non datée; modalités de certification absentes.",
        ),
        (
            "DOC012",
            "Systèmes_automatisés&maintenance_industrielle.e3c0351b.pdf",
            "Brochure systèmes automatisés et maintenance",
            "formations",
            "non précisée",
            "fr",
            "review",
            "Brochure non datée; pas de ventilation par semestre.",
        ),
        (
            "DOC013",
            "GenieIndustriel.c523c58b.pdf",
            "Brochure génie industriel froid et climatisation",
            "formations",
            "non précisée",
            "fr",
            "review",
            "Intitulé Froid et climatisation à distinguer du menu Systèmes énergétiques.",
        ),
        (
            "DOC014",
            "Regles_preparatoire_extrait_web_2026-11-20.txt",
            "Règles du cycle préparatoire extrait web",
            "reglement",
            "capture 2026-11-20",
            "fr",
            "review",
            "Export textuel partiel, pas de PDF officiel. Les valeurs du tableau des pondérations sont absentes de cet export; ne pas les reconstruire implicitement.",
        ),
    ]
    for i, name in enumerate(
        [
            "techno1.be232913.png",
            "techno2.073b1db3.png",
            "physique1.41842497.png",
            "physique2.06273440.png",
            "chimie1.58cefff8.png",
            "chimie2.26733812.png",
        ],
        1,
    ):
        configs.append(
            (
                f"IMG{i:03}",
                name,
                "Plan préparatoire " + name.split(".")[0],
                "plans_etudes",
                "non précisée",
                "fr",
                "review",
                "Transcription visuelle assistée par IA à relire. Répartition annuelle; pas de semestre explicite.",
            )
        )
    for i, name in enumerate(["affectation_haut.png", "affectation_bas.png"], 1):
        configs.append(
            (
                f"CAP{i:03}",
                name,
                "Formulaire affectation " + str(i),
                "stages_pfe",
                "capture fournie",
                "fr",
                "review",
                "Capture partielle du formulaire, pas une preuve du résultat après validation. Contact ESPRIT à confirmer pour ESPRIM.",
            )
        )
    configs.append(
        (
            "FORM001",
            "formulaire_apercu.jpg",
            "Aperçu questionnaire",
            "questionnaire",
            "2026-11-17",
            "fr",
            "excluded",
            "Aperçu du formulaire; ne contient pas les réponses des étudiants.",
        )
    )
    sources = []
    for sid, name, title, family, version, lang, profile, warning in configs:
        files = list((DATA / "raw").rglob(name))
        assert len(files) == 1, (sid, files)
        file = files[0]
        url = urls.get(name)
        if sid == "DOC002":
            url = "https://esprim.tn/static/media/DOC-STG-03%20-%20Demande%20de%20stage%20de%20perfectionnement.0d380231.pdf"
        if sid == "DOC003":
            url = "https://www.esprim.tn/static/media/DOC-STG-01%20-%20Fiche%20Proposition%20PFE%202025.82e250e8.pdf"
        if sid == "DOC014":
            url = "https://www.esprim.tn/formation/cycle-preparatoire"
        count = (
            len(PdfReader(file).pages)
            if file.suffix.lower() == ".pdf"
            else len(load_workbook(file, read_only=True).sheetnames)
            if file.suffix == ".xlsx"
            else 1
        )
        sources.append(
            dict(
                source_id=sid,
                doc_id=sid,
                title=title,
                file=file.relative_to(DATA).as_posix(),
                sha256=sha(file),
                version=version,
                language=lang,
                family=family,
                source_url=url,
                page_count=count,
                profile=profile,
                index_default=profile == "core",
                status="validated" if profile == "core" else "draft",
                verification_basis="actualité confirmée par utilisateur; pas de validation écrite indépendante"
                if sid in {"DOC001", "DOC002", "DOC003", "DOC004"}
                else "présence et extraction vérifiées; validation métier en attente",
                last_verified=DATE,
                official_current_validation=False,
                access_scope="public_site" if url else "user_provided",
                permission_status="public_reading_project_use"
                if url
                else "provided_for_local_project; institutional redistribution authorization not recorded",
                warning=warning,
            )
        )
    return sources


# Each row is a faithful transcription of the image, not an inferred syllabus.
PREPA = {
    "IMG001": [
        ("Mathématiques", "10h00", "06h00", "04h00", ".", 10, "04h00"),
        ("Physique", "07h00", "04h00", "02h00", "01h00", 8, "03h00"),
        ("Chimie", "03h00", "02h00", "00h30", "00h30", 4, "02h00"),
        ("Français", "02h00", "02h00", ".", ".", 3, "02h00"),
        ("Anglais", "02h00", "02h00", ".", ".", 3, "02h00"),
        ("Informatique", "02h00", "01h00", "01h00", ".", 4, "02h00"),
        (
            "Systèmes techniques automatisés",
            "03h30",
            "02h00",
            "01h00",
            "00h30",
            5,
            "03h00",
        ),
        (
            "Conception et fabrication mécanique",
            "05h30",
            "03h20",
            "01h40",
            "00h30",
            7,
            "04h00",
        ),
        ("Total", "35h00", "22h20", "10h10", "02h30", 44, ""),
    ],
    "IMG002": [
        ("Mathématiques", "10h00", "06h00", "04h00", ".", 10, "04h00"),
        ("Physique", "07h00", "04h00", "02h00", "01h00", 10, "03h00"),
        ("Chimie", "02h30", "01h30", "00h30", "00h30", 4, "02h00"),
        ("Français", "02h00", "02h00", ".", ".", 3, "02h00"),
        ("Anglais", "02h00", "02h00", ".", ".", 3, "02h00"),
        ("Informatique", "02h00", "01h00", "01h00", ".", 4, "02h00"),
        (
            "Systèmes techniques automatisés",
            "04h15",
            "02h40",
            "01h20",
            "00h15",
            6,
            "03h00",
        ),
        (
            "Conception et fabrication mécanique",
            "04h15",
            "02h40",
            "01h20",
            "00h15",
            6,
            "04h00",
        ),
        ("Total", "34h00", "21h50", "10h10", "02h00", 46, ""),
    ],
    "IMG003": [
        ("Mathématiques", "12h00", "8h00", "4h00", ".", 14, "De 04h00 à 5h00"),
        ("Physique", "07h00", "4h00", "2h00", "01h00", 8, "03h00"),
        ("Chimie", "03h00", "2h00", "0h30", "0h30", 4, "02h00"),
        ("Français", "02h00", "2h00", ".", ".", 3, "02h00"),
        ("Anglais", "02h00", "2h00", ".", ".", 3, "02h00"),
        ("Informatique", "02h00", "1h00", "1h00", ".", 4, "02h00"),
        (
            "Systèmes techniques automatisés",
            "03h00",
            "1h40",
            "0h50",
            "0h30",
            5,
            "03h00",
        ),
        ("Total", "31h00", "20h40", "8h20", "02h00", 41, ""),
    ],
    "IMG004": [
        ("Mathématiques", "12h00", "8h00", "4h00", ".", 14, "7h00"),
        ("Physique", "07h00", "4h00", "02h00", "1h00", 10, "4h00"),
        ("Chimie", "02h30", "1h30", "0h30", "0h30", 4, "2h00"),
        ("Français", "02h00", "2h00", ".", ".", 3, "2h00"),
        ("Anglais", "02h00", "2h00", ".", ".", 3, "2h00"),
        ("Informatique", "02h00", "1h00", "1h00", ".", 4, "2h00"),
        ("Systèmes techniques automatisés", "03h00", "1h40", "0h50", "0h30", 6, "3h00"),
        ("Total", "30h30", "20h10", "8h20", "2h00", 44, ""),
    ],
    "IMG005": [
        ("Mathématiques", "10h00", "06h00", "04h00", ".", 10, "04h00"),
        ("Physique", "09h00", "05h00", "02h00", "02h00", 10, "03h00"),
        ("Chimie", "06h00", "03h45", "01h15", "01h00", 6, "03h00"),
        ("Français", "02h00", "02h00", ".", ".", 3, "02h00"),
        ("Anglais", "02h00", "02h00", ".", ".", 3, "02h00"),
        ("Informatique", "02h00", "01h00", "01h00", ".", 4, "02h00"),
        (
            "Systèmes techniques automatisés",
            "03h00",
            "01h40",
            "00h50",
            "00h30",
            5,
            "03h00",
        ),
        ("Total", "34h00", "21h25", "09h05", "03h30", 41, ""),
    ],
    "IMG006": [
        ("Mathématiques", "10h00", "06h00", "04h00", ".", 10, "04h00"),
        ("Physique", "09h00", "05h00", "02h00", "02h00", 11, "04h00"),
        ("Chimie", "05h00", "03h00", "01h00", "01h00", 7, "03h00"),
        ("Français", "02h00", "02h00", ".", ".", 3, "02h00"),
        ("Anglais", "02h00", "02h00", ".", ".", 3, "02h00"),
        ("Informatique", "02h00", "01h00", "01h00", ".", 4, "02h00"),
        (
            "Systèmes techniques automatisés",
            "03h00",
            "01h40",
            "00h50",
            "00h30",
            6,
            "03h00",
        ),
        ("Total", "33h00", "20h40", "08h50", "03h30", 44, ""),
    ],
}


def extract(sources):
    pages = []
    modules = []
    prepa_rows = []
    cell_rows = []
    issues = []
    for src in sources:
        sid = src["source_id"]
        file = DATA / src["file"]
        suffix = file.suffix.lower()
        records = []
        if suffix == ".pdf":
            for i, page in enumerate(PdfReader(file).pages, 1):
                raw = page.extract_text() or ""
                text = clean(raw)
                # DOC004 page 4 is an empty page with header only; page 5 is blank engagement form.
                usable = (
                    len(text) > 50
                    and not (sid == "DOC004" and i in {4, 5})
                    and not (sid == "DOC008" and i == 14)
                )
                records.append(
                    (
                        i,
                        text,
                        {
                            "locator_kind": "pdf_page",
                            "extraction_method": "pypdf",
                            "content_usable": usable,
                            "source_locator": {"page": i},
                        },
                    )
                )
        elif suffix == ".xlsx":
            wb = load_workbook(file, data_only=True)
            formulas = load_workbook(file, data_only=False)
            for idx, ws in enumerate(wb, 1):
                lines = []
                section = None
                ue = None
                both = any(
                    str(c.value).strip() == "S1" for row in ws for c in row
                ) and any(str(c.value).strip() == "S2" for row in ws for c in row)
                head = next(
                    (
                        r
                        for r in ws
                        if any(str(c.value).strip() in {"Module", "Modules"} for c in r)
                    ),
                    None,
                )
                labels = {
                    str(c.value).strip(): c.column for c in head if c.value is not None
                }
                ects_col = labels.get("ECTS")
                hours_col = labels.get("Vol. Hor.")
                module_col = labels.get("Module", labels.get("Modules"))
                for row in ws:
                    cells = {
                        c.coordinate: c.value
                        for c in row
                        if c.value is not None and str(c.value).strip()
                    }
                    if cells:
                        lines.append(" | ".join(f"{k}={v}" for k, v in cells.items()))
                    for c in row:
                        original = formulas[ws.title][c.coordinate].value
                        if original is not None and str(original).strip():
                            cell_rows.append(
                                {
                                    "doc_id": sid,
                                    "sheet": ws.title,
                                    "cell": c.coordinate,
                                    "value": c.value,
                                    "formula": original
                                    if isinstance(original, str)
                                    and original.startswith("=")
                                    else None,
                                }
                            )
                            if (
                                isinstance(original, str)
                                and original.startswith("=")
                                and c.value is None
                            ):
                                issues.append(
                                    {
                                        "doc_id": sid,
                                        "locator": f"{ws.title}!{c.coordinate}",
                                        "issue": "formula_without_cached_value",
                                    }
                                )
                    b = ws.cell(row[0].row, 2).value
                    if str(b).strip() in {"S1", "S2"}:
                        section = str(b).strip()
                        ue = None
                        continue
                    rnum = row[0].row
                    val = ws.cell(rnum, module_col).value if module_col else None
                    if (
                        rnum <= head[0].row
                        or val is None
                        or str(val).strip() in {"Module", "Modules", "Total", "TOTAL"}
                    ):
                        continue
                    if b is not None:
                        ue = str(b).strip()
                    if "total" in str(val).lower():
                        continue
                    modules.append(
                        dict(
                            doc_id=sid,
                            page=idx,
                            sheet=ws.title,
                            row=rnum,
                            module=str(val).strip(),
                            ue=ue,
                            semester=section if both else None,
                            section_marker=section,
                            semester_status="explicit"
                            if both
                            else "ambiguous_not_inferred",
                            ects=ws.cell(rnum, ects_col).value if ects_col else None,
                            hours=ws.cell(rnum, hours_col).value if hours_col else None,
                            p1=ws.cell(rnum, labels["P1"]).value
                            if "P1" in labels
                            else None,
                            p2=ws.cell(rnum, labels["P2"]).value
                            if "P2" in labels
                            else None,
                            source_cells=f"{ws.title}!B{rnum}:H{rnum}",
                        )
                    )
                records.append(
                    (
                        idx,
                        "Feuille " + ws.title + "\n" + "\n".join(lines),
                        {
                            "locator_kind": "xlsx_sheet_ordinal",
                            "extraction_method": "openpyxl_read_only_values_and_formulas",
                            "content_usable": True,
                            "source_locator": {
                                "sheet": ws.title,
                                "range": f"A1:H{ws.max_row}",
                            },
                            "warning_extra": "page est un ordinal de feuille, pas une page du classeur original; citer la feuille et les cellules.",
                        },
                    )
                )
        elif sid in PREPA:
            lines = [
                "Transcription visuelle de " + file.name,
                "Colonnes : matière | volume horaire hebdomadaire | cours | TD | TP | coefficient | durée épreuve",
            ]
            for i, row in enumerate(PREPA[sid], 1):
                rec = dict(
                    doc_id=sid,
                    image_row=i,
                    matiere=row[0],
                    volume_hebdo=row[1],
                    cours=row[2],
                    td=row[3],
                    tp=row[4],
                    coefficient=row[5],
                    duree_epreuve=row[6],
                    review_status="ai_visual_transcription_pending_human",
                )
                prepa_rows.append(rec)
                lines.append(" | ".join(map(str, row)))
            records.append(
                (
                    1,
                    "\n".join(lines),
                    {
                        "locator_kind": "image",
                        "extraction_method": "ai_visual_transcription",
                        "content_usable": True,
                        "source_locator": {"image": file.name},
                    },
                )
            )
        elif suffix == ".txt":
            records.append(
                (
                    1,
                    clean(file.read_text(encoding="utf-8")),
                    {
                        "locator_kind": "web_text_snapshot",
                        "extraction_method": "archived_web_component_strings",
                        "content_usable": True,
                        "source_locator": {
                            "url": src["source_url"],
                            "captured_on": "2026-11-20",
                        },
                    },
                )
            )
        elif sid.startswith("CAP"):
            text = (
                "Formulaire Lettre d'affectation. Vous pouvez télécharger une demande de stage ou Lettre d'affectation à travers le formulaire. Vous ne pouvez obtenir qu'une seule et unique Lettre d'affectation. Contact affiché : contact.stage@esprit.tn. Champs : nom, adresse, e-mail, téléphone de la société; période de stage du / au."
                if sid == "CAP001"
                else "Formulaire affectation suite. Champs société et période de stage du / au. Boutons Valider et Annuler. Aucun résultat après validation visible."
            )
            records.append(
                (
                    1,
                    text,
                    {
                        "locator_kind": "image",
                        "extraction_method": "ai_visual_transcription_from_supplied_capture",
                        "content_usable": True,
                        "source_locator": {"image": file.name},
                    },
                )
            )
        else:
            issues.append(
                {
                    "doc_id": sid,
                    "locator": file.name,
                    "issue": "non_corpus_questionnaire_preview",
                }
            )
        for n, text, meta in records:
            row = dict(
                source_id=sid,
                doc_id=sid,
                page=n,
                text=text,
                language="fr" if sid == "DOC008" and n == 1 else src["language"],
                file=src["file"],
                source_url=src["source_url"],
                version=src["version"],
                family=src["family"],
                status=src["status"],
                verification_status=src["verification_basis"],
                warning=src["warning"],
                index_default=src["index_default"] and meta["content_usable"],
                source_sha256=src["sha256"],
                text_sha256=hashlib.sha256(text.encode()).hexdigest(),
                **meta,
            )
            pages.append(row)
            txt = DATA / "processed/texts" / sid / f"page_{n:03}.txt"
            txt.parent.mkdir(parents=True, exist_ok=True)
            txt.write_text("\n".join(line.rstrip() for line in text.splitlines()) + "\n", encoding="utf-8")
            if not meta["content_usable"]:
                issues.append(
                    {
                        "doc_id": sid,
                        "locator": n,
                        "issue": "empty_or_form_only_page_excluded_from_retrieval",
                    }
                )
    jsonl(DATA / "processed/plans_ingenieur_modules.jsonl", modules)
    csvout(DATA / "processed/plans_ingenieur_modules.csv", modules)
    jsonl(DATA / "processed/plans_ingenieur_cells.jsonl", cell_rows)
    csvout(DATA / "processed/plans_preparatoire_transcription.csv", prepa_rows)
    dump(DATA / "processed/extraction_issues.json", issues)
    return pages


def snapshots(sources, pages):
    active = [
        {"doc_id": s["doc_id"], "sha256": s["sha256"]}
        for s in sources
        if s["index_default"]
    ]
    full = [
        {"doc_id": s["doc_id"], "sha256": s["sha256"]}
        for s in sources
        if s["profile"] not in {"excluded", "duplicate", "archive"}
    ]

    def key(items, selected):
        payload = {
            "sources": items,
            "extraction_version": "m4-2026-11-23-v1",
            "pages": [
                {
                    "doc_id": p["doc_id"],
                    "page": p["page"],
                    "text_sha256": p["text_sha256"],
                    "locator_kind": p["locator_kind"],
                    "content_usable": p["content_usable"],
                }
                for p in selected
            ],
        }
        return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()[
            :16
        ]

    core = "ESPRIM-core-" + key(active, [p for p in pages if p["index_default"]])
    review = "ESPRIM-review-" + key(
        full,
        [
            p
            for p in pages
            if p["content_usable"] and p["doc_id"] not in {"DOC001", "DOC007"}
        ],
    )
    for s in sources:
        s["corpus_id"] = core if s["index_default"] else review
    for p in pages:
        p["corpus_id"] = core if p["index_default"] else review
    dump(DATA / "corpus/manifest.json", sources)
    jsonl(DATA / "corpus/pages.jsonl", pages)
    jsonl(DATA / "corpus/pages_core.jsonl", [p for p in pages if p["index_default"]])
    jsonl(
        DATA / "corpus/pages_review.jsonl",
        [
            p
            for p in pages
            if p["content_usable"] and p["doc_id"] not in {"DOC001", "DOC007"}
        ],
    )
    dump(
        DATA / "corpus/corpus_snapshot.json",
        dict(
            created_on=DATE,
            core_corpus_id=core,
            review_corpus_id=review,
            core_sources=active,
            review_sources=full,
            extraction_version="m4-2026-11-23-v1",
            snapshot_hash_includes_extracted_text=True,
            github_develop_commit="cb5d5464f7a4c426a0046546d481d6dee608ecf3",
            production_status="expanded_sources_pending_human_scope_and_permission_review",
            page_number_policy="PDF physical pages 1-based; XLSX uses explicitly typed sheet ordinals; images use locator_kind=image; web export uses snapshot ordinal",
        ),
    )
    csvout(DATA / "registre_sources.csv", sources)
    return core, review


def evaluation(sources, pages, core, review):
    dev = []
    for q in readl(DATA / "evaluation/dev/questions_dev_v1_original.jsonl"):
        dev.append(
            dict(
                qid=q["id"],
                question=q["question"],
                language=q["language"],
                answerable=q["answerable"],
                gold_pages=[{"doc_id": q["source_id"], "page": q["page"]}]
                if q["answerable"]
                else [],
                reference_answer=q["expected_answer"] if q["answerable"] else None,
                evidence=[
                    {
                        "doc_id": q["source_id"],
                        "page": q["page"],
                        "quote": q["evidence"],
                    }
                ]
                if q["answerable"]
                else [],
                intent_group=q["intent_group"],
                corpus_id=core,
                origin="ai_assisted",
                human_review_status="pending",
                split="dev",
            )
        )
    jsonl(DATA / "evaluation/dev/questions_dev.jsonl", dev)
    csvout(DATA / "evaluation/dev/questions_dev_a_relire.csv", dev)
    # V1 is immutable. V2 explicitly binds the candidate expanded corpus; labels are proposals.
    cal = []
    for q in readl(DATA / "evaluation/calibration/v1/calibration_annotations.jsonl"):
        q = dict(q)
        q["previous_corpus_id"] = q["corpus_id"]
        q["corpus_id"] = review
        q["split"] = "calibration"
        q["origin"] = "ai_assisted"
        q["human_review_status"] = "pending_revalidation_expanded_corpus"
        q["annotation_label_status"] = "provisional"
        if not q["answerable"]:
            q["revalidation_note"] = (
                "Rechercher dans DOC004, DOC005, DOC006 et toutes les nouvelles sources avant de confirmer le refus. Une réponse partielle ou un périmètre non confirmé ne suffit pas."
            )
        cal.append(q)
    jsonl(DATA / "evaluation/calibration/v2/calibration_a_revalider.jsonl", cal)
    csvout(DATA / "evaluation/calibration/v2/calibration_a_revalider.csv", cal)
    # Source-disjoint proposal, not an invented final test.
    partition = dict(
        train=["DOC009", "DOC010", "DOC011", "DOC012"],
        validation=["DOC013"],
        dev_calibration=["DOC002", "DOC003"],
        test_reserved=[
            "DOC004",
            "DOC005",
            "DOC008",
            "DOC014",
            "IMG001",
            "IMG002",
            "IMG003",
            "IMG004",
            "IMG005",
            "IMG006",
        ],
        excluded=["DOC001", "DOC006", "DOC007", "FORM001", "CAP001", "CAP002"],
        status="proposal_pending_team_review_and_source_validation",
        warning="Translations/paraphrases share intent_group and stay in one split. Test-reserved documents must not generate synthetic training, even for unanswerable questions.",
    )
    dump(DATA / "evaluation/split_manifest.json", partition)
    slots = []
    for lang in ["fr", "en", "ar"]:
        for n in range(1, 31):
            slots.append(
                dict(
                    qid=f"TEST-{lang.upper()}-{n:03}",
                    language=lang,
                    question="",
                    answerable="",
                    target_answerable=n <= 24,
                    gold_pages="",
                    reference_answer="",
                    evidence="",
                    intent_group="",
                    source_doc_ids="",
                    annotation_reason="",
                    topic_assignment=[
                        "reglement",
                        "plans_ingenieur",
                        "preparatoire",
                        "clubs_historical",
                    ][((n - 1) % 24) // 6]
                    if n <= 24
                    else "refus_proche_sur_documents_reserves",
                    corpus_id=review,
                    origin="human_required",
                    author="",
                    reviewer="",
                    human_review_status="not_written",
                    split="test",
                )
            )
    # Never overwrite later human work when rebuilding the corpus.
    if not (DATA / "evaluation/test/test_humain_90_A_COMPLETER.csv").exists():
        csvout(DATA / "evaluation/test/test_humain_90_A_COMPLETER.csv", slots)
    if not (DATA / "evaluation/test/questions_test.jsonl").exists():
        jsonl(DATA / "evaluation/test/questions_test.jsonl", [])
    audits = [
        dict(
            audit_id=f"AUD-{n:03}",
            qid="",
            question="",
            language="",
            generated_answer="",
            claims_json="",
            supported_claims="",
            total_verifiable_claims="",
            correct_citations="",
            total_citations="",
            expected_refusal="",
            actual_refusal="",
            judge_verdict="",
            human_verdict="",
            human_reviewer="",
            comment="",
            status="awaiting_real_pipeline_output",
        )
        for n in range(1, 31)
    ]
    if not (DATA / "evaluation/audit/audit_humain_30_A_COMPLETER.csv").exists():
        csvout(DATA / "evaluation/audit/audit_humain_30_A_COMPLETER.csv", audits)
    dump(
        DATA / "evaluation/results/status.json",
        {
            "real_final_results": False,
            "reason": "No validated human test or real full-pipeline predictions provided. No human scores invented.",
        },
    )
    return dev, cal


def main():
    organize()
    sources = make_sources()
    pages = extract(sources)
    core, review = snapshots(sources, pages)
    dev, cal = evaluation(sources, pages, core, review)
    report = dict(
        raw_files=sum(p.is_file() and p.name != ".gitkeep" for p in (DATA / "raw").rglob("*")),
        sources=len(sources),
        pdf_sources=sum(s["file"].endswith(".pdf") for s in sources),
        page_records=len(pages),
        core_pages=sum(p["index_default"] for p in pages),
        review_pages=sum(
            p["content_usable"] and p["doc_id"] not in {"DOC001", "DOC007"}
            for p in pages
        ),
        module_rows=len(readl(DATA / "processed/plans_ingenieur_modules.jsonl")),
        dev=len(dev),
        calibration=len(cal),
        human_test_written=0,
        core_corpus_id=core,
        review_corpus_id=review,
    )
    dump(DATA / "corpus/build_summary.json", report)
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
