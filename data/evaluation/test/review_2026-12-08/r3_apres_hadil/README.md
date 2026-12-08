# R3 — corrections après revue M1 de Hadil

Mise à jour : Hadil a confirmé les 15 lignes de la R3 au commit `6b7a7c5`, dans son périmètre M1 uniquement. Son CSV original est conservé dans `../reviews/REVUE_90_R3_Hadil_original.csv`. Le bilan courant est `REVUE_M1_TERMINEE.json` : 15 confirmations R3 et 57 avis positifs R2 sur contenu inchangé, soit les 72 positives couvertes côté M1. Les 18 refus ne sont pas approuvés pour absence de réponse par cette revue. Les sections ci-dessous décrivent la préparation et les demandes historiques ; la confirmation M1 est maintenant acquise. Les traductions, les recoupements/refus Wiem et la décision de provenance restent ouverts. Les fichiers candidats et les statuts globaux n'ont pas été modifiés pour consigner cet accord.

Cette révision est distincte de la R2. Le CSV original de Hadil est conservé octet pour octet dans `../reviews/REVUE_90_Hadil_original.csv`, lié par SHA256. Il comporte 60 avis approved dans son périmètre M1, 12 correction_required et 18 refus laissés à vérifier par le membre 2. Ces avis ne deviennent pas une approbation globale ni une revue des traductions. Les modifications R3 ne sont pas déclarées relues par Hadil.

## Corrections et confirmations attendues

- 001 FR/EN/AR : la citation comprend désormais le volume horaire semestriel et l'unité d'enseignement. Les retours à la ligne et le défaut d'extraction « d e » restent fidèles à la source.
- 006 FR/EN/AR : question autonome sur une moyenne générale inférieure à 10/20 ; `gold_pages_semantics=all_required`. Condition en DOC004 p.1, seuil en p.2. Il faut les deux pages pour établir la preuve. Les trois traductions restent à confirmer humainement.
- 011 FR/EN/AR : ajout de « L’étudiant ne doit pas : » avant l'élément qui interdit la sortie avant 30 minutes.
- 019/020 FR/EN/AR : formulation conservée après vérification sur le composant public du site officiel. La page `/formation/cycle-preparatoire` charge le module React 13.d156c09d. Le module 154/variable N.a (physique2) est rendu sous MP, 2e année ; le module 155/variable h.a (chimie1) sous PC, 1re année. Les extraits, URL et SHA256 du composant sauvegardé sont dans `CONFIRMATION_CONTEXTE_WEB.json`. Cette vérification corrobore le contexte, sans modifier le corpus ni ajouter une nouvelle page gold. La confirmation de Hadil reste attendue.

Quinze lignes sont à reconfirmer (001/006/011/019/020 en trois langues), dont neuf modifiées dans la question ou la preuve et six corroborées par le contexte web. Les champs de provenance et les avis originaux ne sont pas remplacés par une approbation automatisée. Toutes les lignes restent pending pour le test final, origin=ai_assisted, et les trois autorisations d'usage restent false. Aucune inférence ou modification de paramètres n'a été faite.

## Mesures et Excel

Pour 006, un Hit@k ou une MRR positive signifie seulement qu'au moins une page gold est retrouvée. Ce n'est pas une preuve complète. Recall@k=1 exige les deux pages, conformément au champ all_required. Ne pas présenter un Hit seul comme réussite sémantique de cette intention. La définition historique de l'évaluateur n'a pas été modifiée dans cette révision.

Les citations Excel `B4=...` désignent le texte extrait avec coordonnées. Le moteur M1 indexe une représentation lisible différente : l'évaluation par page reste compatible, mais ces chaînes ne doivent pas être utilisées comme correspondance littérale des chunks de génération pour une mesure de fidélité. Les données et l'index restent figés.

## Suite de la revue

Hadil : confirmer les 15 lignes signalées, sur cette R3 et ses empreintes. Wiem : compléter les refus et le contrôle des recoupements. Achref / relecteur indépendant : traductions et accord global. La question de l'acceptation de l'origine assistée par IA par rapport au contrat human-origin demeure ouverte. `questions_test.jsonl` reste inchangé.

Utiliser `REVUE_90_R3_A_COMPLETER.csv` : les colonnes m1_* consignent l'avis R2 ; les champs decision/reviewer/date/corrections/comment sont vides pour la nouvelle revue. Le script s'arrête s'ils sont renseignés afin de ne pas écraser une relecture. Reproduction : `python -m scripts.membre4.apply_hadil_test_review` depuis la racine.
