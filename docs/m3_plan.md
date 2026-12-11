# Membre 3 — Génération et adaptation du LLM

## Périmètre

Le module `src/generation/` produit les réponses **dans la langue de la question**
(FR / EN / AR) à partir des passages déjà filtrés par le reranker. Il ne décide pas
de la recherche et ne fixe pas le seuil de refus : il consomme les contrats définis
dans `src/common/interfaces.py`.

Contrat implémenté :

```python
Generator.generate(query, language, passages, history) -> Answer
```

`Answer` contient `answer`, `language`, `sources` (doc + page + URL), `refused`
et `confidence`. Les champs `history` et `query` sont utilisés pour la
reformulation des questions de suivi.

## Sprint 1 — Cadrage

Aucun code du module n'est écrit avant la validation des décisions suivantes.

| Décision | Fichier | Interlocuteurs |
|---|---|---|
| Signature `Generator.generate` inchangée (ADR 0001) | `docs/decisions/0001-formats-echange.md` | toute l'équipe |
| Responsabilité et texte du refus | `docs/decisions/0002-refus.md` | M2, M5 |
| Place de la reformulation dans le pipeline | `docs/decisions/0003-reformulation.md` | M1, M5 |
| Schéma d'exemples pour le QLoRA | `docs/decisions/0004-schema-generation.md` | M4 |
| Résolution du titre de citation | `docs/decisions/0005-citations-titre.md` | M1, M4 |

Livrables S1 : les ADR, le plan, le cahier de recette du pack de données
(`docs/handoff_membre3.md`) et le module partagé `src/common/refusal.py`.

## Sprint 2 — Baseline de génération

Objectif : un générateur branchable dès la baseline RAG de bout en bout, sans
attendre les embeddings ni le reranker affinés.

| Élément | Fichier |
|---|---|
| Générateur déterministe sans modèle (CI, tests, démo) | `src/generation/fake.py` |
| Prompts anti-hallucination et format de sortie | `src/generation/prompts.py` |
| Analyse de la sortie JSON et réparation | `src/generation/structured_output.py` |
| Construction des citations et des marqueurs `[pN]` | `src/generation/citations.py` |
| Reformulation des questions de suivi | `src/generation/query_rewrite.py` |
| Générateur LLM local quantifié (imports paresseux) | `src/generation/generator.py` |
| Script de dev reproductible | `scripts/run_dev_generation.py` |
| Tests sans GPU | `tests/test_generation.py` |

Sorties du script de dev, calquées sur `scripts/run_dev_retrieval.py` :

```
docs/results/dev_generation/<tag>/resultats_dev.jsonl
docs/results/dev_generation/<tag>/metrics.json
docs/results/dev_generation/<tag>/config.json
docs/results/dev_generation/comparaison.md
```

Métriques produites : langue correcte, citations correctes (doc + page),
refus correct, taux de phrases soutenues (heuristique), latence p50/p95.

## Sprints suivants (aperçu)

| Sprint | Travail |
|---|---|
| S3 | Prompt v2, comparaison des 2 LLM, étude de quantification 4/8 bits/fp16, politique de confiance |
| S4 | Intégration avec M1/M2, ablations, audit humain, analyse d'erreurs FR/EN/AR, `docs/m3_generation.md` |
| S5–S6 | Extension QLoRA : exemples `(question, passages, réponse citée)` + refus, adapter publié sur le Hub |
| S7 | Robustesse arabe, optimisation batch / KV cache avec M5 |
| S8 | Ablations finales, rapport, scénario de démonstration trilingue |

## Contraintes d'intégration

- Branche `feature/generation`, PR vers `develop` (à créer par M5), commits préfixés `generation:`.
- CI : `ruff check src tests` et `pytest -q` avec `requirements.txt` seulement.
  Aucun import de `torch`, `transformers` ou `bitsandbytes` au niveau module.
- Aucun poids de modèle dans le dépôt : lien Hugging Face Hub dans `docs/models.md`.
- Toute modification de `src/common/` passe par une PR dédiée annoncée à l'équipe.
