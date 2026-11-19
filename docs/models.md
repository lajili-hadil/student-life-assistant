# Modèles utilisés

Les poids ne sont jamais versionnés dans le dépôt. Pour chaque modèle, noter ici le
lien Hugging Face Hub (ou Drive), la révision exacte et la date d'utilisation.

| Étage | Modèle | Révision | Lien | Responsable |
|---|---|---|---|---|
| Embeddings | à renseigner | — | — | M1 |
| Reranker | à renseigner | — | — | M2 |
| LLM (noyau) | à renseigner | — | — | M3 |
| Adaptateur LoRA (extension) | à renseigner | — | — | M3 |

## LLM — membre 3

Deux candidats sont comparés sur le jeu de développement avant choix définitif :

| Candidat | Quantification | FR | EN | AR | Latence p95 | Retenu |
|---|---|---|---|---|---|---|
| — | 4 bits NF4 | — | — | — | — | — |
| — | 4 bits NF4 | — | — | — | — | — |

Le tableau de quantification (4 bits / 8 bits / fp16) est produit par
`scripts/run_dev_generation.py` et conservé dans `docs/results/dev_generation/`.
