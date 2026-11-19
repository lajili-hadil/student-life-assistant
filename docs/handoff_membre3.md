# Pack de données attendu par le membre 3

Ce pack est fourni par le membre 4, sur le même principe que le
`PACK_MEMBRE_1.zip` décrit dans `docs/m1_recherche.md`. Il est déposé dans
`data/raw/handoff_membre3/` (non versionné).

## Arborescence

```
handoff_membre3/
├── corpus/
│   ├── manifest.json              # un objet par source_id
│   └── pages.jsonl                # même format que pour le membre 1
├── qa/
│   ├── questions_dev.jsonl        # petit échantillon pour itérer
│   ├── questions_test.jsonl       # EvalQuestion (90 questions, 30 par langue)
│   ├── sans_reponse_val.jsonl     # validation du refus, distinct du test
│   └── contacts.json              # service -> email / téléphone officiels
└── training/
    └── generation_examples.jsonl  # GenerationExample (ADR 0004)
```

## Formats

`questions_dev.jsonl` (même convention que le membre 1) :

```json
{"id": "DEV-FR-01", "question": "Comment s'inscrire ?", "language": "fr",
 "answerable": true, "source_id": "DOC002", "page": 3,
 "reference_answer": "L'inscription se fait en ligne avant le 15 septembre."}
```

`questions_test.jsonl` : schéma `EvalQuestion` de `src/common/schemas.py` :

```json
{"qid": "T-AR-07", "question": "كيف أقدم طلب المنحة؟", "language": "ar",
 "answerable": true, "gold_chunk_ids": ["DOC003:p2:c01"],
 "reference_answer": "..."}
```

`sans_reponse_val.jsonl` : mêmes champs, avec `"answerable": false` et un
`reference_answer` null. Ces questions servent à calibrer le refus secondaire
et à construire les exemples de refus pour le QLoRA. Elles ne doivent **pas**
apparaître dans le jeu de test.

`manifest.json` : en plus des champs déjà lus par `src/ingestion/loader.py`
(`source_id`, `version`, `status`, `source_url`, `file`, `index_default`),
ajouter **obligatoirement** `title`. Ce champ alimente `Citation.title`
(ADR 0005).

```json
{"source_id": "DOC002", "title": "Guide d'inscription 2025-2026",
 "source_url": "https://univ.example/officiel/inscriptions",
 "version": "3", "status": "validated", "index_default": true,
 "file": "guide_inscriptions_2025-v3.pdf"}
```

`generation_examples.jsonl` : schéma `GenerationExample` proposé dans
l'ADR 0004. Les lignes `refused: true` n'ont pas de `answer`.

## Règles de séparation

- Séparation entraînement / test **par document source** : un document utilisé
  dans `generation_examples.jsonl` ne doit jamais apparaître dans
  `questions_test.jsonl`.
- Les questions générées par LLM sont filtrées avant livraison et marquées
  `synthetic: true`.
- Au moins une réponse de référence par langue pour chaque question avec
  réponse, afin de pouvoir mesurer la génération en AR à partir de passages FR.
