# Démonstration du module de génération (membre 3)

Exemples produits par le pipeline complet : recherche dense bge-m3 sur le corpus
`review`, puis génération par Qwen2.5-7B-Instruct quantifié en 4 bits NF4 avec le
prompt v2. Les sorties brutes sont dans `docs/results/demo_membre3.json`.
Les réponses sont abrégées à deux lignes au plus ; les sources sont données sous la
forme document et page.

La première requête (62,7 s) est nettement plus lente que les suivantes
(5,8 à 8,2 s) : une requête de préchauffage est à prévoir avant la démonstration.

## Français

| Question | Réponse | Sources | Latence |
|---|---|---|---|
| Quels documents présenter à l’entreprise pour demander un stage ? | Les étudiants doivent présenter la Demande de Stage et la Fiche d’Accord de Stage à l’entreprise d’accueil [p1]. | DOC002 p. 3 | 62,7 s |
| Quels documents remettre à l’administration après le stage ? | L'étudiant doit remettre à l’administration de l’ESPRIM une Attestation de stage, un journal et un rapport de stage [p3]. | DOC004 p. 3 | 7,6 s |

## English

| Question | Réponse | Sources | Latence |
|---|---|---|---|
| What must I submit to the administration after the internship? | At the end of the internship, the student must submit a certificate of internship, a diary and an internship report… | DOC002 p. 3 | 7,4 s |
| When should the PFE assignment document be returned to the company? | The PFE assignment document should be returned to the company before the start of the internship. | DOC003 p. 1 | 5,8 s |

## العربية

| Question | Réponse | Sources | Latence |
|---|---|---|---|
| متى يجب تسليم وثيقة التعيين إلى المؤسسة؟ | يجب تسليم وثيقة التعيين إلى المؤسسة قبل بداية فترة التدريب. | DOC002 p. 3, DOC003 p. 1 | 6,4 s |
| انتهيت من التربص الصيفي، فما الوثائق التي يجب أن أسلمها إلى إدارة المدرسة؟ | عند انتهاء التربص الصيفي، يجب أن تسلم لإدارة المدرسة attestat من التربص، دفتر الورديات، ورقة التقرير… | DOC002 p. 3 | 8,2 s |

## Refus

Lorsque les passages ne contiennent pas l'information demandée, l'assistant refuse
avec le message standard de la langue de la question, sans citer de source.

| Langue | Question | Réponse | Latence |
|---|---|---|---|
| fr | Combien de jours faut-il pour obtenir la lettre d’affectation ? | Je n'ai pas trouvé cette information dans les documents officiels. Contactez le service de scolarité. | 6,1 s |
| en | Are electronic signatures accepted on the summer internship agreement? | I could not find this information in the official documents. Please contact the registrar's office. | 6,8 s |
| ar | كم تبلغ رسوم التسجيل الحالية؟ | لم أجد هذه المعلومة في الوثائق الرسمية. يرجى الاتصال بمصلحة الشؤون الطلابية. | 5,8 s |

## Question de suivi

La question de suivi ne nomme pas le document ; elle est interprétée à partir de
l'historique de la conversation.

Historique :

- **Utilisateur** : Qui remplit et signe la fiche d’accord côté entreprise ?
- **Assistant** : Le responsable ou l’encadreur de l’entreprise remplit et signe la fiche d’accord.

Question de suivi : **Et après signature, je la présente à qui ?**

| Réponse | Sources | Latence |
|---|---|---|
| Après signature, la fiche d’accord doit être présentée à l’ESPRIM. | DOC002 p. 3, DOC003 p. 1, DOC002 p. 2 | 6,1 s |

## Scénario de démo (3 minutes)

1. Avant la séance, lancer une requête de préchauffage pour charger le modèle (première requête > 60 s).
2. FR : « Quels documents présenter à l’entreprise pour demander un stage ? » ; montrer la réponse et la citation DOC002 p. 3.
3. EN : « When should the PFE assignment document be returned to the company? » ; souligner la réponse en anglais à partir de passages en français.
4. AR : « متى يجب تسليم وثيقة التعيين إلى المؤسسة؟ » ; montrer la réponse en arabe et ses deux sources.
5. Refus : « Combien de jours faut-il pour obtenir la lettre d’affectation ? » ; l'assistant refuse au lieu d'inventer un délai.
6. Suivi : après « Qui remplit et signe la fiche d’accord côté entreprise ? », demander « Et après signature, je la présente à qui ? » ; la réponse tient compte de l'historique.
