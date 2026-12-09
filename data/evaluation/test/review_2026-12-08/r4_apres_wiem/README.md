# R4 — revue refus/recoupements de Wiem

Les deux CSV originaux de Wiem sont archivés dans `../reviews/REVUE_90_R2_Wiem_original.csv` et `REVUE_90_R3_Wiem_original.csv`. Chacun est vérifié par rapport à sa révision : questions, langues, réponses, labels, gold, preuves, et sémantique des pages quand elle figure dans le tableau. Ils portent 87 décisions approved et 3 correction_required, dans le périmètre M2 seulement. Les empreintes et la liste des 87 qid inchangés sont consignées dans BILAN_REVUE_WIEM.json.

## Une intention remplacée, trois formulations

025 reprenait l'intention de DEV024 (frais). Elle est remplacée par la demande des dates exactes de la session de rattrapage 2026–2027, en FR/EN/AR. Les qid sont conservés pour le suivi des échanges, mais intent_group et dataset_revision changent. CHANGEMENTS_R3_R4.json conserve l'ancienne et la nouvelle intention et chaque formulation. Ne pas confondre les avis sur un même qid dans deux révisions.

La réponse proposée reste un refus : le règlement évoque la fin de l'année universitaire et la page prépa un calendrier fixé par l'administration. Ce ne sont pas les dates exactes demandées. Aucun gold ni evidence positif n'est ajouté aux refus. Les pages proches DOC004 p.1 et DOC014 repère web 1 sont données comme contexte, pas comme preuve d'une date. RECHERCHE_025_A_CONFIRMER.json aide à examiner les pages correspondantes du corpus review ; ce contrôle par termes ne vaut pas validation humaine d'absence.

Wiem a proposé ce type de remplacement, mais n'a pas encore approuvé les nouvelles formulations trilingues ni leur indépendance. Les trois lignes de CONFIRMATION_025_R4_A_COMPLETER.csv sont donc vides pour décision/relecteur/date/commentaire. Seules ces trois confirmations M2 restent attendues. Pour les 87 autres, les avis M2 sont conservés sans changer le contenu évalué. Les trois autorisations d'usage et human_review_status restent inchangés : aucune validation finale automatique.

## Lecture par intention et contexte partagé

REPORTING_INTENTIONS.json décrit les 30 groupes, chacun avec trois langues, et les paires contexte-réponse/refus 016/027, 021/028, 023/029, 024/026. Leur proximité documentaire est voulue. Une page peut donner le semestre d'un module sans ses prérequis, le statut d'un club sans sa cotisation, les conditions générales d'un concours sans seuil chiffré, ou une sanction d'absence sans procédure médicale. Le système doit refuser le détail absent, éventuellement avec le contexte documenté, sans inventer.

Après livraison d'un test approuvé, présenter les résultats par langue ET intention, avec les effectifs et les paires de contexte. Les métriques de recherche concernent seulement les positives ; les refus se lisent séparément. Ne pas déduire l'indépendance des 90 formulations, qui représentent 30 intentions. Les 18 refus restent dans le plan, dont 15 confirmés côté absence par Wiem et 3 remplacés en attente.

La remarque de Wiem sur « cette année » pour 030 est conservée dans son CSV. Lors de la revue globale, lire cette formulation dans le contexte de la période universitaire demandée et distinguer la liste clubs 2025–2026 des réunions actuelles. Cette R4 ne modifie pas 030 ni les 87 lignes acceptées dans son périmètre.

## Ce qui reste ouvert

- Wiem : confirmer les trois formulations 025 R4 et leur absence/recoupement sur le corpus figé.
- Achref et relecteur indépendant : traductions et accord global, y compris les formulations contextuelles.
- Superviseur : décision sur l'origine assistée par IA face au contrat human-origin actuel.

La revue M1 close de Hadil sur les 72 positives R3 est conservée et ces positives ne changent pas dans R4. Ni cette revue ni celle de Wiem ne remplace une autorisation globale de publier le test. questions_test.jsonl, corpus, DEV, calibration et train restent inchangés. Aucun modèle ni seuil n'a été lancé/réglé sur les candidats par ce script ; Wiem indique également ne pas les avoir utilisés pour ses réglages.

Reproduction : `python -m scripts.membre4.apply_wiem_test_review`. Les CSV reçus et la R3 sont seulement lus ; un tableau R4 annoté bloque la régénération. Pour relire les 90 avec les preuves, utiliser QUESTIONS_REPONSES_PREUVES_R4.md.
