# Questions DEV — annotations pour le corpus review (v1, 7 décembre 2026)

`questions_dev_review_v1.jsonl` reprend les 24 questions DEV **sans modifier les questions, les réponses de référence ni le statut de relecture**. Le fichier d'origine `../questions_dev.jsonl` (corpus core) et les anciens résultats restent inchangés.

Deux changements seulement :

1. `corpus_id` = `ESPRIM-review-d02ed655afad22b4`, pour évaluer les prédictions faites sur le corpus review (l'évaluateur refuse un corpus_id différent).
2. DEV001 et DEV004 acceptent DOC002 p.2 en alternative à p.3. Les preuves ajoutées sont dans `evidence`, avec `annotation_change: gold_pages_extended_2026-12-07` et `gold_pages_semantics: any_accepted_page`. Les statuts humains restent inchangés : ce correctif technique ne constitue pas une relecture humaine.

C'est une **correction des preuves acceptées**, pas une amélioration du modèle.

## Pages ajoutées

| Question | Page ajoutée | Citation exacte (pages.jsonl) | Remarque |
|---|---|---|---|
| DEV001 — types de stages d'été | DOC002 p. 2 | « FICHE D’ACCORD POUR UN STAGE D’ETE », « Stage Ouvrier », « Stage Technicien » | Même document. La page donne les deux types, sans le mot « perfectionnement ». |
| DEV004 — qui remplit et signe côté entreprise | DOC002 p. 2 | « Entreprise d’accueil : (à remplir par le responsable ou l’encadreur de l’entreprise) », « Date, Signature et cachet de l’entreprise » | Même document. La page cite aussi l'encadreur, plus large que la référence (« le responsable »). |

## Contrôle du contexte de CAP001

- La transcription correspond à l'image `data/raw/captures/affectation_haut.png` (phrase vérifiée sur la capture).
- La règle est identique à celle de DOC002 p. 3 (« cette lettre n’est délivrée qu’une seule fois »).
- Réserves :
  - le formulaire ne précise pas le type de stage (été ou PFE) ;
  - le contact affiché est `contact.stage@esprit.tn`, et le manifest indique « Contact ESPRIT à confirmer pour ESPRIM » ;
  - la capture n'a pas d'URL, et CAP001 est dans la partition `excluded`.
- CAP001 n'est pas retenue dans cette révision : contexte insuffisamment établi. DEV006 garde uniquement DOC002 p.3, sa preuve initiale. Cette décision technique conservatrice est préparée pour la revue M4 et ne prétend pas à une nouvelle validation de l'école.

## Non retenu

DEV007 : DOC003 p. 1 contient « avant le début du stage », mais pour le PFE. La question porte sur le stage d'été, donc la page n'est pas ajoutée.

## Attention à la métrique Recall@k

Dans `src/evaluation/m4_eval.py`, `recall@k` est la **part des pages gold trouvées** dans les k premiers résultats. Avec deux pages acceptées, une question réussie au rang 1 obtient donc `recall@1 = 0,5`. Pour des pages *alternatives* (une seule suffit), Hit@k et MRR@10 sont les mesures adaptées.

L'évaluateur expose maintenant `hit@1`, `hit@3`, `hit@5` sans changer Recall ni NDCG. Hit indique la présence d'au moins une page acceptée et ne démontre pas la complétude d'une réponse nécessitant plusieurs pages. Le rang reste celui des chunks, même si une page apparaît plusieurs fois.

Diagnostic sur les prédictions existantes, sans nouveau modèle : 24 questions, dont 18 avec réponse (dénominateur des métriques de recherche). Avant : Hit@1 0,611, MRR@10 0,796, Recall@1 0,611. Après, sans CAP001 : Hit@1 0,722, MRR@10 0,852, Recall@1 0,667. Statuts pending : résultats provisoires, pas évaluation humaine finale. Les anciens résultats restent inchangés. Rapport : `docs/membre4/hadil_followup_2026-12-07/dev_review_diagnostic.json`.
