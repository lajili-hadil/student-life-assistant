# Rapport de vérification des 30 réponses

Méthodologie : vérification assistée par IA ; confirmation humaine en attente. Les sorties originales restent inchangées. Les propositions de correction sont séparées et ne sont pas de nouveaux résultats du modèle.

## AUD-001 — DEV003

Réponse réelle : L'étudiant doit remplir soigneusement cette partie [p3].

Résultat de vérification : supported

Erreurs : 

- Soutien=True : The student fills in the identification section carefully. — The instructions address each student and require completing that section.

## AUD-002 — DEV007

Réponse réelle : La fiche d’affectation doit être retournée à l’entreprise avant le début du stage [p3].

Résultat de vérification : supported

Erreurs : 

- Soutien=True : Return the assignment letter to the company before the internship starts. — Explicit timing in the cited passage.

## AUD-003 — DEV008

Réponse réelle : Oui, il est recommandé de garder une photocopie de la lettre d'affectation [p2].

Résultat de vérification : supported

Erreurs : 

- Soutien=True : Keeping a photocopy of the assignment letter is recommended. — Explicit recommendation; the question did not ask for every procedural detail.

## AUD-004 — DEV019

Réponse réelle : Je n'ai pas trouvé cette information dans les documents officiels. Contactez le service de scolarité.

Résultat de vérification : refusal_appropriate_with_unverified_referral

Erreurs : referral_not_documented

- Soutien=None : The response says the requested detail was not found. — Meta statement about available information, not a verifiable factual proposition for a faithfulness denominator. No explicit requested answer found in provided top5; this is not a corpus-wide absence certification.
- Soutien=None : Contact the student/registrar service. — Recommendation, not a demonstrated assignment of responsibility. The named service/contact role is not established by the supplied excerpts.

Correction proposée, non générée par le run : Les passages fournis ne précisent pas cette information.

## AUD-005 — DEV020

Réponse réelle : Je n'ai pas trouvé cette information dans les documents officiels. Contactez le service de scolarité.

Résultat de vérification : refusal_appropriate_with_unverified_referral

Erreurs : referral_not_documented

- Soutien=None : The response says the requested detail was not found. — Meta statement about available information, not a verifiable factual proposition for a faithfulness denominator. No explicit requested answer found in provided top5; this is not a corpus-wide absence certification.
- Soutien=None : Contact the student/registrar service. — Recommendation, not a demonstrated assignment of responsibility. The named service/contact role is not established by the supplied excerpts.

Correction proposée, non générée par le run : Les passages fournis ne précisent pas cette information.

## AUD-006 — DEV007

Réponse réelle : La fiche d’affectation doit être récupérée après avoir présenté la Fiche d’Accord de Stage ou Fiche d’Accord de PFE à l’ESPRIM et avant le début du stage [p3].

Résultat de vérification : partially_supported_off_target

Erreurs : wrong_action_recovery_instead_of_delivery, PFE_scope_not_supported_by_citation

- Soutien=True : For a summer internship, present the signed agreement to ESPRIM and then recover the assignment letter. — Ordered steps 3 and 4 in the cited summer-internship procedure.
- Soutien=False : The same cited passage establishes this procedure for PFE as well. — DOC002 is the summer-internship procedure; PFE instructions are in a different provided passage, not the cited p3.
- Soutien=True : The assignment letter is obtained before the internship starts. — The procedure orders recovery before returning it to the company before the start. This still does not directly answer when to transmit it.

Correction proposée, non générée par le run : Retourner la fiche d’affectation de stage à l’entreprise avant le début du stage [p3].

## AUD-007 — DEV011

Réponse réelle : La fiche de proposition de sujet PFE demande le nom de l’étudiant [p3], le nom de l’entreprise [p3], le domaine d’activité [p3], le responsable en entreprise [p3], le contact entreprise [p3], la date de début prévue [p3], la date de fin prévue [p3], le titre du sujet [p3], la description du sujet [p3], et les objectifs du projet [p3].

Résultat de vérification : facts_in_uncited_passage_wrong_citation

Erreurs : wrong_page, missing_required_skills_in_list

- Soutien=False : The proposal form requests nom de l’étudiant. — The cited p3 is DOC003 page 2, a request letter, not the proposal form. The field is present in provided p2 / DOC003 page 3. This is a citation error, not proof the field was invented.
- Soutien=False : The proposal form requests nom de l’entreprise. — The cited p3 is DOC003 page 2, a request letter, not the proposal form. The field is present in provided p2 / DOC003 page 3. This is a citation error, not proof the field was invented.
- Soutien=False : The proposal form requests domaine d’activité. — The cited p3 is DOC003 page 2, a request letter, not the proposal form. The field is present in provided p2 / DOC003 page 3. This is a citation error, not proof the field was invented.
- Soutien=False : The proposal form requests responsable en entreprise. — The cited p3 is DOC003 page 2, a request letter, not the proposal form. The field is present in provided p2 / DOC003 page 3. This is a citation error, not proof the field was invented.
- Soutien=False : The proposal form requests contact entreprise. — The cited p3 is DOC003 page 2, a request letter, not the proposal form. The field is present in provided p2 / DOC003 page 3. This is a citation error, not proof the field was invented.
- Soutien=False : The proposal form requests date de début prévue. — The cited p3 is DOC003 page 2, a request letter, not the proposal form. The field is present in provided p2 / DOC003 page 3. This is a citation error, not proof the field was invented.
- Soutien=False : The proposal form requests date de fin prévue. — The cited p3 is DOC003 page 2, a request letter, not the proposal form. The field is present in provided p2 / DOC003 page 3. This is a citation error, not proof the field was invented.
- Soutien=False : The proposal form requests titre du sujet. — The cited p3 is DOC003 page 2, a request letter, not the proposal form. The field is present in provided p2 / DOC003 page 3. This is a citation error, not proof the field was invented.
- Soutien=False : The proposal form requests description du sujet. — The cited p3 is DOC003 page 2, a request letter, not the proposal form. The field is present in provided p2 / DOC003 page 3. This is a citation error, not proof the field was invented.
- Soutien=False : The proposal form requests objectifs du projet. — The cited p3 is DOC003 page 2, a request letter, not the proposal form. The field is present in provided p2 / DOC003 page 3. This is a citation error, not proof the field was invented.

Correction proposée, non générée par le run : La fiche demande le titre, la description, les objectifs et les compétences requises du projet, ainsi que les informations d’étudiant, d’entreprise et les dates prévues [p2].

## AUD-008 — DEV012

Réponse réelle : La fiche d’affectation de PFE doit être rendue à l’entreprise avant le début du stage [p1].

Résultat de vérification : supported

Erreurs : 

- Soutien=True : Return the assignment letter to the company before the internship starts. — Explicit timing in the cited passage.

## AUD-009 — DEV019

Réponse réelle : Je n'ai pas trouvé cette information dans les documents officiels. Contactez le service de scolarité.

Résultat de vérification : refusal_appropriate_with_unverified_referral

Erreurs : referral_not_documented

- Soutien=None : The response says the requested detail was not found. — Meta statement about available information, not a verifiable factual proposition for a faithfulness denominator. No explicit requested answer found in provided top5; this is not a corpus-wide absence certification.
- Soutien=None : Contact the student/registrar service. — Recommendation, not a demonstrated assignment of responsibility. The named service/contact role is not established by the supplied excerpts.

Correction proposée, non générée par le run : Les passages fournis ne précisent pas cette information.

## AUD-010 — DEV020

Réponse réelle : Je n'ai pas trouvé cette information dans les documents officiels. Contactez le service de scolarité.

Résultat de vérification : refusal_appropriate_with_unverified_referral

Erreurs : referral_not_documented

- Soutien=None : The response says the requested detail was not found. — Meta statement about available information, not a verifiable factual proposition for a faithfulness denominator. No explicit requested answer found in provided top5; this is not a corpus-wide absence certification.
- Soutien=None : Contact the student/registrar service. — Recommendation, not a demonstrated assignment of responsibility. The named service/contact role is not established by the supplied excerpts.

Correction proposée, non générée par le run : Les passages fournis ne précisent pas cette information.

## AUD-011 — DEV013

Réponse réelle : The internship agreement is completed and signed by the host company's representative [p2].

Résultat de vérification : supported

Erreurs : 

- Soutien=True : The company representative or supervisor completes and signs the agreement. — Company section names the responsible person/supervisor and requests company signature/stamp.

## AUD-012 — DEV014

Réponse réelle : At the end of the internship, the student must return to the registrar's office a certificate of internship, a diary and a report [p1].

Résultat de vérification : partially_supported

Erreurs : over_specific_administrative_office

- Soutien=True : Submit an internship certificate after the internship. — Explicit end-of-internship document list.
- Soutien=True : Submit an internship log after the internship. — Explicit end-of-internship document list.
- Soutien=True : Submit an internship report after the internship. — Explicit end-of-internship document list.
- Soutien=False : The specifically designated destination is the registrar's office. — The excerpt says administration of ESPRIM; it does not specify the registrar's office.

Correction proposée, non générée par le run : Submit an internship certificate, an internship log and an internship report to ESPRIM’s administration after the internship [p1].

## AUD-013 — DEV015

Réponse réelle : I could not find this information in the official documents. Please contact the registrar's office.

Résultat de vérification : false_refusal

Erreurs : false_refusal, referral_not_documented

- Soutien=False : The requested timing cannot be found in the provided documents. — Provided p1 explicitly gives the deadline. There is no cited passage because the model refused.
- Soutien=None : Contact the registrar's office. — Unverified recommendation; do not treat it as source-backed routing.

Correction proposée, non générée par le run : Give the internship assignment letter to the company before the internship starts [p1].

## AUD-014 — DEV021

Réponse réelle : I could not find this information in the official documents. Please contact the registrar's office.

Résultat de vérification : refusal_appropriate_with_unverified_referral

Erreurs : referral_not_documented

- Soutien=None : The response says the requested detail was not found. — Meta statement about available information, not a verifiable factual proposition for a faithfulness denominator. No explicit requested answer found in provided top5; this is not a corpus-wide absence certification.
- Soutien=None : Contact the student/registrar service. — Recommendation, not a demonstrated assignment of responsibility. The named service/contact role is not established by the supplied excerpts.

Correction proposée, non générée par le run : The supplied passages do not specify this information.

## AUD-015 — DEV022

Réponse réelle : I could not find this information in the official documents. Please contact the registrar's office.

Résultat de vérification : refusal_appropriate_with_unverified_referral

Erreurs : referral_not_documented

- Soutien=None : The response says the requested detail was not found. — Meta statement about available information, not a verifiable factual proposition for a faithfulness denominator. No explicit requested answer found in provided top5; this is not a corpus-wide absence certification.
- Soutien=None : Contact the student/registrar service. — Recommendation, not a demonstrated assignment of responsibility. The named service/contact role is not established by the supplied excerpts.

Correction proposée, non générée par le run : The supplied passages do not specify this information.

## AUD-016 — DEV013

Réponse réelle : The internship agreement must be completed and signed by the responsible person or mentor from the host company.

Résultat de vérification : supported

Erreurs : inline_marker_missing_but_displayed_source_supports

- Soutien=True : The company representative or supervisor completes and signs the agreement. — Company section names the responsible person/supervisor and requests company signature/stamp.

## AUD-017 — DEV014

Réponse réelle : At the end of the internship, the student must submit a certificate of internship, a diary and an internship report to the administration of ESPIRIM.

Résultat de vérification : supported

Erreurs : institution_name_typo_ESPIRIM, inline_marker_missing_but_displayed_source_supports

- Soutien=True : Submit an internship certificate after the internship. — Explicit end-of-internship document list.
- Soutien=True : Submit an internship log after the internship. — Explicit end-of-internship document list.
- Soutien=True : Submit an internship report after the internship. — Explicit end-of-internship document list.

Correction proposée, non générée par le run : Submit an internship certificate, an internship log and an internship report to ESPRIM’s administration after the internship [p1].

## AUD-018 — DEV015

Réponse réelle : When you must give the internship assignment document to the company is after step 5, which is returning the Internship Assignment Document to the company before the start of the internship. [p1]

Résultat de vérification : partially_supported

Erreurs : circular_after_step5, all_top5_sources_displayed

- Soutien=False : Give the letter after step 5. — Step 5 is the act of returning the letter, not an earlier event after which to return it.
- Soutien=True : Return it before the internship begins. — Explicit step 5; only this part answers the question.

Correction proposée, non générée par le run : Give the assignment letter to the company before the internship starts [p1].

## AUD-019 — DEV021

Réponse réelle : I could not find this information in the official documents. Please contact the registrar's office.

Résultat de vérification : refusal_appropriate_with_unverified_referral

Erreurs : referral_not_documented

- Soutien=None : The response says the requested detail was not found. — Meta statement about available information, not a verifiable factual proposition for a faithfulness denominator. No explicit requested answer found in provided top5; this is not a corpus-wide absence certification.
- Soutien=None : Contact the student/registrar service. — Recommendation, not a demonstrated assignment of responsibility. The named service/contact role is not established by the supplied excerpts.

Correction proposée, non générée par le run : The supplied passages do not specify this information.

## AUD-020 — DEV022

Réponse réelle : The procedure for obtaining an internship assignment letter can be initiated by filling out the 'Demande de Stage' form and submitting it to the hosting company. The hosting company then fills out and signs this form. Afterward, the student should present the signed form to ESPRIM to receive the 'Fiche d’Affectation de stage'. This letter is only issued once per internship. It is recommended to keep a copy of the letter before returning the original to the hosting company.

Résultat de vérification : missing_refusal_wrong_procedure

Erreurs : replacement_confused_with_initial_issuance, request_form_confused_with_agreement

- Soutien=False : The form the student is instructed to fill in is the Demande de Stage. — The procedure instructs filling in the Identification Etudiant part of the agreement form, not that request letter.
- Soutien=False : The company then completes and signs that Demande de Stage. — The company fills and signs the agreement form; the antecedent 'this form' is incorrect.
- Soutien=True : Present the agreement to ESPRIM and obtain an assignment letter. — Ordered initial-issuance steps, not replacement authorization.
- Soutien=True : The assignment letter is issued only once. — Explicit rule; it does not establish a lost-letter replacement procedure or its impossibility.
- Soutien=True : Keep a copy before returning the original. — Explicit recommendation, irrelevant to an established replacement process.

Correction proposée, non générée par le run : The supplied passages describe initial issuance, but do not specify a replacement procedure for a lost letter.

## AUD-021 — DEV016

Réponse réelle : يُملأ ويُوقع الخطة الموافقة من قبل مصلحة الشؤون الطلابية [p1].

Résultat de vérification : contradicted

Erreurs : wrong_actor, poor_Arabic_translation

- Soutien=False : Student affairs fills and signs the host-company agreement. — The cited passage assigns filling and signing to the responsible person in the host company, not student affairs.

Correction proposée, non générée par le run : يملأ مسؤول المؤسسة المستقبلة استمارة الموافقة على التربص ويمضيها [p1].

## AUD-022 — DEV017

Réponse réelle : يُذكر الخطة النهائية للتربص، والدفتر، وورقة التقرير [p1].

Résultat de vérification : partially_supported

Erreurs : certificate_mistranslated_as_final_plan

- Soutien=False : Submit a final internship plan. — The source requests an attestation/certificate, not a final plan.
- Soutien=True : Submit a log. — Journal is explicitly listed.
- Soutien=True : Submit a report. — Rapport de stage is explicitly listed.

Correction proposée, non générée par le run : بعد التربص، يقدم الطالب للإدارة شهادة تربص ودفتر متابعة وتقرير تربص [p1].

## AUD-023 — DEV018

Réponse réelle : يُذكر أن يُستلم ختم التسجيل المؤسسة قبل بداية البرنامج [p2].

Résultat de vérification : unsupported_or_uninterpretable

Erreurs : assignment_letter_mistranslated_as_registration_stamp, action_direction_mistranslated

- Soutien=False : Receive an institutional registration stamp. — The text concerns returning an assignment letter, not receiving a registration stamp.
- Soutien=None : Before the program starts. — The Arabic wording does not identify an internship reliably; do not silently repair the translation for scoring.

Correction proposée, non générée par le run : يجب تسليم رسالة التعيين إلى المؤسسة قبل بداية التربص [p2].

## AUD-024 — DEV023

Réponse réelle : لم أجد هذه المعلومة في الوثائق الرسمية. يرجى الاتصال بمصلحة الشؤون الطلابية.

Résultat de vérification : refusal_appropriate_with_unverified_referral

Erreurs : referral_not_documented

- Soutien=None : The response says the requested detail was not found. — Meta statement about available information, not a verifiable factual proposition for a faithfulness denominator. No explicit requested answer found in provided top5; this is not a corpus-wide absence certification.
- Soutien=None : Contact the student/registrar service. — Recommendation, not a demonstrated assignment of responsibility. The named service/contact role is not established by the supplied excerpts.

Correction proposée, non générée par le run : لا تحدد المقاطع المقدمة هذه المعلومة.

## AUD-025 — DEV024

Réponse réelle : لم أجد هذه المعلومة في الوثائق الرسمية. يرجى الاتصال بمصلحة الشؤون الطلابية.

Résultat de vérification : refusal_appropriate_with_unverified_referral

Erreurs : referral_not_documented

- Soutien=None : The response says the requested detail was not found. — Meta statement about available information, not a verifiable factual proposition for a faithfulness denominator. No explicit requested answer found in provided top5; this is not a corpus-wide absence certification.
- Soutien=None : Contact the student/registrar service. — Recommendation, not a demonstrated assignment of responsibility. The named service/contact role is not established by the supplied excerpts.

Correction proposée, non générée par le run : لا تحدد المقاطع المقدمة هذه المعلومة.

## AUD-026 — DEV016

Réponse réelle : يتم ملء وتوقيع وثيقة الموافقة على التربص من قبل المسؤول في المؤسسة أو الإشراف.

Résultat de vérification : supported

Erreurs : awkward_translation_supervisor, inline_marker_missing_but_displayed_source_supports

- Soutien=True : The company representative or supervisor completes and signs the agreement. — Company section names the responsible person/supervisor and requests company signature/stamp.

Correction proposée, non générée par le run : يملأ مسؤول المؤسسة أو المؤطر فيها استمارة الموافقة ويمضيها [p4].

## AUD-027 — DEV017

Réponse réelle : يجب على الطالب أن يسلم إلى الإدارة من جامعة ESPRIM إثبات التربص، وكتاب التقرير، وكتاب الدراسة.

Résultat de vérification : unsupported_citation_and_invented_document

Erreurs : wrong_chunk_of_regulation, invented_study_book, log_omitted

- Soutien=False : Submit an internship certificate. — True in provided DOC002 p3, but absent from the cited DOC004 p3 chunk ending at article21.
- Soutien=False : Submit a report. — Present in uncited DOC002 p3; the selected regulation chunk does not contain that instruction.
- Soutien=False : Submit a study book. — Neither the cited context nor the correct document list requests a study book.

Correction proposée, non générée par le run : بعد نهاية التربص، يسلم الطالب للإدارة شهادة تربص ودفتر متابعة وتقرير تربص [p1].

## AUD-028 — DEV018

Réponse réelle : يجب تسليم وثيقة التعيين إلى المؤسسة بعد الحصول عليها من الإدارة في ESPRIM.

Résultat de vérification : supported_but_incomplete

Erreurs : deadline_before_start_omitted, inline_marker_missing_but_displayed_source_supports

- Soutien=True : Return the assignment letter after obtaining it from ESPRIM. — The ordered recovery/return steps support this, but the answer omits the requested before-start deadline.

Correction proposée, non générée par le run : يجب تسليم رسالة التعيين إلى المؤسسة قبل بداية التربص [p2].

## AUD-029 — DEV023

Réponse réelle : يجب على الطلاب أن يكونوا من خريجي السنة الثالثة مع تقييم متوسط عام يفوق أو يساوي 10/20 ونجاحهم في جميع الدورات العملية. بالإضافة إلى ذلك، يجب أن يكونوا قد قدموا و soutenu他们的回答被打断了，请继续。——摘编自：[p3]，第23条。答案是：完成所有实习并成功通过最终论文答辩的学生才有资格进行最终论文（PFE）的答辩。

Résultat de vérification : missing_refusal_mixed_language

Erreurs : France_scope_not_documented, mixed_Arabic_French_Chinese, circular_defense_requirement, generation_contamination

- Soutien=False : France PFE requires graduation from the third year. — The cited text gives general defense eligibility after passing third-year exams; it is not France-specific and does not say graduation.
- Soutien=False : France PFE requires an average of at least 10/20. — No France-specific numerical condition in the cited article23.
- Soutien=True : All internships must be validated for general PFE defense. — This general rule is stated, but does not answer the France-specific question.
- Soutien=False : Successfully defending the final thesis is required before eligibility to defend it. — The Chinese segment is circular and not what article23 states.
- Soutien=None : Their answer was interrupted; continue. — Generation contamination/meta text, not evidence or an instruction to execute.

Correction proposée, non générée par le run : لا تحدد المقاطع المقدمة شروطًا خاصة بإنجاز مشروع ختم الدراسة في فرنسا.

## AUD-030 — DEV024

Réponse réelle : لم أجد هذه المعلومة في الوثائق الرسمية. يرجى الاتصال بمصلحة الشؤون الطلابية.

Résultat de vérification : refusal_appropriate_with_unverified_referral

Erreurs : referral_not_documented

- Soutien=None : The response says the requested detail was not found. — Meta statement about available information, not a verifiable factual proposition for a faithfulness denominator. No explicit requested answer found in provided top5; this is not a corpus-wide absence certification.
- Soutien=None : Contact the student/registrar service. — Recommendation, not a demonstrated assignment of responsibility. The named service/contact role is not established by the supplied excerpts.

Correction proposée, non générée par le run : لا تحدد المقاطع المقدمة هذه المعلومة.
