# Test final : dossier de revue préparé le 8 décembre 2026

Version courante après réception des revues M1 et M2 : commencer par `r4_apres_wiem/README.md`. R4 conserve les 87 lignes acceptées côté M2 et remplace uniquement l'intention 025 FR/EN/AR, à reconfirmer par Wiem. Cette racine conserve la R2 et `r3_apres_hadil/` conserve la R3 avec les accords M1. Les CSV originaux sont archivés dans `reviews/` ; aucun avis scoped n'est transféré en approbation globale du test final.

Le test final n'est pas encore livrable. Les 90 candidats sont assistés par IA et restent pending. Aucun nom de relecteur, avis humain, signature ou approbation n'est inventé. `questions_test.jsonl` demeure inchangé. Ce dossier permet de faire la revue, pas de la déclarer accomplie.

## Ce qui est préparé

- `REVUE_90_A_COMPLETER.csv` : 90 lignes préremplies avec questions, réponses proposées, preuves, repères et champs de décision humaine vides. Commencer par ce fichier.
- `QUESTIONS_REPONSES_PREUVES_30_GROUPES.md` : les trois langues réunies pour chacune des 30 intentions, avec réponse et preuves communes. Les 90 formulations ne sont pas 90 intentions indépendantes.
- `CONTEXTE_SOURCES.md` : pages complètes concernées, avec leurs réserves et versions. Ouvrir aussi les sources originales, notamment pour les tableaux et images.
- `candidates_90_review_r2.jsonl` : révision technique séparée, avec provenance IA conservée. Ni fichier officiel de test ni jeu autorisé pour entraînement/calibration.
- `REFUS_18_RECHERCHE_A_COMPLETER.json` : pages du corpus retrouvées par termes pour les six intentions de refus en trois langues. Cette recherche aide la lecture ; elle ne démontre jamais l'absence d'une réponse.
- `OVERLAPS_A_RELIRE.json` : contrôle lexical contre DEV, calibration approuvée et 75 paires train/validation approuvées. Aucun chevauchement exact détecté ; l'absence de proximité lexicale au seuil choisi ne garantit pas l'indépendance sémantique. Examiner aussi le pilote de 40 et la banque, qui ne sont pas des données d'entraînement approuvées.
- `AUDIT_TECHNIQUE.json` et `SHA256SUMS.json` : corpus, sources et fichiers liés aux empreintes. Le hash d'entrée normalise uniquement CRLF vers LF ; les fichiers livrés ont des empreintes d'octets exacts.

Le contrôle a retrouvé les citations des 72 questions positives dans `pages_review.jsonl`, vérifié les empreintes des sept sources utilisées et leur partition test_reserved. Les questions, réponses et labels proposés sont conservés. Douze lignes sont enrichies : ajout des en-têtes ECTS/heures pour les intentions 013/015/017, et de la phrase sur le niveau scientifique et l'assiduité pour 023. Les repères Excel et images sont explicités, sans les présenter comme des pages PDF. La durée de 7h du tableau IMG004 a été contrôlée visuellement, sans conclusion sur sa validité actuelle ou sa portée hors du tableau fourni.

## Revue humaine nécessaire

Pour chaque ligne, lire la question, l'ensemble de la réponse, les preuves et le contexte. Dans le CSV, renseigner `decision` (approved / correction_required / rejected), les corrections éventuelles, les contrôles de traduction/contexte/recoupement, le relecteur, un relecteur indépendant et la date. Pour un refus, renseigner `absence_checked` seulement après examen du corpus review entier : les frais de mobilité ne sont pas les frais de scolarité ESPRIM ; une offre ou liste historique ne prouve pas une modalité actuelle. Les seuils d'examens et de concours sont différents.

La provenance reste `ai_assisted`, même si un humain approuve les annotations. Le script actuel `scripts/membre4/finalize_test.py` exige `origin=human`, un auteur et un relecteur distincts. Il ne peut donc pas publier honnêtement ce lot simplement en cochant approved. Il faut soit un test effectivement rédigé humainement selon le contrat, soit une décision explicite du superviseur autorisant le lot assisté par IA et une adaptation documentée du contrat. Une relecture humaine seule ne permet pas de réécrire la provenance en human. Le nombre de 18 refus provient du plan existant, pas d'une règle universelle d'évaluation.

Après la revue : consigner les accords sur les empreintes exactes et la décision de provenance, appliquer les corrections dans une nouvelle révision, refaire les contrôles des preuves et des recoupements, puis publier le test dans un commit distinct. L'écriture de `questions_test.jsonl` reste bloquée jusque-là. Prévenir Hadil à la livraison du commit, avec corpus review, version des sources et nombre de positifs/refus par langue. Elle prévoit environ une heure de calcul pour BM25/e5-base/bge-m3. Aucun délai de livraison validée n'est promis par ce dossier.

## Évaluation après livraison seulement

Figer les hyperparamètres avant d'utiliser le test. Aucun réglage du seuil, chunking, modèle ou reranking sur ces 90 questions. Les résultats DEV/calibration ne sont pas des résultats de test. Rapporter Recall@k, Hit@k, MRR@10 et nDCG par langue, avec les effectifs ; les refus ne sont pas dans le dénominateur de recherche positive. Les traductions sont appariées : ne pas interpréter les 90 comme des observations indépendantes. Les candidats déjà versionnés ne constituent pas un test secret.

## Reproduction technique

`python -m scripts.membre4.prepare_final_test_review` depuis la racine. Aucun modèle, aucune inférence sur le test, aucun entraînement et aucun réglage ne sont lancés. Les sources, anciens candidats et jeux existants sont seulement lus. Une relance s'arrête si des champs humains du CSV sont remplis. Sauvegarder les annotations corrigées dans une nouvelle révision avant toute régénération.
