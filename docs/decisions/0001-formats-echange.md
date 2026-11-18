# 0001 — Formats d'échange entre les modules

**Statut :** proposé — à valider par l'équipe en semaine 1

## Décision

Les modules communiquent uniquement par les classes de `src/common/schemas.py` et les interfaces de `src/common/interfaces.py` :

- M1 fournit un `Retriever.retrieve(query, language, k) -> list[Passage]`
- M2 fournit un `Reranker.rerank(...)` et `Reranker.should_refuse(...)`
- M3 fournit un `Generator.generate(query, language, passages, history) -> Answer`
- M4 fournit les jeux de données au format `EvalQuestion` (test) et `TrainingPair` (entraînement), en JSONL dans `data/eval/` et `data/processed/`
- M5 assemble le tout dans `src/pipeline.py` et l'expose par `POST /api/chat`

Les classes `Mock*` permettent à chacun d'avancer sans attendre les autres.

## Points à trancher en semaine 1

- Taille des chunks et recouvrement par défaut
- Modèles candidats pour chaque étage
- Séparation entraînement / test : par document source
- Emplacement de partage des poids de modèles (Hugging Face Hub ou Drive)
