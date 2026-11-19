# 0004 — Schéma d'exemples pour le QLoRA

**Statut :** proposé par M3 — à valider par M4

## Contexte

`src/common/schemas.py` définit `TrainingPair` pour le fine-tuning des
embeddings et du reranker :

```python
question, language, positive_chunk_id, hard_negative_chunk_ids, synthetic
```

Ce format ne contient **ni texte de réponse, ni liste de passages, ni
information de refus**. Il ne peut donc pas servir d'exemple d'entraînement
pour le LLM.

## Décision proposée

Ajouter un schéma distinct, sans modifier `TrainingPair` :

```python
class GenerationExample(BaseModel):
    example_id: str
    question: str
    language: Lang
    chunk_ids: list[str]              # passages présentés au LLM, ordonnés
    answer: str | None = None         # null si refused
    source_chunk_ids: list[str] = []  # sous-ensemble réellement cité
    refused: bool = False
    synthetic: bool = True
```

Les passages eux-mêmes ne sont pas dupliqués : `chunk_ids` référence les chunks
du corpus (`DOC002:p3:c01`), ce qui garantit la traçabilité et évite les
divergences entre le corpus et les exemples.

## Règles d'emploi

- Les exemples `refused: true` représentent environ 20 % du jeu, comme dans le
  jeu de test ; ils portent `answer: null`.
- `source_chunk_ids` doit toujours être un sous-ensemble de `chunk_ids`.
- Une phrase de `answer` doit pouvoir être rattachée à un `source_chunk_ids` :
  c'est la condition du supervisé « réponse citée ».
- Séparation par document source avec le jeu de test (contrôle de M4).

## Conséquences

- Nouvelle classe dans `src/common/schemas.py` : PR dédiée, annonce à l'équipe.
- `data/processed/generation_examples.jsonl` au format ci-dessus (M4).
- Le script `training/llm_lora/train_qlora.py` construira les séquences à
  partir de ce schéma, en résolvant les `chunk_ids` via le corpus.

## Alternative écartée

Réutiliser `TrainingPair` en ajoutant un champ `answer` : cela mélangerait deux
tâches différentes (apprentissage contrastif et génération) dans un même
contrat, et rendrait les métriques M1 / M3 difficiles à séparer.
