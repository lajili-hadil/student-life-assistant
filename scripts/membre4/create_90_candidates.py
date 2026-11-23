"""90 natural-language candidates for human review, with truthful provenance."""

import json, re
from collections import Counter
from build_data import DATA, dump, jsonl, readl, csvout


def norm(x):
    return re.sub(r"\s+", " ", x).strip()


def main():
    pages = {(p["doc_id"], p["page"]): p for p in readl(DATA / "corpus/pages.jsonl")}
    snapshot = json.loads(
        (DATA / "corpus/corpus_snapshot.json").read_text(encoding="utf-8")
    )
    records = []

    def add(
        intent, topic, qs, answers, evidence, related=None, reason=None, locator=None
    ):
        positive = answers is not None
        ev = []
        for sid, page, fragment in evidence:
            text = norm(pages[sid, page]["text"])
            fragment = norm(fragment)
            if fragment not in text:
                raise ValueError((intent, sid, page, fragment))
            ev.append({"doc_id": sid, "page": page, "quote": fragment})
        gold = list(
            {
                (e["doc_id"], e["page"]): {"doc_id": e["doc_id"], "page": e["page"]}
                for e in ev
            }.values()
        )
        refs = gold if positive else (related or [])
        for idx, (lang, q) in enumerate(zip(["fr", "en", "ar"], qs)):
            records.append(
                dict(
                    qid="",
                    question=q,
                    language=lang,
                    answerable=positive,
                    gold_pages=gold if positive else [],
                    reference_answer=answers[idx] if positive else None,
                    evidence=ev,
                    related_pages=related or [],
                    intent_group="TEST-CAND-" + intent,
                    topic=topic,
                    source_doc_ids=sorted({g["doc_id"] for g in refs}),
                    source_locator=locator,
                    annotation_reason=reason
                    or "Réponse appuyée par les extraits; exactitude sémantique et traduction à valider humainement.",
                    corpus_id=snapshot["review_corpus_id"],
                    origin="ai_assisted",
                    author="",
                    reviewer="",
                    human_review_status="pending",
                    split="test_candidate_not_final",
                    approved_for_final_test=False,
                )
            )

    add(
        "absence_limit",
        "reglement",
        (
            "À partir de quel taux d’absence je risque de ne plus pouvoir passer l’examen principal d’une UE, d’après le règlement fourni ?",
            "According to the supplied regulations, when can absences prevent me from taking a course unit’s main exam?",
            "حسب النظام الداخلي المرفق، متى يمكن أن تمنعني الغيابات من اجتياز امتحان الدورة الرئيسية لوحدة تعليمية؟",
        ),
        (
            "Le taux autorisé est de 25 % du volume horaire semestriel de l’UE. Au-delà, l’étudiant n’est pas autorisé à passer l’examen principal de cette UE.",
            "The permitted absence rate is 25% of the unit’s semester teaching hours. Above that rate, the student cannot take that unit’s main-session exam.",
            "نسبة الغياب المسموح بها هي 25٪ من الحجم الساعي السداسي للوحدة. عند تجاوزها لا يُسمح للطالب باجتياز امتحان الدورة الرئيسية لتلك الوحدة.",
        ),
        [
            ("DOC004", 1, "Le taux d’absence autorisé est fixé à 25%"),
            (
                "DOC004",
                1,
                "Au -delà, l’étudiant n’est pas autorisé à passer les examens de la session principale de l’unité d’enseignement concerné e.",
            ),
        ],
    )
    add(
        "semester_length",
        "reglement",
        (
            "Combien de semaines d’enseignement comporte un semestre selon cet extrait du règlement ?",
            "How many teaching weeks are there in a semester according to this extract of the regulations?",
            "كم عدد أسابيع التدريس في السداسي حسب هذا المقتطف من النظام الداخلي؟",
        ),
        (
            "Chaque semestre comprend 14 semaines d’enseignement.",
            "Each semester contains 14 teaching weeks.",
            "يتضمن كل سداسي 14 أسبوعًا من التدريس.",
        ),
        [("DOC004", 1, "Chaque semestre comprend 14 semaines d’enseignement")],
    )
    add(
        "assessment_with_project",
        "reglement",
        (
            "Comment se répartit la note d’un module évalué par contrôle continu, TP ou projet et examen ?",
            "How is the grade weighted for a module assessed through continuous assessment, practical work or a project, and an exam?",
            "كيف توزّع علامة مادة تُقيّم بالمراقبة المستمرة والأعمال التطبيقية أو المشروع والامتحان؟",
        ),
        (
            "30 % de contrôle continu, 20 % de TP ou projet et 50 % d’examen. Le règlement prévoit une pondération variable pour les projets intégrés.",
            "Continuous assessment counts for 30%, practical work or a project for 20%, and the exam for 50%. Integrated projects have variable weights.",
            "تحتسب المراقبة المستمرة بنسبة 30٪، والأعمال التطبيقية أو المشروع بنسبة 20٪، والامتحان بنسبة 50٪. وتختلف أوزان التقييم بالنسبة للمشاريع المندمجة.",
        ),
        [
            ("DOC004", 1, "CC + TP (ou Projet)+ Examen 30% 20% 50%"),
            (
                "DOC004",
                1,
                "Pour les projets intégrés, la pondération est variable selon le type de projet.",
            ),
        ],
    )
    add(
        "main_session_promotion",
        "reglement",
        (
            "Quelles conditions faut-il réunir pour être admis en année supérieure à la session principale du cycle ingénieur ?",
            "What conditions must an engineering-cycle student meet to pass the year in the main session?",
            "ما الشروط المطلوبة للنجاح إلى السنة الموالية في الدورة الرئيسية من المرحلة الهندسية؟",
        ),
        (
            "Une moyenne générale d’au moins 10/20, 60 ECTS acquis pour l’année et aucun crédit antérieur non validé.",
            "An overall average of at least 10/20, 60 ECTS earned for the current year, and no outstanding credits from previous years.",
            "معدل عام لا يقل عن 10 من 20، واكتساب 60 رصيد ECTS للسنة الحالية، وعدم وجود أرصدة سابقة غير مصادق عليها.",
        ),
        [
            (
                "DOC004",
                1,
                "-La moyenne générale doit être supérieure ou égale à 10/20.",
            ),
            (
                "DOC004",
                1,
                "-Le nombre d’ECTS acquis pour l’année en cours doit être égal à 60 ECTS.",
            ),
            (
                "DOC004",
                1,
                "-Le nombre d’ECTS antérieurs cumulés non validés doit être nul.",
            ),
        ],
    )
    add(
        "unit_threshold_with_passing_average",
        "reglement",
        (
            "Si ma moyenne générale atteint 10/20, quelle moyenne me permet de valider une UE et y a-t-il une exception pour les projets ?",
            "If my overall average is at least 10/20, what unit average is needed for validation, and is there a different rule for projects?",
            "إذا بلغ معدلي العام 10 من 20، فما معدل الوحدة اللازم للمصادقة عليها، وهل تختلف القاعدة بالنسبة للمشاريع؟",
        ),
        (
            "Une UE est validée à partir de 8/20 lorsque la moyenne générale est d’au moins 10/20. Les projets exigent au moins 10/20.",
            "A unit is validated with at least 8/20 when the overall average is at least 10/20. Projects require at least 10/20.",
            "تصادق الوحدة بمعدل لا يقل عن 8 من 20 عندما يكون المعدل العام 10 من 20 على الأقل. أما المشاريع فتتطلب 10 من 20 على الأقل.",
        ),
        [
            (
                "DOC004",
                1,
                "-Si la moyenne générale est supérieure ou égale à 10/20, l’UE est validée avec une moyenne supérieure ou égale à 08/20, exceptés les projets qui ne sont validés qu’avec une moyenne supérieure ou égale à 10/20.",
            )
        ],
    )
    add(
        "unit_threshold_below_passing_average",
        "reglement",
        (
            "Et si ma moyenne générale est inférieure à 10/20, quelle moyenne faut-il avoir dans une UE pour la valider ?",
            "What unit average is needed for validation if my overall average is below 10/20?",
            "ما معدل الوحدة المطلوب للمصادقة عليها إذا كان المعدل العام أقل من 10 من 20؟",
        ),
        (
            "Dans ce cas, l’UE est validée avec une moyenne d’au moins 10/20.",
            "In that case, the unit requires an average of at least 10/20 for validation.",
            "في هذه الحالة تتطلب المصادقة على الوحدة معدلًا لا يقل عن 10 من 20.",
        ),
        [
            (
                "DOC004",
                1,
                "-Si la moyenne générale est inférieure à 10/20, l’UE est validée avec une moyenne supérieure ou égale à",
            ),
            ("DOC004", 2, "10/20."),
        ],
        reason="La phrase commence en page physique 1 et se termine au début de la page 2. Les deux pages sont nécessaires à la preuve.",
    )
    add(
        "resit_below_ten",
        "reglement",
        (
            "Avec une moyenne générale inférieure à 10/20 à la session principale, quels modules puis-je repasser au rattrapage ?",
            "If my overall average is below 10/20 in the main session, which modules can I retake?",
            "إذا كان معدلي العام أقل من 10 من 20 في الدورة الرئيسية، فما المواد التي يمكنني إعادة امتحانها في التدارك؟",
        ),
        (
            "Tous les modules dont la moyenne est inférieure à 10/20.",
            "All modules whose average is below 10/20.",
            "جميع المواد التي يقل معدلها عن 10 من 20.",
        ),
        [
            (
                "DOC004",
                2,
                "-Moyenne générale en session principale est inférieure à 10/20 : l’étudiant a le droit de repasser tous les modules dont la moyenne est inférieure à 10/20.",
            )
        ],
    )
    add(
        "integrated_project_validation",
        "reglement",
        (
            "Un projet intégré peut-il être repassé au rattrapage ordinaire si j’ai réussi mon année ?",
            "If I have passed the year, can an integrated project be retaken in the ordinary resit session?",
            "إذا نجحت في السنة، فهل يمكنني تدارك مشروع مندمج في دورة التدارك العادية؟",
        ),
        (
            "Non. Les projets intégrés ne sont pas rattrapables en session ordinaire ; ils sont à valider lors d’une session exceptionnelle de validation de projets pour les étudiants ayant réussi leur année.",
            "No. Integrated projects are not retaken in the ordinary resit session. Students who have passed the year validate them in an exceptional project-validation session.",
            "لا. لا تُتدارك المشاريع المندمجة في الدورة العادية، بل تُصادق عليها دورة استثنائية للمشاريع بالنسبة للطلبة الناجحين في السنة.",
        ),
        [
            (
                "DOC004",
                2,
                "Les projets intégrés ne sont pas rattrapables et sont considérés comme crédits à valider lors d’une session exceptionnelle de validation de projets. Ceci est valable pour les étudiants ayant réussi l’année en cours.",
            )
        ],
    )
    add(
        "repeat_year_limit",
        "reglement",
        (
            "Combien de fois le redoublement est-il autorisé dans un cycle de formation ?",
            "How many times can a student repeat a year during one training cycle?",
            "كم مرة يُسمح للطالب بالرسوب وإعادة السنة خلال المرحلة الدراسية الواحدة؟",
        ),
        (
            "Une seule fois au cours d’un cycle de formation.",
            "Only once during a training cycle.",
            "مرة واحدة فقط خلال المرحلة الدراسية الواحدة.",
        ),
        [
            (
                "DOC004",
                2,
                "Le redoublement est autorisé une seule fois au cours d'un cycle de formation.",
            )
        ],
    )
    add(
        "exam_lateness",
        "reglement",
        (
            "Si j’arrive en retard à un examen, quel est le retard maximal accepté et est-ce que je récupère le temps perdu ?",
            "If I arrive late for an exam, what is the maximum delay allowed, and do I get extra time?",
            "إذا وصلت متأخرًا إلى الامتحان، فما أقصى تأخير مسموح به، وهل أحصل على وقت إضافي؟",
        ),
        (
            "L’accès reste autorisé si le retard ne dépasse pas 20 minutes après le début réel de l’épreuve. Aucun temps supplémentaire n’est accordé.",
            "Entry is allowed up to 20 minutes after the actual start of the exam. No extra time is given.",
            "يُسمح بالدخول إذا لم يتجاوز التأخير 20 دقيقة بعد البداية الفعلية للامتحان، دون منح وقت إضافي.",
        ),
        [
            (
                "DOC004",
                3,
                "uniquement si le retard n’excède pas 20 minutes. Aucun temps supplémentaire de composition ne sera donné au candidat concerné.",
            )
        ],
    )
    add(
        "leave_exam_early",
        "reglement",
        (
            "Puis-je rendre ma copie et quitter la salle moins de 30 minutes après le début d’un examen ?",
            "Can I submit my paper and leave less than 30 minutes after an exam starts?",
            "هل يمكنني تسليم ورقتي ومغادرة القاعة قبل مرور 30 دقيقة على بداية الامتحان؟",
        ),
        (
            "Non, le règlement interdit de quitter la salle avant au moins 30 minutes depuis le début de l’épreuve.",
            "No. The regulations prohibit leaving the room before at least 30 minutes have elapsed.",
            "لا. يمنع النظام الداخلي مغادرة القاعة قبل مرور 30 دقيقة على الأقل من بداية الامتحان.",
        ),
        [
            (
                "DOC004",
                3,
                "quitter la salle d’examen et ce : * avant 30 minutes au minimum depuis le début de l’épreuve",
            )
        ],
    )
    add(
        "review_marks_limit",
        "reglement",
        (
            "Pour combien de modules ai-je le droit de revoir mes notes, et puis-je demander une deuxième correction ?",
            "For how many modules can I review my marks, and may I request a second marking?",
            "في كم مادة يمكنني مراجعة علاماتي، وهل يسمح بطلب تصحيح ثانٍ؟",
        ),
        (
            "Le règlement prévoit de revoir les notes de deux modules d’examen et ne permet pas de demander une deuxième correction.",
            "The regulations allow marks to be reviewed for two exam modules, but do not permit a request for a second marking.",
            "ينص النظام الداخلي على مراجعة علامات مادتين امتحانيتين، ولا يسمح بطلب تصحيح ثانٍ.",
        ),
        [
            (
                "DOC004",
                2,
                "L’étudiant a le droit seulement de revoir les notes obtenu es dans deux modules d’examens tout en sachant que la demande d’une deuxième correction n’est pas permise.",
            )
        ],
    )

    modules = readl(DATA / "processed/plans_ingenieur_modules.jsonl")
    choices = [
        (
            "uml_credits",
            "3A",
            4,
            (
                "Dans le plan 3A fourni, combien de crédits ECTS et d’heures sont prévus pour le module UML ?",
                "In the supplied 3A study plan, how many ECTS credits and hours are assigned to the UML module?",
                "في مخطط 3A المرفق، كم رصيد ECTS وكم ساعة مخصصة لمادة UML؟",
            ),
            (
                "4 ECTS et 42 heures.",
                "4 ECTS credits and 42 hours.",
                "4 أرصدة ECTS و42 ساعة.",
            ),
        ),
        (
            "django_semester",
            "3A",
            10,
            (
                "Dans quel semestre le plan 3A place-t-il Technologies Web 2.0 (Django) ?",
                "Which semester contains Technologies Web 2.0 (Django) in the 3A plan?",
                "في أي سداسي ترد مادة Technologies Web 2.0 (Django) ضمن مخطط 3A؟",
            ),
            ("Au semestre S1.", "In semester S1.", "في السداسي S1."),
        ),
        (
            "advanced_ml_hours",
            "4DS",
            5,
            (
                "Dans le plan 4DS, quel est le volume horaire de Machine learning avancé ?",
                "How many teaching hours are allocated to Machine learning avancé in the 4DS plan?",
                "كم ساعة مخصصة لمادة Machine learning avancé في مخطط 4DS؟",
            ),
            ("42 heures.", "42 hours.", "42 ساعة."),
        ),
        (
            "deep_learning_semester_credits",
            "4DS",
            20,
            (
                "Pour le module intitulé exactement Deep learning dans 4DS, quel semestre et combien d’ECTS sont indiqués ?",
                "For the module named exactly Deep learning in 4DS, which semester and how many ECTS credits are listed?",
                "بالنسبة للمادة المسماة تحديدًا Deep learning في مخطط 4DS، ما السداسي وعدد أرصدة ECTS المذكوران؟",
            ),
            (
                "S2 et 2 ECTS. Ne pas confondre ce module avec Advance Deep Learning, également présent dans la feuille.",
                "S2 and 2 ECTS credits. This is distinct from the Advance Deep Learning module also listed on that sheet.",
                "السداسي S2 ورصيدان ECTS. وهذه المادة مختلفة عن Advance Deep Learning الواردة أيضًا في الورقة.",
            ),
        ),
        (
            "pfe_plan_credits",
            "5CC",
            17,
            (
                "Combien d’ECTS le module Stage PFE représente-t-il dans le plan 5CC fourni ?",
                "How many ECTS credits does Stage PFE carry in the supplied 5CC plan?",
                "كم رصيد ECTS يمثل Stage PFE في مخطط 5CC المرفق؟",
            ),
            ("30 ECTS.", "30 ECTS credits.", "30 رصيد ECTS."),
        ),
    ]
    for intent, sheet, row, qs, ans in choices:
        m = next(x for x in modules if x["sheet"] == sheet and x["row"] == row)
        text = pages["DOC005", m["page"]]["text"]
        line = next(x for x in text.splitlines() if f"C{row}=" in x)
        ev = [("DOC005", m["page"], line)]
        if intent in {"django_semester", "deep_learning_semester_credits"}:
            marker = "S1" if intent == "django_semester" else "S2"
            ev.append(
                (
                    "DOC005",
                    m["page"],
                    next(
                        x
                        for x in text.splitlines()
                        if re.search(r"B\d+=" + marker + r"$", x)
                    ),
                )
            )
        add(
            intent,
            "plans_ingenieur",
            qs,
            ans,
            ev,
            locator={
                "kind": "xlsx_sheet_ordinal",
                "sheet": sheet,
                "cells": m["source_cells"],
                "page_is_sheet_ordinal_not_pdf_page": True,
            },
        )

    add(
        "techno1_math",
        "plans_prepa",
        (
            "Dans le tableau de première année TECHNO, quel volume hebdomadaire et quel coefficient sont indiqués pour les mathématiques ?",
            "In the first-year TECHNO table, what weekly hours and coefficient are listed for mathematics?",
            "في جدول السنة الأولى TECHNO، ما الحجم الساعي الأسبوعي ومعامل مادة الرياضيات؟",
        ),
        (
            "10 heures par semaine et un coefficient de 10.",
            "10 hours per week, with a coefficient of 10.",
            "10 ساعات أسبوعيًا ومعامل 10.",
        ),
        [("IMG001", 1, "Mathématiques | 10h00 | 06h00 | 04h00 | . | 10 | 04h00")],
        locator={"kind": "image", "row": "Mathématiques"},
    )
    add(
        "mp2_math_exam_duration",
        "plans_prepa",
        (
            "Quelle durée d’épreuve est affichée pour les mathématiques dans le tableau MP de deuxième année ?",
            "What examination duration is shown for mathematics in the second-year MP table?",
            "ما مدة اختبار الرياضيات المعروضة في جدول السنة الثانية MP؟",
        ),
        (
            "Le tableau affiche 7 heures ; cette valeur doit être vérifiée lors de la relecture de l’image source.",
            "The table shows 7 hours; this value should be checked during review of the source image.",
            "يعرض الجدول مدة 7 ساعات، وينبغي التثبت من هذه القيمة عند مراجعة الصورة الأصلية.",
        ),
        [("IMG004", 1, "Mathématiques | 12h00 | 8h00 | 4h00 | . | 14 | 7h00")],
        locator={"kind": "image", "row": "Mathématiques"},
    )
    add(
        "pc1_physics_hours",
        "plans_prepa",
        (
            "En première année PC, combien d’heures de physique sont prévues par semaine, dont combien de TP ?",
            "In first-year PC, how many weekly physics hours are listed, including how many practical-work hours?",
            "في السنة الأولى PC، كم ساعة فيزياء أسبوعيًا يذكر الجدول، وكم منها للأعمال التطبيقية؟",
        ),
        (
            "9 heures au total, dont 2 heures de TP.",
            "9 hours in total, including 2 hours of practical work.",
            "9 ساعات إجمالًا، منها ساعتان للأعمال التطبيقية.",
        ),
        [("IMG005", 1, "Physique | 09h00 | 05h00 | 02h00 | 02h00 | 10 | 03h00")],
        locator={"kind": "image", "row": "Physique"},
    )
    add(
        "ieee_historical_status",
        "clubs",
        (
            "Dans la liste des clubs 2025–2026, IEEE est-il indiqué comme approuvé et actif ?",
            "Does the 2025–2026 club list mark IEEE as approved and active?",
            "هل تذكر قائمة النوادي لسنة 2025–2026 أن نادي IEEE مصادق عليه ونشط؟",
        ),
        (
            "Oui, pour la période 2025–2026 de cette liste. Cela ne confirme pas automatiquement son statut en 2026–2027.",
            "Yes, for the 2025–2026 period covered by the list. This does not automatically confirm its 2026–2027 status.",
            "نعم، بالنسبة لفترة 2025–2026 التي تغطيها القائمة. ولا يؤكد ذلك تلقائيًا وضعه خلال 2026–2027.",
        ),
        [("DOC008", 1, "IEEE Imen Mestiri Approuvé et Actif")],
    )
    add(
        "meca_historical_status",
        "clubs",
        (
            "Quel statut la liste 2025–2026 attribue-t-elle à MecaEsprim ?",
            "What status does the 2025–2026 list give MecaEsprim?",
            "ما الوضع الذي تسنده قائمة 2025–2026 إلى نادي MecaEsprim؟",
        ),
        (
            "La liste indique « Non approuvé ». C’est le statut de cette liste historique, pas une confirmation de la situation actuelle.",
            "The list states “Non approuvé” (not approved). This is a historical entry, not confirmation of the current situation.",
            "تذكر القائمة «Non approuvé»، أي غير مصادق عليه. وهذا وضع تاريخي في تلك القائمة وليس تأكيدًا للوضع الحالي.",
        ),
        [("DOC008", 1, "MecaEsprim Mohamed Amine Chriaa Non approuvé")],
    )
    add(
        "prepa_contest_authorization",
        "regles_prepa",
        (
            "En deuxième année prépa, l’inscription aux concours nationaux est-elle automatique et qui fixe les conditions ?",
            "In the second preparatory year, is registration for the national entrance examinations automatic, and who sets the conditions?",
            "في السنة الثانية تحضيري، هل التسجيل في المناظرات الوطنية آلي، ومن يحدد شروطه؟",
        ),
        (
            "Non. Il faut satisfaire les conditions de niveau scientifique et d’assiduité fixées chaque année par le conseil de classe.",
            "No. Students must meet academic-level and attendance conditions set each year by the class council.",
            "لا. يجب استيفاء شروط المستوى العلمي والمواظبة التي يحددها مجلس القسم سنويًا.",
        ),
        [
            (
                "DOC014",
                1,
                "La participation des étudiants des deuxièmes années MP, PC et TECHNO aux concours nationaux d’entrée aux cycles de formation d’ingénieurs n’est pas automatique.",
            ),
            (
                "DOC014",
                1,
                "Ces conditions sont fixées chaque année par le conseil de classe.",
            ),
        ],
    )
    add(
        "prepa_attendance_warnings",
        "regles_prepa",
        (
            "D’après la page prépa, que se passe-t-il après trois avertissements pour des absences non justifiées ?",
            "According to the preparatory-cycle page, what happens after three warnings for unjustified absences?",
            "حسب صفحة المرحلة التحضيرية، ماذا يترتب على ثلاثة إنذارات بسبب غيابات غير مبررة؟",
        ),
        (
            "L’étudiant comparaît devant le conseil de discipline de l’école.",
            "The student appears before the school’s disciplinary council.",
            "يمثل الطالب أمام مجلس التأديب بالمدرسة.",
        ),
        [
            (
                "DOC014",
                1,
                "trois avertissements entraînent la comparution de l’intéressé devant le conseil de discipline de l’école.",
            )
        ],
    )

    negatives = [
        (
            "current_tuition_amount",
            "finances",
            (
                "Quel est le montant exact des frais annuels d’ESPRIM pour un étudiant tunisien en cycle ingénieur en 2026–2027 ?",
                "What is the exact annual tuition fee for a Tunisian engineering-cycle student at ESPRIM in 2026–2027?",
                "ما القيمة الدقيقة لمعلوم الدراسة السنوي لطالب تونسي بالمرحلة الهندسية في ESPRIM لسنة 2026–2027؟",
            ),
            [{"doc_id": "DOC004", "page": 1}],
            "Le règlement impose le paiement mais aucune grille financière 2026–2027 validée ne figure dans ce corpus. Les frais de mobilité ne sont pas les frais ESPRIM.",
        ),
        (
            "medical_absence_submission",
            "reglement",
            (
                "À quel bureau dois-je remettre un certificat médical pour justifier une absence à un cours, et sous combien de jours ?",
                "Which office should receive a medical certificate for a missed class, and within how many days?",
                "إلى أي مكتب أقدم شهادة طبية لتبرير الغياب عن درس، وخلال كم يوم؟",
            ),
            [{"doc_id": "DOC004", "page": 1}, {"doc_id": "DOC014", "page": 1}],
            "Les règles d’assiduité sont documentées, mais pas le bureau de dépôt et le délai de remise d’un certificat médical.",
        ),
        (
            "module_prerequisites",
            "plans_ingenieur",
            (
                "Quels prérequis dois-je avoir validés pour pouvoir suivre le module Deep learning du plan 4DS ?",
                "Which prerequisites must I have passed before taking the Deep learning module in the 4DS plan?",
                "ما المواد السابقة التي يجب أن أكون قد نجحت فيها قبل متابعة مادة Deep learning في مخطط 4DS؟",
            ),
            [{"doc_id": "DOC005", "page": 4}],
            "Le plan donne UE, modules, ECTS et heures, mais pas de condition formelle de prérequis. L’ordre des modules ne suffit pas à établir une obligation.",
        ),
        (
            "ieee_membership_fee",
            "clubs",
            (
                "Combien coûte l’adhésion au club IEEE d’ESPRIM pour l’année 2026–2027 ?",
                "How much does it cost to join ESPRIM’s IEEE club for 2026–2027?",
                "كم يبلغ معلوم الانخراط في نادي IEEE بـESPRIM لسنة 2026–2027؟",
            ),
            [{"doc_id": "DOC008", "page": 1}],
            "Le statut historique du club est documenté, mais aucun tarif d’adhésion actuel.",
        ),
        (
            "prepa_contest_numeric_threshold",
            "regles_prepa",
            (
                "Quelle moyenne chiffrée faut-il exactement pour être autorisé à s’inscrire au concours national après la prépa en 2026–2027 ?",
                "What exact numerical average is required for permission to register for the national entrance examination after preparatory studies in 2026–2027?",
                "ما المعدل العددي المطلوب تحديدًا للترخيص بالتسجيل في المناظرة الوطنية بعد المرحلة التحضيرية لسنة 2026–2027؟",
            ),
            [{"doc_id": "DOC014", "page": 1}],
            "La page renvoie aux conditions fixées annuellement par le conseil; elle ne fournit pas le seuil demandé. La moyenne de passage de 10/20 n’est pas automatiquement un critère d’accès au concours.",
        ),
        (
            "scidata_regular_meetings",
            "clubs",
            (
                "Quel jour et dans quelle salle le club Sci-Data se réunit-il chaque semaine cette année ?",
                "On which day and in which room does Sci-Data meet every week this academic year?",
                "في أي يوم وفي أي قاعة يجتمع نادي Sci-Data أسبوعيًا هذه السنة الجامعية؟",
            ),
            [{"doc_id": "DOC008", "page": 1}, {"doc_id": "DOC008", "page": 2}],
            "La liste et une activité ponctuelle sont présentes, mais aucun horaire hebdomadaire actuel. Ne pas transformer la date d’un atelier historique en rendez-vous récurrent.",
        ),
    ]
    for intent, topic, qs, related, reason in negatives:
        add(intent, topic, qs, None, [], related, reason)

    counters = Counter()
    for row in records:
        counters[row["language"]] += 1
        row["qid"] = f"CAND-{row['language'].upper()}-{counters[row['language']]:03}"
    assert len(records) == 90 and counters == {"fr": 30, "en": 30, "ar": 30}
    assert sum(not r["answerable"] for r in records) == 18
    assert len({r["intent_group"] for r in records}) == 30
    reserved = set(
        json.loads(
            (DATA / "evaluation/split_manifest.json").read_text(encoding="utf-8")
        )["test_reserved"]
    )
    assert all(set(r["source_doc_ids"]) <= reserved for r in records)
    for lang in ["fr", "en", "ar"]:
        assert sum(r["answerable"] for r in records if r["language"] == lang) == 24
    old = (
        readl(DATA / "evaluation/dev/questions_dev.jsonl")
        + readl(DATA / "evaluation/calibration/v2/calibration_a_revalider.jsonl")
        + readl(DATA / "training/train_synthetic_DRAFT.jsonl")
        + readl(DATA / "training/validation_synthetic_DRAFT.jsonl")
    )
    assert not {norm(r["question"]).casefold() for r in records} & {
        norm(r["question"]).casefold() for r in old
    }
    out = DATA / "evaluation/test/candidats_90_validation_humaine"
    jsonl(out / "questions_90_A_VALIDER.jsonl", records)
    csvout(out / "questions_90_A_VALIDER.csv", records)
    lines = [
        "# 90 questions à valider humainement",
        "",
        "30 questions par langue, dont 24 avec réponse et 6 refus proches. Ce lot contient 30 intentions traduites en trois langues, et non 90 intentions indépendantes. Origine assistée par IA ; aucune validation humaine n’est déclarée effectuée. Ce n’est pas le test humain final exigé par le cahier des charges.",
        "",
        "Les preuves et réponses sont proposées pour relecture. Le corpus doit être le snapshot review indiqué dans les données. Les questions sur les clubs portent explicitement sur la liste 2025–2026, sauf les refus proches portant sur une information actuelle absente.",
        "",
    ]
    for lang in ["fr", "en", "ar"]:
        lines += [
            "## " + {"fr": "Français", "en": "English", "ar": "العربية"}[lang],
            "",
        ]
        for r in records:
            if r["language"] != lang:
                continue
            lines += [
                f"### {r['qid']}",
                r["question"],
                "",
                "Réponse de référence : "
                + (
                    r["reference_answer"]
                    or "Sans réponse dans le corpus. Ne pas inventer la valeur ou la démarche demandée."
                ),
                "",
                "Sources : "
                + (
                    "; ".join(f"{g['doc_id']} — {g['page']}" for g in r["gold_pages"])
                    or "Aucune preuve positive. Pages liées : "
                    + str(r["related_pages"])
                ),
                "",
                "Validation humaine : en attente.",
                "",
            ]
    (out / "QUESTIONS_90_A_RELIRE.md").write_text("\n".join(lines), encoding="utf-8")
    dump(
        out / "controle_qualite.json",
        {
            "count": 90,
            "per_language": dict(counters),
            "answerable": 72,
            "unanswerable": 18,
            "unique_intents": 30,
            "paired_translations": True,
            "positive_literal_evidence_verified": True,
            "source_split_respected": True,
            "exact_question_overlap_with_dev_calibration_train": False,
            "human_review_completed": False,
            "origin": "ai_assisted",
            "final_human_test_replaced": False,
            "corpus_id": snapshot["review_corpus_id"],
            "warning": "Aucun contrôle automatique ne prouve l’absence d’une réponse dans tout le corpus. Les 18 refus, les traductions et la suffisance des preuves nécessitent une relecture humaine.",
        },
    )
    print(str(out))
    print(
        "90 candidates generated; 72 positive, 18 provisional refusals; 30 unique intents across FR/EN/AR; human review pending."
    )


if __name__ == "__main__":
    main()
