"""Create source-grounded draft content, synthetic data and reviewer worksheets."""

from __future__ import annotations
import hashlib, json, re, sys
from pathlib import Path
from build_data import ROOT, DATA, DATE, dump, jsonl, readl, csvout, clean


def normalize(t):
    return re.sub(r"\s+", " ", t).casefold()


# Curated by the assistant from the five original brochures, never from reserved test documents.
# A fact is not a certification offer, syllabus version, or promise of professional eligibility.
FACTS = {
    "DOC009": [
        (
            "JAVA",
            (
                "Quel langage orienté objet est cité ?",
                "Which object oriented programming language is named?",
                "ما لغة البرمجة كائنية التوجه المذكورة؟",
            ),
        ),
        (
            "UML",
            (
                "Quel langage de modélisation est mentionné ?",
                "Which modelling language is mentioned?",
                "ما لغة النمذجة المذكورة؟",
            ),
        ),
        (
            "BDNoSQL",
            (
                "Quelle technologie de données NoSQL est citée ?",
                "Which NoSQL data technology is named?",
                "ما تقنية بيانات NoSQL المذكورة؟",
            ),
        ),
        (
            "Devops",
            (
                "Quelle pratique DevOps apparaît dans les domaines enseignés ?",
                "Which DevOps practice appears among the teaching domains?",
                "ما ممارسة DevOps الواردة ضمن مجالات التدريس؟",
            ),
        ),
        (
            "Deep learning",
            (
                "Quel domaine de deep learning est mentionné ?",
                "Which deep learning field is mentioned?",
                "ما مجال التعلم العميق المذكور؟",
            ),
        ),
    ],
    "DOC010": [
        (
            "VHDL",
            (
                "Quel langage de description des circuits numériques est cité ?",
                "Which hardware description language is named?",
                "ما لغة وصف الدارات الرقمية المذكورة؟",
            ),
        ),
        (
            "Robotique",
            (
                "La robotique fait-elle partie des domaines présentés ?",
                "Is robotics among the fields presented?",
                "هل الروبوتات ضمن المجالات المعروضة؟",
            ),
        ),
        (
            "CATIA et ABACUS",
            (
                "Quels outils sont cités pour la modélisation et le calcul par éléments finis ?",
                "Which tools are named for modelling and finite element analysis?",
                "ما الأدوات المذكورة للنمذجة وحساب العناصر المحدودة؟",
            ),
        ),
        (
            "Linux",
            (
                "Quel système d’exploitation est nommé ?",
                "Which operating system is named?",
                "ما نظام التشغيل المذكور؟",
            ),
        ),
        (
            "TOEIC",
            (
                "Quel test de langue est cité dans l’approche professionnelle ?",
                "Which language test is named in the professional approach?",
                "ما اختبار اللغة المذكور ضمن المقاربة المهنية؟",
            ),
        ),
    ],
    "DOC011": [
        (
            "C Embarqué",
            (
                "Quel langage C spécialisé est mentionné ?",
                "Which specialised C programming area is named?",
                "ما مجال برمجة C المتخصص المذكور؟",
            ),
        ),
        (
            "RTOS",
            (
                "Quel type de système d’exploitation temps réel est cité ?",
                "Which type of real time operating system is named?",
                "ما نوع نظام التشغيل الآني المذكور؟",
            ),
        ),
        (
            "UART",
            (
                "Quel protocole UART apparaît parmi les communications standards ?",
                "Which UART protocol appears among standard communications?",
                "ما بروتوكول UART المذكور ضمن الاتصالات القياسية؟",
            ),
        ),
        (
            "machine learning",
            (
                "Quel apprentissage automatique est mentionné ?",
                "Which machine learning field is mentioned?",
                "ما مجال تعلم الآلة المذكور؟",
            ),
        ),
        (
            "TOEIC",
            (
                "Quel test de langue figure dans l’approche professionnelle ?",
                "Which language test appears in the professional approach?",
                "ما اختبار اللغة الوارد ضمن المقاربة المهنية؟",
            ),
        ),
    ],
    "DOC012": [
        (
            "Step 7 et WinCC",
            (
                "Quels outils d’automatisation sont cités avec les outils numériques ?",
                "Which automation tools are listed with numerical tools?",
                "ما أدوات الأتمتة الواردة مع الأدوات الرقمية؟",
            ),
        ),
        (
            "Robotique",
            (
                "La robotique est-elle mentionnée parmi les systèmes automatisés ?",
                "Is robotics mentioned among automated systems?",
                "هل الروبوتات مذكورة ضمن الأنظمة المؤتمتة؟",
            ),
        ),
        (
            "Maintenance Industrielle",
            (
                "Quel domaine de maintenance est présenté ?",
                "Which maintenance field is presented?",
                "ما مجال الصيانة المعروض؟",
            ),
        ),
        (
            "TOEIC",
            (
                "Quel test de langue apparaît dans l’approche professionnelle ?",
                "Which language test appears in the professional approach?",
                "ما اختبار اللغة الوارد ضمن المقاربة المهنية؟",
            ),
        ),
        (
            "JAVA",
            (
                "Quel langage orienté objet est cité ?",
                "Which object oriented programming language is named?",
                "ما لغة البرمجة كائنية التوجه المذكورة؟",
            ),
        ),
    ],
    "DOC013": [
        (
            "thermodynamique",
            (
                "Quelle discipline thermodynamique est citée ?",
                "Which thermodynamics discipline is named?",
                "ما تخصص الديناميكا الحرارية المذكور؟",
            ),
        ),
        (
            "énergies renouvelables",
            (
                "Quel domaine des énergies renouvelables apparaît ?",
                "Which renewable energy field appears?",
                "ما مجال الطاقات المتجددة الوارد؟",
            ),
        ),
        (
            "froid à sorption et solaire",
            (
                "Quels procédés de froid à sorption et solaire sont cités ?",
                "Which sorption and solar cooling processes are named?",
                "ما تقنيات التبريد بالامتزاز والطاقة الشمسية المذكورة؟",
            ),
        ),
        (
            "thermique du bâtiment",
            (
                "Quel domaine thermique lié au bâtiment est mentionné ?",
                "Which building related thermal field is mentioned?",
                "ما المجال الحراري المتعلق بالمباني المذكور؟",
            ),
        ),
        (
            "projet de création d’entreprise",
            (
                "Quel projet entrepreneurial est cité ?",
                "Which entrepreneurship project is named?",
                "ما المشروع المتعلق بإنشاء مؤسسة المذكور؟",
            ),
        ),
    ],
}


def synthetic():
    pages = {(p["doc_id"], p["page"]): p for p in readl(DATA / "corpus/pages.jsonl")}
    sources = {
        s["doc_id"]: s
        for s in json.loads((DATA / "corpus/manifest.json").read_text(encoding="utf-8"))
    }
    split = json.loads(
        (DATA / "evaluation/split_manifest.json").read_text(encoding="utf-8")
    )
    rows = []
    for sid, facts in FACTS.items():
        source = pages[sid, 1]
        text = source["text"]
        flat = normalize(text)
        for n, (term, questions) in enumerate(facts, 1):
            start = flat.find(normalize(term))
            assert start >= 0, (sid, term)
            # Preserve a literal contiguous proof from the normalized page.
            plain = re.sub(r"\s+", " ", text)
            span_start = max(0, start - 85)
            span_end = min(len(plain), start + len(term) + 110)
            proof = plain[span_start:span_end]
            for lang, q in zip(["fr", "en", "ar"], questions):
                title = sources[sid]["title"]
                question = (
                    f"Selon la {title.lower()}, {q[0].lower() + q[1:]}"
                    if lang == "fr"
                    else f"In the brochure « {title} », {q[0].lower() + q[1:]}"
                    if lang == "en"
                    else f"حسب المطوية « {title} »، {q}"
                )
                answer = (
                    f"La brochure mentionne « {term} »."
                    if lang == "fr"
                    else f"The brochure mentions “{term}”."
                    if lang == "en"
                    else f"تذكر المطوية « {term} »."
                )
                rows.append(
                    dict(
                        qid=f"SYN-{sid}-{n:02}-{lang.upper()}",
                        question=question,
                        language=lang,
                        answerable=True,
                        gold_pages=[{"doc_id": sid, "page": 1}],
                        reference_answer=answer,
                        evidence=[{"doc_id": sid, "page": 1, "quote": proof}],
                        expected_term=term,
                        intent_group=f"{sid}-fact-{n:02}",
                        source_doc_ids=[sid],
                        split="train" if sid in split["train"] else "validation",
                        origin="llm_assisted_curated_template",
                        synthetic=True,
                        human_review_status="pending",
                        approved_for_training=False,
                        corpus_id=source["corpus_id"],
                        filter_checks={
                            "literal_term_present": True,
                            "literal_evidence_present": normalize(proof) in flat,
                            "test_source_disjoint": sid not in split["test_reserved"],
                        },
                    )
                )
    assert len(rows) == 75
    for name in ["train", "validation"]:
        selected = [r for r in rows if r["split"] == name]
        jsonl(DATA / f"training/{name}_synthetic_DRAFT.jsonl", selected)
        csvout(DATA / f"training/{name}_synthetic_A_RELIRE.csv", selected)
    dump(
        DATA / "training/generation_protocol.json",
        {
            "created_on": DATE,
            "generation": "assistant selected five source-supported facts per brochure; multilingual templates; no external API used",
            "counts": {"train": 60, "validation": 15},
            "limitations": [
                "Only 20 train fact groups, three languages per group; small and templated, not a sufficient learning corpus by itself.",
                "Some questions contain the expected technical term and are easy; diversify after human review.",
                "Arabic wording and semantic sufficiency require a human reviewer.",
                "All examples remain quarantined, approved_for_training=false.",
                "No synthetic questions generated from reserved test documents.",
            ],
            "no_test_overlap_claim": "Source-disjoint by manifest; semantic overlap still requires human review when test questions are written.",
        },
    )
    return rows


def mapped_pairs(rows):
    repo = (
        ROOT
        if (ROOT / "src").is_dir()
        else ROOT / "repo_review/student-life-assistant-main"
    )
    sys.path.insert(0, str(repo))
    from src.ingestion.loader import Page
    from src.ingestion.chunking import build_chunks
    from src.retrieval.bm25 import BM25
    from src.common.schemas import TrainingPair

    allpages = readl(DATA / "corpus/pages.jsonl")
    chunks = []
    for sid in FACTS:
        pp = [
            Page(
                p["doc_id"],
                p["page"],
                p["text"],
                p["language"],
                {
                    "version": p["version"],
                    "family": p["family"],
                    "source_url": p["source_url"],
                    "file": p["file"],
                    "verification_status": p["verification_status"],
                    "warning": p["warning"],
                },
            )
            for p in allpages
            if p["doc_id"] == sid
        ]
        chunks.extend(build_chunks(pp, chunk_size=300, overlap=50))
    jsonl(DATA / "training/chunks_snapshot.jsonl", [c.model_dump() for c in chunks])
    mapped = []
    unmapped = []
    for row in rows:
        sid = row["source_doc_ids"][0]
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
            and c.doc_id != sid
            and normalize(row["expected_term"]) not in normalize(c.text)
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
        mapped.append(
            {
                "qid": row["qid"],
                "split": row["split"],
                "pair": pair.model_dump(),
                "human_review_status": "pending",
                "approved_for_training": False,
                "hard_negative_status": "lexical_candidates_not_human_validated",
                "mapping": "chunk_size=300 words; overlap=50 words; local M1 snapshot; remap if chunking changes",
            }
        )
    for name in ["train", "validation"]:
        jsonl(
            DATA / f"training/{name}_pairs_mapped_DRAFT.jsonl",
            [r for r in mapped if r["split"] == name],
        )
    dump(
        DATA / "training/chunk_mapping_report.json",
        {
            "mapped": len(mapped),
            "unmapped": unmapped,
            "chunk_count": len(chunks),
            "schema_check": "All pair payloads validated with the supplied local TrainingPair model. No shared schema modified.",
            "source_code_snapshot": "develop cb5d5464f7a4c426a0046546d481d6dee608ecf3, inspected on 2026-11-23",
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
    rows = synthetic()
    mapped_pairs(rows)
    content()
    calibration_notes()
    print(
        "75 synthetic drafts; 3 ESPRIM procedure drafts plus 1 mobility draft; 11 club records; historical event records; calibration review notes created."
    )


if __name__ == "__main__":
    main()
