# Modèles utilisés

Les poids ne sont jamais versionnés dans le dépôt. Pour chaque modèle, noter ici le
lien Hugging Face Hub (ou Drive), la révision exacte et la date d'utilisation.

| Étage | Modèle | Révision | Lien | Responsable |
|---|---|---|---|---|
| Embeddings | à renseigner | — | — | M1 |
| Reranker | à renseigner | — | — | M2 |
| LLM (noyau) | Qwen/Qwen2.5-7B-Instruct (4 bits NF4, prompt v2) | main (08/12/2026) | https://huggingface.co/Qwen/Qwen2.5-7B-Instruct | M3 |
| Adaptateur LoRA (extension) | MouhibSouri/qwen2.5-7b-qlora-esprim-m3 | 08/12/2026 | https://huggingface.co/MouhibSouri/qwen2.5-7b-qlora-esprim-m3 | M3 |

## LLM — membre 3

Deux candidats sont comparés sur les questions DEV (24) et de calibration v1_r2 (30),
top-5 bge-m3, graine 42, décodage glouton, 2× Tesla T4 (Kaggle), décembre 2026 :

| Candidat | Quantification | FR | EN | AR | Citations OK | Refus OK | JSON valide | Latence p95 | Retenu |
|---|---|---|---|---|---|---|---|---|---|
| [Qwen/Qwen2.5-7B-Instruct](https://huggingface.co/Qwen/Qwen2.5-7B-Instruct) | 4 bits NF4 | 1.0 / 0.765 | 0.267 / 0.75 | 0.867 / 0.714 | 0.75 | 0.87 | 1.0 | 9.5 s | oui (avec prompt v2) |
| [microsoft/Phi-3.5-mini-instruct](https://huggingface.co/microsoft/Phi-3.5-mini-instruct) | 4 bits NF4 | 1.0 / 0.941 | 0.867 / 1.0 | 0.4 / 0.875 | 0.939 | 0.611 | 0.315 | 14.9 s | non |
| Qwen/Qwen2.5-7B-Instruct + prompt v2 | 4 bits NF4 | 1.0 / 0.765 | 1.0 / 0.625 | 1.0 / 0.333 | 0.645 | 0.833 | 0.944 | 11.5 s | non (base de l'adaptateur) |
| Qwen/Qwen2.5-7B-Instruct + prompt v2 + QLoRA | 4 bits NF4 | 1.0 / 0.667 | 1.0 / 0.857 | 1.0 / 0.75 | 0.733 | 0.944 | 1.0 | 12.4 s | **configuration retenue** |

Colonnes FR / EN / AR : langue OK / citations OK par langue (`metrics.json`) ;
autres colonnes : valeurs globales sur 54 questions (`comparaison.md`).
Justification du choix : `docs/rapport_membre3.md`, section 6.

Le tableau de quantification (4 bits / 8 bits / fp16) est produit par
`scripts/run_dev_generation.py` et conservé dans `docs/results/dev_generation/`.
