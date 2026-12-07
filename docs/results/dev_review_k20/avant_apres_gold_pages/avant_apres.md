# Avant / après correction des preuves acceptées

Mêmes prédictions (`docs/results/dev_review_k20/bge-m3__cs300_ov50_ctx/predictions_m4.jsonl`), corpus `ESPRIM-review-d02ed655afad22b4`. Le modèle n'est pas relancé : **c'est une correction des preuves acceptées, pas une amélioration du modèle.**

| Version | Questions | Avec réponse | Avec pages alternatives | Hit@1 | Hit@3 | MRR@10 | recall@1 (M4) | recall@3 (M4) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Avant | 24 | 18 | 0 | 0.611 | 1.000 | 0.796 | 0.611 | 1.000 |
| Après | 24 | 18 | 2 | 0.722 | 1.000 | 0.852 | 0.667 | 1.000 |

Questions dont les pages acceptées changent : DEV001, DEV004.

- **Hit@k / MRR@10** : une page acceptée suffit (pages alternatives).
- **recall@k (M4)** : définition actuelle de l'évaluateur, part des pages gold trouvées (toutes nécessaires). Avec deux pages alternatives, une question réussie au rang 1 vaut 0,5.

Les gold_pages « avant » sont liées à ESPRIM-core-6470bd3da9b7a6a6 ; elles sont évaluées telles quelles sur `ESPRIM-review-d02ed655afad22b4`.
