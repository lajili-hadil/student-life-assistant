# Premier lot de 40 questions avec réponses et preuves

40 questions originales choisies dans la banque de la PR #12 : **14 FR, 13 EN et 13 AR**, couvrant les formations, le préparatoire, les règles d’examen, les stages/PFE, les clubs et le téléphone de l’école. Les formulations d’origine sont conservées. Les réponses et annotations sont proposées par l’assistant ; la relecture humaine reste à faire.

Ouvrir **[RELECTURE_40.md](RELECTURE_40.md)** pour lire chaque question, réponse, preuve et édition documentaire. Utiliser **TABLEAU_RELECTURE_40.csv**, encodé UTF-8 avec séparateur point-virgule, pour noter avis humain, nom et date. **questions_40_A_RELIRE.jsonl** est le format destiné au code.

## Ce qui a été vérifié

- Les 40 questions ont une réponse proposée et une ou plusieurs citations retrouvées littéralement dans le corpus et les sources originales : **55 preuves, 9 documents**.
- Les SHA256 des originaux correspondent au registre et les emplacements sont renseignés. Les PDF utilisent leurs pages physiques. DOC014 est un **extrait textuel archivé du site**, dont l’emplacement 1 est un ordinal de snapshot, sans prétendre qu’il existe un PDF officiel.
- Les réponses couvrent les informations indiquées par les extraits, sans utiliser le champ Expected_information comme une réponse.
- Les 40 formulations et leurs langues sont identiques à la banque d’origine. Les fiches d’origine, l’annotation proposée et la provenance sont conservées séparément pour auditer les changements.
- Les jeux actifs DEV, test, calibration V1/V2, entraînement et corpus sont laissés inchangés. La R2 en cours avec Wiem et la banque de 1 200 ne sont pas remplacées.

La réponse est évaluée **par rapport aux éditions fournies**, dans le snapshot review `ESPRIM-review-d02ed655afad22b4`. Ce n’est pas la confirmation du site web en temps réel. Le règlement porte ©2018 et la liste des clubs concerne 2025-2026 ; ces versions restent explicites dans les fiches. La confirmation de l’école sur les sources, rapportée par Achref, ne constitue pas une validation humaine automatique des nouvelles réponses/traductions.

## À qui transmettre les questions

| Sous-lot | Nombre | Destinataire et usage après revue |
|---|---:|---|
| Sources DOC009–DOC012, prévues pour train | 12 | Hadil : candidats pour recherche/fine-tuning, **après** relecture et contrôle des intentions/traductions/négatifs |
| Sources DOC002/DOC003, réservées DEV/calibration | 12 | Wiem et Achref : lecture exploratoire ; ne pas entraîner dessus ni modifier silencieusement sa calibration figée |
| Sources DOC004/DOC008/DOC014, réservées au test | 16 | Achref, génération et application : revue documentaire exploratoire/FAQ ; **pas** de training ni de calibration, et pas d’ajout de ces questions au test final comme nouvelles questions indépendantes |

La colonne `recommended_route` des fichiers indique le cas de chaque question. **Les 40 ne sont pas tous un jeu de training.** `approved_for_training`, `approved_for_calibration` et `approved_for_final_test` sont tous à `false` ; `human_review_status=pending` concerne la validation complète des réponses/langues. La revue d’usage de Wiem est enregistrée séparément dans `usage_review`. Il faut approuver une révision explicite, pas changer les statuts en masse pour contourner le contrôle.

Les questions couvrent **29 groupes d’intention** après les deux regroupements conservateurs proposés par Wiem (SAMI : 3/17/30 ; cursus préparatoire : 5/19/32), contre 31 dans la première livraison. Les décisions originales restent dans `annotation_decisions_40.jsonl` et les groupes précédents sont conservés dans les annotations modifiées. Toute traduction ou paraphrase doit rester dans le même usage/split. Les 12 questions issues des sources train ne sont pas dispensées d’une relecture complète de leur réponse/langue.

## Revue reçue de Wiem le 5 décembre

Le CSV original est conservé sans changement dans `reviews/TABLEAU_RELECTURE_40_avis_Wiem.csv`, avec son SHA256 dans `usage_review_policy.json`. La date de revue inscrite par Wiem dans ce fichier est le **4 décembre 2026** ; elle est conservée telle quelle. Les 40 avis portent sur les **recoupements et restrictions d’usage**, pas sur une approbation finale des réponses ou du training. Les questions, réponses, preuves et routes du tableau reçu sont identiques à la livraison initiale.

- Les 12 candidates train ne recoupent aucun jeu de Wiem selon sa revue. `training_candidates_12_A_RELIRE.jsonl` les isole en **4 groupes de brochure de 3 questions** : GI (1/15/28), Méca (2/16/29), SAMI (3/17/30), Embarqué (4/18/31). Dans cet export, `intent_group` est volontairement le groupe de brochure utilisé par le loader M1 ; `semantic_intent_group` conserve le groupe de sens. Aucune partition train/validation nouvelle n’est encore attribuée.
- Dans les 12 questions DEV/calibration : **5 quasi-doublons** (11/24/25/37/38), **4 recoupements partiels** (9/10/23/36), **3 intentions nouvelles** (12/14/40). Toutes restent exploratoires : pas de training, pas de calibration, pas d’ajout au DEV actuel. Aucun label de calibration n’est modifié.
- Parmi les 16 questions de sources test, **8 et 20** recoupent CAND-009 et CAND-001 ; **13 et 27** incluent les réponses sur les statuts IEEE et MecaEsprim de CAND-021/022. Leurs références FR/EN/AR sont explicites dans les annotations. Les 16 restent exclues de training/calibration et ne sont pas ajoutées aux 90, même sans doublon.
- **Question 8 : applicabilité à confirmer.** La preuve de l’article 14 vient du règlement général alors que la question vise la prépa. Son statut de vérification de périmètre reste en attente ; aucune approbation globale n’est attribuée.

## Négatifs pour les 12 candidates

`usage_review_policy.json` définit une liste fermée DOC009/DOC010/DOC011/DOC012. Aucune source test (DOC004/DOC005/DOC008/DOC014/IMG), DEV/calibration, inconnue ou autre document n’est autorisé comme négatif dans cette préparation. Le document négatif doit aussi appartenir à la partition explicitement choisie et être distinct de la source positive. Les contrôles de faux négatifs par réponse/alias restent nécessaires, notamment pour IA/ML également présent dans DOC005.

Le helper `negative_source_allowed()` dans `scripts/membre4/pilot40_usage_review.py` vérifie cette restriction documentaire. **Le code d’entraînement M1 n’est pas modifié pour l’appeler automatiquement** : Hadil doit intégrer ce filtre ou appliquer la même politique avant tout mining. Aucun négatif ni entraînement n’a été lancé. Un résultat de revue « OK après relecture » ne change aucun `approved_for_*`.

## Relecture puis utilisation

1. Le relecteur vérifie le sens complet de la question et de la réponse, la langue, la citation et son emplacement, puis renseigne **avis_reponse_humain / relecteur_reponse / date_relecture_reponse** du CSV. Les colonnes avis_humain/relecteur/date_relecture/portee_avis affichent déjà la revue d’usage de Wiem.
2. Achref et le responsable du module contrôlent l’usage proposé et les recoupements avec les jeux existants. Corriger ou rejeter une annotation si nécessaire.
3. Exporter un sous-lot approuvé distinct avec nom du relecteur et date ; ne pas charger automatiquement les 40 dans un entraînement ou un évaluateur.

Les réponses toutes positives servent ici à un premier travail d’annotation documentée. Le lot ne mesure pas le refus, n’est pas un benchmark représentatif ou une évaluation finale, et ne sert pas à déterminer le seuil de Wiem.

## Traçabilité et reproduction

`parent_questions_40.jsonl` conserve les enregistrements de la banque sélectionnés ; `annotation_decisions_40.jsonl` porte les réponses et preuves choisies ; `parent_bank.json` indique la version et la PR d’origine. `AUDIT_40.json` enregistre les comptes, contrôles, éditions et empreintes des fichiers actifs à préserver.

Depuis la racine du dépôt, avec les dépendances M4 existantes :

```bash
python scripts/membre4/annotate_pilot40.py
```

Le script revalide les 55 citations dans les sources, les SHA256, les 40 questions, la revue Wiem, les groupes, les garde-fous documentaires, la projection CSV et les statuts, et reconstruit uniquement ce lot. Il s’arrête si les colonnes de nouvelle relecture de réponse ont été remplies : archiver et intégrer ce retour avant toute régénération pour ne pas le perdre. Les sources sont déjà versionnées dans `data/raw/` ; le pack de passation les inclut aussi à leurs chemins de dépôt. Aucun modèle n’est entraîné et aucun résultat final n’est revendiqué.
