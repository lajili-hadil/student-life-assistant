# Questions DEV — annotations pour le corpus review (v1, 7 décembre 2026)

`questions_dev_review_v1.jsonl` reprend les 24 questions DEV **sans modifier les questions, les réponses de référence ni le statut de relecture**. Le fichier d'origine `../questions_dev.jsonl` (corpus core) et les anciens résultats restent inchangés.

Deux changements seulement :

1. `corpus_id` = `ESPRIM-review-d02ed655afad22b4`, pour évaluer les prédictions faites sur le corpus review (l'évaluateur refuse un corpus_id différent).
2. Trois questions acceptent une page supplémentaire qui répond à la même question dans le même contexte. Les preuves ajoutées sont dans `evidence`, et ces questions portent `annotation_change: gold_pages_extended_2026-12-07`.

C'est une **correction des preuves acceptées**, pas une amélioration du modèle.

## Pages ajoutées

| Question | Page ajoutée | Citation exacte (pages.jsonl) | Remarque |
|---|---|---|---|
| DEV001 — types de stages d'été | DOC002 p. 2 | « FICHE D’ACCORD POUR UN STAGE D’ETE », « Stage Ouvrier », « Stage Technicien » | Même document. La page donne les deux types, sans le mot « perfectionnement ». |
| DEV004 — qui remplit et signe côté entreprise | DOC002 p. 2 | « Entreprise d’accueil : (à remplir par le responsable ou l’encadreur de l’entreprise) », « Date, Signature et cachet de l’entreprise » | Même document. La page cite aussi l'encadreur, plus large que la référence (« le responsable »). |
| DEV006 — plusieurs lettres d'affectation | CAP001 p. 1 | « Vous ne pouvez obtenir qu'une seule et unique Lettre d'affectation » | Voir le contrôle de contexte ci-dessous. |

## Contrôle du contexte de CAP001

- La transcription correspond à l'image `data/raw/captures/affectation_haut.png` (phrase vérifiée sur la capture).
- La règle est identique à celle de DOC002 p. 3 (« cette lettre n’est délivrée qu’une seule fois »).
- Réserves :
  - le formulaire ne précise pas le type de stage (été ou PFE) ;
  - le contact affiché est `contact.stage@esprit.tn`, et le manifest indique « Contact ESPRIT à confirmer pour ESPRIM » ;
  - la capture n'a pas d'URL, et CAP001 est dans la partition `excluded`.
- **Décision à confirmer par le membre 4.** Si CAP001 n'est pas accepté, il suffit de retirer la page de DEV006.

## Non retenu

DEV007 : DOC003 p. 1 contient « avant le début du stage », mais pour le PFE. La question porte sur le stage d'été, donc la page n'est pas ajoutée.

## Attention à la métrique Recall@k

Dans `src/evaluation/m4_eval.py`, `recall@k` est la **part des pages gold trouvées** dans les k premiers résultats. Avec deux pages acceptées, une question réussie au rang 1 obtient donc `recall@1 = 0,5`. Pour des pages *alternatives* (une seule suffit), Hit@k et MRR@10 sont les mesures adaptées.
