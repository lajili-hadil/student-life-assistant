# Questions DEV — annotations pour le corpus review (v1, 7 décembre 2026)

`questions_dev_review_v1.jsonl` reprend les 24 questions DEV **sans modifier les questions, les réponses de référence ni le statut de relecture**. Le fichier d'origine `../questions_dev.jsonl` (corpus core) et les anciens résultats restent inchangés.

Deux changements seulement :

1. `corpus_id` = `ESPRIM-review-d02ed655afad22b4`, pour évaluer les prédictions faites sur le corpus review (l'évaluateur refuse un corpus_id différent).
2. Deux questions (DEV001, DEV004) acceptent une page supplémentaire qui répond à la même question dans le même contexte. Les preuves ajoutées sont dans `evidence`, et ces questions portent `annotation_change: gold_pages_extended_2026-12-07`.

C'est une **correction des preuves acceptées**, pas une amélioration du modèle.

## Pages ajoutées

| Question | Page ajoutée | Citation exacte (pages.jsonl) | Remarque |
|---|---|---|---|
| DEV001 — types de stages d'été | DOC002 p. 2 | « FICHE D’ACCORD POUR UN STAGE D’ETE », « Stage Ouvrier », « Stage Technicien » | Même document. La page donne les deux types, sans le mot « perfectionnement ». |
| DEV004 — qui remplit et signe côté entreprise | DOC002 p. 2 | « Entreprise d’accueil : (à remplir par le responsable ou l’encadreur de l’entreprise) », « Date, Signature et cachet de l’entreprise » | Même document. La page cite aussi l'encadreur, plus large que la référence (« le responsable »). |

## Non retenu (décision du membre 4, 7 décembre)

- **DEV006 — CAP001 p. 1** : la phrase « Vous ne pouvez obtenir qu'une seule et unique Lettre d'affectation » est bien sur la capture `data/raw/captures/affectation_haut.png`, et la règle est la même que DOC002 p. 3. Elle n'est pas retenue pour le moment, à cause des réserves sur son contexte et sa provenance : type de stage non précisé, contact `contact.stage@esprit.tn` (« Contact ESPRIT à confirmer pour ESPRIM » dans le manifest), pas d'URL, partition `excluded`. DEV006 garde sa preuve actuelle.
- **DEV007 — DOC003 p. 1** : la page contient « avant le début du stage », mais pour le PFE. La question porte sur le stage d'été.

## Mesures présentées

Les deux pages acceptées de DEV001 et DEV004 sont des **alternatives** : une seule suffit. On présente donc :

- **Hit@k** et **MRR@10** : une page acceptée suffit ;
- **recall@k** de `src/evaluation/m4_eval.py`, avec sa définition actuelle : part des pages gold trouvées dans les k premiers résultats (toutes nécessaires). Avec deux pages alternatives, une question réussie au rang 1 vaut donc 0,5.

Le tableau avant/après est produit par `scripts/compare_gold_versions.py` sur les mêmes prédictions : `docs/results/dev_review_k20/avant_apres_gold_pages/avant_apres.md`. Il porte sur 24 questions, dont 18 avec réponse.
