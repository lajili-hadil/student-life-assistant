# Adaptation QLoRA du LLM (membre 3, extension)

Objectif : apprendre au LLM le comportement attendu (réponse JSON, marqueur [pN] par
phrase, langue de la question, refus quand les passages ne contiennent pas la réponse),
puis comparer avec le prompt seul sur les mêmes questions DEV et calibration.

| Étape | Commande |
|---|---|
| Exemples (120 train, 30 validation) | `python -m training.llm_lora.build_examples` |
| Entraînement (GPU, environ 30 min sur T4) | `python -m training.llm_lora.train_qlora` |
| Évaluation | `python -m scripts.run_dev_generation --generator hf --model Qwen/Qwen2.5-7B-Instruct --quant 4bit --retriever dense --adapter models/qwen2.5-7b-qlora-m3 --suffix __qlora` |
| Utilisation dans le pipeline | `GENERATOR=hf LLM_ADAPTER=models/qwen2.5-7b-qlora-m3` |

Données : lot approuvé par le membre 4 le 6 décembre 2026
(`data/training/answer_terms_v1_2026-12-06`), plans d'études DOC009 à DOC013.
Ces documents ne figurent dans aucune question DEV, de calibration ou de test :
la séparation est faite par document source. Le jeu de test n'est jamais lu.

Les exemples de refus utilisent uniquement des passages hors des pages gold et des
pages alternatives, et sans le terme attendu ni ses alias.

L'adaptateur n'est pas versionné (`models/` est ignoré) : le partager sur Hugging Face
Hub ou Drive et noter le lien dans `docs/models.md`.
