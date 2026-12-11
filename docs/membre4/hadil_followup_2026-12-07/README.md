# Suite aux propositions de Hadil — 7 décembre 2026

## Version commune et ordre d'intégration

Cette branche intègre les mises à jour de #21 (`a2948aa`) et #22 (`cee25d9`, y compris l'appariement par qid) et résout le conflit du README DEV. Ordre proposé : #21, puis #22, puis #23, après leurs revues. Ces commits sont déjà ancêtres de cette branche, donc aucun rebase ni force-push n'est nécessaire. Aucune fusion dans develop n'est effectuée par cette préparation.

Une seule liste fait référence pour l'annotation : `LOT_40_A_ANNOTER.csv` (mêmes 40 qid que sa représentation JSONL). La révision 2 corrige les 7 compléments après la revue de Hadil ; les 33 Not_Documented prioritaires restent inchangés. La répartition globale reste 15 FR / 15 EN / 10 AR. Le CSV concurrent de #21 est retiré dans cette branche ; le script `select_review_batch.py` et ses tests sont conservés comme outil de sélection facultatif. Son export par défaut va dans `tmp/question_bank_selection_proposal.csv`, sans remplacer le lot M4.

Le script `compare_gold_versions.py` de #22 et son tableau avant/après sont conservés. Ils concordent avec le diagnostic M4. Le champ `gold_pages_semantics` reste sur DEV001/DEV004 uniquement ; les statuts humains sont inchangés.

## DEV review

DOC002 p.2 est une preuve alternative pour DEV001 (ouvrier/technicien) et DEV004 (responsable ou encadreur, signature/cachet). Les citations ont été rapprochées du texte extrait, en normalisant uniquement les espaces et retours à la ligne. CAP001 n'est pas retenue pour DEV006, faute de contexte certain. DOC003 p.1 n'est pas retenue pour DEV007, qui porte sur le stage d'été.

Les questions, références, labels, statuts humains, DEV core, calibration et test final restent inchangés. Les résultats produits ici sont un diagnostic provisoire sur les mêmes prédictions review, pas une nouvelle recherche ni une amélioration du modèle. Hit@k et MRR conviennent aux alternatives. Recall conserve son dénominateur en pages. Voir le rapport JSON et le README DEV.

## Lot prioritaire de 40 questions

`LOT_40_A_ANNOTER.csv` est un échange CSV UTF-8 compatible avec le tableau de Hadil. `lot_40_candidates.jsonl` en est la version structurée. Les 33 questions étiquetées Not_Documented dans la tranche haute sont toutes retenues, puis 7 compléments parmi Answerable/Requires_Administration (étiquettes fournies, non validées), d'intentions distinctes. Le tri privilégie les catégories pratiques, puis la langue et la catégorie les moins représentées dans le lot, puis le score décroissant et le qid. Il ne trie plus les catégories par ordre alphabétique. Les 7 compléments sont arabes car cette langue était moins représentée : 3 vie étudiante/clubs, 2 admission/inscription, 1 emploi du temps, 1 services pratiques. Le score sert au tri, jamais à attribuer answerable. Répartition : 15 FR, 15 EN, 10 AR, 40 couples intention/sous-intention distincts. Ce lot ciblé ne permet pas de comparer les performances entre langues.

Chaque ligne conserve qid, question, proposition top1, extrait, top2/top3, partition et le texte de la page proposée. Ce texte est un candidat à lire, pas une citation approuvée. Renseigner décision, réponse, page réelle, citation exacte, contexte, relecteur et date. Une réponse doit être justifiée dans le bon contexte ESPRIM et dans l'édition concernée. Si la page ne répond pas, chercher ailleurs dans le corpus avant de conclure sans réponse.

Tous les statuts d'usage restent false, answerable et référence restent null, gold_pages/evidence restent vides. Les champs annotation_* sont séparés des labels canoniques. Les propositions top1 de la révision 2 touchent 24 questions test_reserved, 10 dev_calibration, 5 excluded et 1 train : ces propositions ne constituent pas une affectation de split. Après annotation, contrôler les recoupements sémantiques, toutes les preuves et les sources avant d'envisager un usage. Ne jamais incorporer une source réservée au test dans l'entraînement ou dans ses négatifs. Les 40 questions ne sont ajoutées à aucun jeu existant.

## DOC006 : conserver la provenance et distinguer les usages

DOC006 reste archivée et dans le snapshot review historique afin de préserver les empreintes et la reproductibilité. Le périmètre ESPRIM a été déclaré validé par l'école selon Achref. Sa partition excluded est une restriction pour les jeux d'entraînement/évaluation, pas une suppression automatique de l'index applicatif. Ne pas annuler cette validation rapportée sur le seul motif du nom ESPRIT.

La présentation reste datée d'octobre 2024. Elle ne suffit pas à confirmer des offres, tarifs, échéances ou bourses actuellement disponibles. Une page sur Campus France/Fulbright/DAAD peut documenter leur mention dans cette présentation, sans prouver l'éligibilité actuelle d'un étudiant ESPRIM. Les résultats hors sujet signalés par Hadil doivent être examinés comme erreurs de recherche ou absence de preuve, sans reclasser automatiquement les questions.

Ce correctif ne modifie pas l'index de l'application ni le snapshot review. Pour comparer un corpus applicatif filtré, créer un nouveau snapshot avec son propre identifiant et ses avertissements, puis informer Wiem pour revalider le refus sur ce périmètre. La calibration approuvée porte sur core. La séparation des scores observée ici ne permet ni de choisir un nouveau seuil ni de conclure qu'aucune méthode de refus ne peut fonctionner.

## Reproduction

Depuis la racine : `python -m scripts.membre4.prepare_hadil_followup`. Aucun modèle téléchargé ou entraîné. Le fichier DEV canonique est seulement lu et vérifié ; il n'est jamais réécrit. Une revue future différente provoque un arrêt, sans effacer son contenu. Le garde-fou du CSV bloque une régénération si des champs humains sont renseignés.

Les sorties CSV/JSONL/JSON sont écrites avec LF explicite. L'entrée scan utilise SHA256 UTF-8 avec seulement CRLF vers LF normalisé, politique consignée dans `selection_manifest.json` ; aucune suppression d'espaces ni parsing JSON pour cette empreinte. Les fichiers livrés restent liés par leurs SHA256 bruts. Les tests simulent les deux encodages de fin de ligne du scan, comparent tous les octets de sortie et vérifient la préservation d'un DEV modifié et d'un CSV annoté. Ce contrôle a été exécuté sous Windows, sans prétendre à une exécution native Linux.

Validation de cette révision : 87 tests et ruff passent. Les annotations humaines futures doivent être conservées séparément avant de régénérer le lot. L'historique Git conserve la première sélection.
