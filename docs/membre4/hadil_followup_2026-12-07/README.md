# Suite aux propositions de Hadil — 7 décembre 2026

## Version commune et ordre d'intégration

Cette branche intègre les mises à jour de #21 (`a2948aa`) et #22 (`575778d`) et résout le conflit du README DEV. Ordre proposé : #21, puis #22, puis #23, après leurs revues. Les deux premiers commits sont déjà ancêtres de cette branche, donc aucun rebase ni force-push n'est nécessaire. Aucune fusion dans develop n'est effectuée par cette préparation.

Une seule liste fait référence pour l'annotation : `LOT_40_A_ANNOTER.csv` (mêmes 40 qid que sa représentation JSONL). Les 7 compléments M4 sont conservés, avec 15 FR / 15 EN / 10 AR au total. Le CSV concurrent de #21 est retiré dans cette branche ; le script `select_review_batch.py` et ses tests sont conservés comme outil de sélection facultatif. Son export par défaut va dans `tmp/question_bank_selection_proposal.csv`, sans remplacer le lot M4. Les 33 Not_Documented à score élevé sont communs aux deux sélections.

Le script `compare_gold_versions.py` de #22 et son tableau avant/après sont conservés. Ils concordent avec le diagnostic M4. Le champ `gold_pages_semantics` reste sur DEV001/DEV004 uniquement ; les statuts humains sont inchangés.

## DEV review

DOC002 p.2 est une preuve alternative pour DEV001 (ouvrier/technicien) et DEV004 (responsable ou encadreur, signature/cachet). Les citations ont été rapprochées du texte extrait, en normalisant uniquement les espaces et retours à la ligne. CAP001 n'est pas retenue pour DEV006, faute de contexte certain. DOC003 p.1 n'est pas retenue pour DEV007, qui porte sur le stage d'été.

Les questions, références, labels, statuts humains, DEV core, calibration et test final restent inchangés. Les résultats produits ici sont un diagnostic provisoire sur les mêmes prédictions review, pas une nouvelle recherche ni une amélioration du modèle. Hit@k et MRR conviennent aux alternatives. Recall conserve son dénominateur en pages. Voir le rapport JSON et le README DEV.

## Lot prioritaire de 40 questions

`LOT_40_A_ANNOTER.csv` est un échange CSV UTF-8 compatible avec le tableau de Hadil. `lot_40_candidates.jsonl` en est la version structurée. Les 33 questions étiquetées Not_Documented dans la tranche haute sont toutes retenues, puis 7 questions pratiques d'intentions distinctes. Le score sert au tri, jamais à attribuer answerable. Répartition : 15 FR, 15 EN, 10 AR, 40 couples intention/sous-intention distincts. Ce lot ciblé ne permet pas de comparer les performances entre langues.

Chaque ligne conserve qid, question, proposition top1, extrait, top2/top3, partition et le texte de la page proposée. Ce texte est un candidat à lire, pas une citation approuvée. Renseigner décision, réponse, page réelle, citation exacte, contexte, relecteur et date. Une réponse doit être justifiée dans le bon contexte ESPRIM et dans l'édition concernée. Si la page ne répond pas, chercher ailleurs dans le corpus avant de conclure sans réponse.

Tous les statuts d'usage restent false, answerable et référence restent null, gold_pages/evidence restent vides. Les champs annotation_* sont séparés des labels canoniques. Les propositions top1 touchent 23 sources test_reserved, 9 dev_calibration, 7 excluded et 1 train : ces propositions ne constituent pas une affectation de split. Après annotation, contrôler les recoupements sémantiques, toutes les preuves et les sources avant d'envisager un usage. Ne jamais incorporer une source réservée au test dans l'entraînement ou dans ses négatifs. Les 40 questions ne sont ajoutées à aucun jeu existant.

## DOC006 : conserver la provenance et distinguer les usages

DOC006 reste archivée et dans le snapshot review historique afin de préserver les empreintes et la reproductibilité. Le périmètre ESPRIM a été déclaré validé par l'école selon Achref. Sa partition excluded est une restriction pour les jeux d'entraînement/évaluation, pas une suppression automatique de l'index applicatif. Ne pas annuler cette validation rapportée sur le seul motif du nom ESPRIT.

La présentation reste datée d'octobre 2024. Elle ne suffit pas à confirmer des offres, tarifs, échéances ou bourses actuellement disponibles. Une page sur Campus France/Fulbright/DAAD peut documenter leur mention dans cette présentation, sans prouver l'éligibilité actuelle d'un étudiant ESPRIM. Les résultats hors sujet signalés par Hadil doivent être examinés comme erreurs de recherche ou absence de preuve, sans reclasser automatiquement les questions.

Ce correctif ne modifie pas l'index de l'application ni le snapshot review. Pour comparer un corpus applicatif filtré, créer un nouveau snapshot avec son propre identifiant et ses avertissements, puis informer Wiem pour revalider le refus sur ce périmètre. La calibration approuvée porte sur core. La séparation des scores observée ici ne permet ni de choisir un nouveau seuil ni de conclure qu'aucune méthode de refus ne peut fonctionner.

## Reproduction

Depuis la racine : `python -m scripts.membre4.prepare_hadil_followup`. Aucun modèle téléchargé ou entraîné. Les commits d'entrée et empreintes du CSV et du lot sont consignés dans `selection_manifest.json`. Les annotations humaines futures doivent être conservées séparément avant de régénérer le lot.
