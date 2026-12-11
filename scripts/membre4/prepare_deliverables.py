"""Create source-grounded draft content, synthetic data and reviewer worksheets."""

from __future__ import annotations
import hashlib, json, re, sys
from pathlib import Path
from build_data import ROOT, DATA, DATE, dump, jsonl, readl, csvout, clean


def normalize(t):
    return re.sub(r"\s+", " ", t).casefold()


# Questions are authored independently of the document titles. Evidence stays verbatim.
REWRITES = json.loads(
    Path(__file__).with_name("synthetic_rewrites.json").read_text(encoding="utf-8")
)
FACTS = {
    sid: [(item["term"], item["questions"]) for item in items]
    for sid, items in REWRITES.items()
}


def synthetic():
    from synthetic_quality import contains_term, surface_issues

    pages = {(p["doc_id"], p["page"]): p for p in readl(DATA / "corpus/pages.jsonl")}
    split = json.loads(
        (DATA / "evaluation/split_manifest.json").read_text(encoding="utf-8")
    )
    rows = []

    def proof(sid, term):
        plain = re.sub(r"\s+", " ", pages[sid, 1]["text"])
        start = normalize(plain).find(normalize(term))
        assert start >= 0, (sid, term)
        return plain[max(0, start - 85) : min(len(plain), start + len(term) + 110)]

    for sid, items in REWRITES.items():
        partition = "train" if sid in split["train"] else "validation"
        for n, item in enumerate(items, 1):
            term = item["term"]
            # Equivalent positive pages inside the split must never become hard negatives.
            supporting = [
                other
                for other in REWRITES
                if contains_term(pages[other, 1]["text"], term)
            ]
            positive_ids = [sid] + sorted(
                other
                for other in supporting
                if other != sid and other in split[partition]
            )
            alternative = [
                {"doc_id": other, "page": 1}
                for other in supporting
                if other not in positive_ids
            ]
            evidence = [
                {"doc_id": other, "page": 1, "quote": proof(other, term)}
                for other in positive_ids
            ]
            concept = hashlib.sha256(normalize(term).encode()).hexdigest()[:12]
            for index, language in enumerate(("fr", "en", "ar")):
                row = dict(
                    qid=f"SYN-{sid}-{n:02}-{language.upper()}",
                    question=item["questions"][index],
                    language=language,
                    answerable=True,
                    gold_pages=[{"doc_id": other, "page": 1} for other in positive_ids],
                    reference_answer=item["answers"][index],
                    evidence=evidence,
                    expected_term=term,
                    answer_aliases=item["answer_aliases"],
                    intent_group="concept-" + concept,
                    primary_doc_id=sid,
                    source_doc_ids=positive_ids,
                    generation_source_doc_id=sid,
                    alternative_supporting_pages=alternative,
                    split=partition,
                    origin="ai_assisted_student_question_rewrite",
                    synthetic=True,
                    human_review_status="pending",
                    approved_for_training=False,
                    corpus_id=pages[sid, 1]["corpus_id"],
                    dataset_version="2026-11-24-v2",
                    evidence_scope_note="The source names the subject or tool; the question paraphrases its usual meaning, not additional teaching or certification conditions.",
                    filter_checks={
                        "literal_term_present": True,
                        "literal_evidence_present": all(
                            normalize(e["quote"])
                            in normalize(pages[e["doc_id"], e["page"]]["text"])
                            for e in evidence
                        ),
                        "test_source_disjoint": not set(positive_ids).intersection(
                            split["test_reserved"]
                        ),
                    },
                )
                issues = surface_issues(row)
                if issues:
                    raise ValueError((row["qid"], issues))
                row["filter_checks"].update(
                    no_document_hint=True,
                    no_answer_alias_in_question=True,
                    arabic_latin_free=True,
                )
                rows.append(row)
    assert len(rows) == 75
    for name in ("train", "validation"):
        selected = [r for r in rows if r["split"] == name]
        jsonl(DATA / f"training/{name}_synthetic_DRAFT.jsonl", selected)
        csvout(DATA / f"training/{name}_synthetic_A_RELIRE.csv", selected)
    digest = hashlib.sha256(
        json.dumps(rows, ensure_ascii=False, sort_keys=True).encode()
    ).hexdigest()
    dump(
        DATA / "training/generation_protocol.json",
        {
            "created_on": "2026-11-23",
            "revised_on": "2026-11-24",
            "dataset_version": "2026-11-24-v2",
            "dataset_id": "SYN-v2-" + digest[:16],
            "generation": "75 assistant-authored student-style questions; no document-title prefix, no named answer alias, Arabic questions and answers without Latin letters; evidence is verbatim French",
            "counts": {"train": 60, "validation": 15},
            "surface_checks": {
                "document_hints": 0,
                "named_answer_leaks": 0,
                "arabic_questions_with_latin": 0,
                "arabic_answers_with_latin": 0,
            },
            "positive_label_policy": "All explicit occurrences of the expected term in the same split are accepted positive pages. Other-split equivalents are recorded separately for diagnostic retrieval, never used as training negatives.",
            "limitations": [
                "Only 25 source-fact slots and fewer independent concepts because some tools occur in several sources; three translations per slot.",
                "Validation uses five fact slots from one held-out document; this is too small to establish robust generalisation.",
                "A source often lists only a subject name. Conceptual paraphrases, translations, alternative gold pages and semantic adequacy still need human review.",
                "All 75 examples remain approved_for_training=false. No training was run.",
                "No question, proof or negative comes from reserved final-test documents.",
                "BM25 on French sources cannot understand Arabic without a shared lexical bridge; zero-score ties are not semantic retrieval.",
            ],
            "no_test_overlap_claim": "Generation and positive-source split checked against the unchanged split manifest; semantic review is still required. No test question was used for rewriting.",
        },
    )
    return rows


def mapped_pairs(rows, output_dir=None):
    """Export pair metadata without dropping answer terms used by the M2 miner."""
    from synthetic_quality import contains_term

    output_dir = Path(output_dir) if output_dir is not None else DATA / "training"
    if (output_dir / "APPROBATION_TRAINING_ACHREF.json").exists():
        raise RuntimeError("Approved training release: use a new output directory instead of overwriting it")
    output_dir.mkdir(parents=True, exist_ok=True)
    repo = (
        ROOT
        if (ROOT / "src").is_dir()
        else ROOT / "github_student_life_assistant"
        if (ROOT / "github_student_life_assistant/src").is_dir()
        else ROOT / "repo_review/student-life-assistant-main"
    )
    sys.path.insert(0, str(repo))
    from src.ingestion.loader import load_corpus
    from src.ingestion.chunking import build_chunks
    from src.retrieval.bm25 import BM25
    from src.common.schemas import TrainingPair

    corpus = load_corpus(DATA, source_ids=list(FACTS))
    chunks = build_chunks(corpus.pages, chunk_size=300, overlap=50)
    jsonl(output_dir / "chunks_snapshot.jsonl", [c.model_dump() for c in chunks])
    mapped = []
    unmapped = []
    for row in rows:
        sid = row["primary_doc_id"]
        positives = {(g["doc_id"], g["page"]) for g in row["gold_pages"]}
        positive = [
            c
            for c in chunks
            if c.doc_id == sid and normalize(row["expected_term"]) in normalize(c.text)
        ]
        if not positive:
            unmapped.append(
                {
                    "qid": row["qid"],
                    "reason": "term not present in a single actual chunk",
                }
            )
            continue
        allowed_docs = (
            set(FACTS) - {"DOC013"} if row["split"] == "train" else {"DOC013"}
        )
        candidates = [
            c
            for c in chunks
            if c.doc_id in allowed_docs
            and (c.doc_id, c.page) not in positives
            and not any(contains_term(f"{c.title} {c.text}", term)
                        for term in [row["expected_term"], *row.get("answer_aliases", [])])
        ]
        if candidates:
            scores = BM25([c.text for c in candidates]).scores(row["question"])
            ranked = sorted(
                zip(candidates, scores), key=lambda x: (-x[1], x[0].chunk_id)
            )
            negatives = [c.chunk_id for c, _ in ranked[:2]]
        else:
            negatives = []
        pair = TrainingPair(
            question=row["question"],
            language=row["language"],
            positive_chunk_id=positive[0].chunk_id,
            hard_negative_chunk_ids=negatives,
            synthetic=True,
        )
        pair_payload = pair.model_dump()
        # Extra serialized metadata, deliberately outside the shared TrainingPair contract.
        pair_payload.update(expected_term=row["expected_term"],
                            answer_aliases=list(row.get("answer_aliases", [])))
        mapped.append(
            {
                "qid": row["qid"],
                "split": row["split"],
                "pair": pair_payload,
                "human_review_status": row.get("human_review_status", "pending"),
                "approved_for_training": row.get("approved_for_training", False),
                "hard_negative_status": "lexical_candidates_not_human_validated",
                "mapping": "chunk_size=300 words; overlap=50 words; local M1 snapshot; remap if chunking changes",
            }
        )
    for name in ["train", "validation"]:
        jsonl(
            output_dir / f"{name}_pairs_mapped_DRAFT.jsonl",
            [r for r in mapped if r["split"] == name],
        )
    dump(
        output_dir / "chunk_mapping_report.json",
        {
            "mapped": len(mapped),
            "unmapped": unmapped,
            "chunk_count": len(chunks),
            "schema_check": "Base pair fields validated with TrainingPair; expected_term and all answer_aliases preserved as serialized extensions. No shared schema modified.",
            "source_code_snapshot": "Current checkout M1 loader/chunking with titles and locators; remap if chunking changes.",
            "answer_terms_inside_pair": True,
            "all_answer_aliases_excluded_from_negatives": True,
            "multiple_positive_pages_excluded_from_negatives": True,
            "train_negatives_source_disjoint_from_validation_and_test": True,
        },
    )


def content():
    def cite(sid, page):
        return {"doc_id": sid, "page": page}

    procedures = [
        dict(
            procedure_id="PROC001",
            title="Demander un stage de perfectionnement",
            status="draft_source_supported",
            scope="ESPRIM stage ouvrier ou technicien",
            sources=[cite("DOC002", 3)],
            pieces=[
                "Demande de stage DOC002 page 1",
                "Fiche d’accord DOC002 page 2",
                "Après stage : attestation, journal et rapport",
            ],
            steps=[
                {"order": i, "action": t, "source": cite("DOC002", 3)}
                for i, t in enumerate(
                    [
                        "Remplir la partie Identification Étudiant de la fiche d’accord.",
                        "Transmettre demande et fiche d’accord à l’entreprise; le responsable de l’entreprise remplit et signe.",
                        "Présenter la fiche d’accord à ESPRIM.",
                        "Récupérer la fiche d’affectation; le document précise une seule délivrance.",
                        "Remettre la fiche d’affectation à l’entreprise avant le début du stage; garder une photocopie est recommandé.",
                        "À la fin du stage, remettre attestation, journal et rapport à l’administration.",
                    ],
                    1,
                )
            ],
            contact={
                "service": "Administration ESPRIM",
                "email": None,
                "status": "service mentionné; email stages spécifique à confirmer",
            },
            unknown=[
                "Durée minimale",
                "Délai de délivrance",
                "Canal électronique",
                "Remplacement ou correction affectation",
            ],
        ),
        dict(
            procedure_id="PROC002",
            title="Demander une affectation PFE",
            status="draft_inconsistency_to_resolve",
            scope="ESPRIM PFE",
            sources=[cite("DOC003", 1), cite("DOC003", 2), cite("DOC003", 3)],
            pieces=[
                "Demande de PFE page 2",
                "Fiche d’accord mentionnée page 1; page 3 intitulée proposition de sujet, à clarifier",
            ],
            steps=[
                {"order": i, "action": t, "source": cite("DOC003", 1)}
                for i, t in enumerate(
                    [
                        "Remplir la partie Identification Étudiant de la fiche d’accord mentionnée par les instructions.",
                        "Transmettre demande et fiche d’accord à l’entreprise pour remplissage et signature par son responsable.",
                        "Présenter la fiche d’accord à ESPRIM.",
                        "Récupérer la fiche d’affectation, délivrée une seule fois selon le document.",
                        "Remettre l’affectation à l’entreprise avant le début du stage et garder une copie.",
                    ],
                    1,
                )
            ],
            contact={
                "service": "Administration ESPRIM",
                "email": None,
                "status": "contact PFE exact non documenté",
            },
            unknown=[
                "Fiche d’accord distincte ou proposition de sujet",
                "Date limite",
                "Circuit de validation du sujet",
                "Modalités de correction affectation",
            ],
        ),
        dict(
            procedure_id="PROC003",
            title="Faire valider un stage professionnel",
            status="draft_source_supported",
            scope="ESPRIM validation de fin de stage, distincte de la demande initiale",
            sources=[cite("DOC002", 3), cite("DOC004", 3)],
            pieces=[
                "Attestation, journal et rapport à remettre après le stage selon DOC002 page 3",
                "Appréciation du stagiaire par l’organisme d’accueil selon article 22",
            ],
            steps=[
                {
                    "order": 1,
                    "action": "À la fin du stage, remettre à l’administration l’attestation, le journal et le rapport.",
                    "source": cite("DOC002", 3),
                },
                {
                    "order": 2,
                    "action": "Présenter le rapport pour son évaluation par le jury dont la composition est fixée par le directeur sur proposition du département; le stage donne aussi lieu à appréciation par l’organisme d’accueil.",
                    "source": cite("DOC004", 3),
                },
                {
                    "order": 3,
                    "action": "Le jury attribue une note qui vaut validation du stage. Si le jury déclare le stage non concluant, un stage de remplacement doit être effectué et évalué dans les mêmes conditions.",
                    "source": cite("DOC004", 3),
                },
            ],
            contact={
                "service": "Administration et département concerné",
                "email": None,
                "status": "acteurs documentés; destinataire et calendrier de dépôt à préciser",
            },
            unknown=[
                "Date limite de dépôt",
                "Format du rapport et du journal",
                "Calendrier et organisation de l’évaluation",
                "Confirmer avec l’équipe que cette procédure de validation est retenue comme troisième procédure F04; ne pas la compter comme une troisième famille administrative",
            ],
        ),
        dict(
            procedure_id="PROC004",
            title="Candidater à une mobilité internationale",
            status="draft_not_validated_for_ESPRIM",
            scope="Présentation ESPRIT du 23 octobre 2024; périmètre ESPRIM à confirmer",
            sources=[cite("DOC006", 29), cite("DOC006", 42), cite("DOC006", 43)],
            pieces=[
                "Dossier de candidature selon l’offre reçue",
                "Contrat d’études",
                "Dossier logement et visa selon destination; liste exhaustive non fournie",
            ],
            steps=[
                {"order": i, "action": t, "source": cite("DOC006", 42)}
                for i, t in enumerate(
                    [
                        "Recevoir une offre de mobilité.",
                        "Postuler puis attendre la présélection et la sélection finale.",
                        "Confirmer son départ ou annoncer son désistement.",
                        "Préparer le dossier, notamment logement et visa selon le cas.",
                        "Établir le contrat d’études selon les modalités communiquées.",
                        "Effectuer la mobilité.",
                        "Recevoir les équivalences études et/ou PFE.",
                    ],
                    1,
                )
            ],
            contact={
                "service": "Mobilité internationale ESPRIT",
                "email": "mobilite-internationale@esprit.tn",
                "source": cite("DOC006", 1),
                "status": "contact affiché en 2024; compétence ESPRIM et actualité non confirmées",
            },
            unknown=[
                "Éligibilité ESPRIM",
                "Offres actuelles",
                "Calendrier",
                "Pièces et financement par destination",
            ],
        ),
    ]
    dump(DATA / "content/procedures.json", procedures)
    lines = [
        "# Procédures documentées",
        "",
        "Trois fiches ESPRIM proposées : demande de stage, demande de PFE et validation de fin de stage. Le choix de la troisième pour F04 reste à faire valider, car il s’agit de deux familles thématiques. PROC004 est un brouillon mobilité ESPRIT, non validé pour ESPRIM. PROC002 conserve une ambiguïté documentaire.",
        "",
    ]
    for pr in procedures:
        lines.extend(
            [
                "## " + pr["title"],
                "",
                f"Statut : {pr['status']}. Périmètre : {pr['scope']}.",
                "",
                "Pièces : " + " ; ".join(pr["pieces"]) + ".",
                "",
            ]
        )
        lines.extend(
            f"{st['order']}. {st['action']} ({st['source']['doc_id']}, page {st['source']['page']})"
            for st in pr["steps"]
        )
        lines.extend(
            [
                "",
                "Contact : " + str(pr["contact"]),
                "",
                "À préciser : " + " ; ".join(pr["unknown"]) + ".",
                "",
            ]
        )
    (DATA / "content/procedures.md").write_text("\n".join(lines), encoding="utf-8")
    clubs = [
        ("DevTalents", "Fehima Achour", True),
        ("EsprimYun", "Haifa Mohdhi", True),
        ("IEEE", "Imen Mestiri", True),
        ("OnlyEvents", "Hiba Mohdhi", True),
        ("Sci-Data", "Amina Rouis& Mars", True),
        ("Esprim Robots", "Mouna Ben Smida", True),
        ("Yassima Club", "Kawther Rebhi", True),
        ("AEROESPRIM", "Hajer Maraoui", True),
        ("Hunters’s", "Samia ben ismail", True),
        ("MecaEsprim", "Mohamed Amine Chriaa", False),
        ("Sport", "Mohamed Amone Chiraa", False),
    ]
    rows = [
        dict(
            club_id=f"CLUB{i:03}",
            name=n,
            responsable_as_printed=r,
            approved_in_source=a,
            period="2025-2026",
            source=cite("DOC008", 1),
            source_duplicate=cite("DOC007", 1),
            current_status="unconfirmed_2026_2027",
            contact_email=None,
            adhesion=None,
            review_status="ai_transcription_pending_human",
            warning="Responsable transcrit tel quel; ne pas corriger ni inventer un contact personnel.",
        )
        for i, (n, r, a) in enumerate(clubs, 1)
    ]
    dump(DATA / "content/clubs.json", rows)
    csvout(DATA / "content/clubs_a_confirmer.csv", rows)
    events = [
        (
            "SciData mini-training",
            "2025-09-17",
            2,
            "Date explicite, événement historique.",
        ),
        (
            "Participation TWiSE Night INSAT Tunis",
            "2025-09-26",
            3,
            "Date explicite, événement historique.",
        ),
        (
            "IEEE Insight Cybersecurity Hackathon",
            "2025-11-29 / 2025-11-30",
            6,
            "Dates imprimées, historique. Autres dates de cette page sans année et jours de semaine incohérents avec 2025.",
        ),
        (
            "Assemblée générale IEEE",
            "Tuesday November 12, 8:00 PM",
            6,
            "Année absente, ne pas normaliser en 2025 automatiquement.",
        ),
        (
            "Workshop cybersécurité IEEE",
            "Friday November 15, 1:00 PM–4:00 PM",
            6,
            "Année absente, ne pas présenter comme événement à venir.",
        ),
        (
            "Compétition n8n",
            "Saturday April 25",
            12,
            "Année absente, date non résolue.",
        ),
    ]
    dump(
        DATA / "content/evenements_historique.json",
        [
            dict(
                event_id=f"EVT{i:03}",
                title=t,
                date_as_printed=dt,
                source=cite("DOC008", pg),
                status="historical_or_date_unresolved",
                upcoming=False,
                warning=w,
            )
            for i, (t, dt, pg, w) in enumerate(events, 1)
        ],
    )


def calibration_notes():
    q = readl(DATA / "evaluation/calibration/v2/calibration_a_revalider.jsonl")
    notes = []
    for row in q:
        if row["answerable"]:
            continue
        sid = row["qid"]
        extra = (
            [
                "DOC004 page 3 articles 21–24 : rapport/jury/PFE, mais pas la personne approuvant le sujet ni un délai chiffré de dépôt de rapport."
            ]
            if sid in {"CAL-EN-006", "CAL-EN-010", "CAL-AR-009"}
            else [
                "DOC006 contient des opportunités en France et un processus général, mais ce document ESPRIT 2024 ne donne pas les conditions actuelles confirmées pour ESPRIM."
            ]
            if sid == "CAL-AR-006"
            else [
                "DOC004 mentionne des stages obligatoires mais ne fixe pas de durée minimale de stage technicien. DOC005 contient des volumes/ECTS qui ne doivent pas être convertis arbitrairement en durée de stage."
            ]
            if sid == "CAL-FR-007"
            else [
                "Les nouvelles sources ne donnent pas de preuve explicite identifiée pour cette question lors de la revue assistée; confirmer par une relecture humaine complète."
            ]
        )
        notes.append(
            {
                "qid": sid,
                "question": row["question"],
                "proposed_answerable": False,
                "review_basis": extra,
                "human_review_status": "pending",
                "decision": "Do not silently approve the old refusal; verify against the exact expanded index.",
            }
        )
    jsonl(DATA / "evaluation/calibration/v2/revue_refus_proches.jsonl", notes)


def main():
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--synthetic-only",
        action="store_true",
        help="Rebuild only train/validation and chunk mapping; leave approved content and calibration unchanged.",
    )
    args = parser.parse_args()
    rows = synthetic()
    mapped_pairs(rows)
    if args.synthetic_only:
        print(
            "75 rewritten synthetic questions and mapped pairs regenerated; approval remains false."
        )
        return
    content()
    calibration_notes()
    print(
        "75 synthetic drafts; 3 ESPRIM procedure drafts plus 1 mobility draft; 11 club records; historical event records; calibration review notes created."
    )


if __name__ == "__main__":
    main()
