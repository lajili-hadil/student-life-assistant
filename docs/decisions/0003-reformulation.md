# 0003 — Place de la reformulation dans le pipeline

**Statut :** proposé par M3 — à valider par M1 et M5

## Contexte

Le cahier des charges confie au membre 3 la « reformulation de la question à
partir de l'historique ». Dans `src/pipeline.py`, la recherche est pourtant
effectuée avec la question brute :

```python
passages = self.retriever.retrieve(query, language, self.k_retrieve)
```

Si la reformulation reste confinée au générateur, elle améliore le prompt mais
**pas le rappel** : une question de suivi telle que « Et pour les étudiants
internationaux ? » ne retrouvera pas le bon passage.

## Décision proposée

1. Ajouter dans `src/common/interfaces.py` un protocole :

   ```python
   class QueryRewriter(Protocol):
       def rewrite(self, query: str, history: list[Turn], language: Lang) -> str: ...
   ```

2. Dans `src/pipeline.py`, insérer l'appel avant la recherche :

   ```python
   effective_query = self.rewriter.rewrite(query, language, history or [])
   passages = self.retriever.retrieve(effective_query, language, self.k_retrieve)
   passages = self.reranker.rerank(effective_query, passages, self.k_rerank)
   ```

3. `RAGPipeline.__init__` accepte un `rewriter` **optionnel** ; sans rewriter,
   le comportement actuel est conservé. Aucun module n'est cassé.
4. Le générateur reçoit la question effective et l'historique. Le script de dev
   mesure le gain avec / sans reformulation comme une ablation séparée.

## Conséquences

- PR dédiée modifiant `src/common/interfaces.py` et `src/pipeline.py` (M5).
- `src/generation/query_rewrite.py` fournit une implémentation déterministe
  utilisable tout de suite, même si l'ADR n'est pas encore acceptée : dans ce
  cas elle n'influe que sur le prompt.
- Le gain est mesuré par M1 (Hit@1 / MRR) et par M4 (fidélité des réponses).

## Alternative écartée

Réécrire la question uniquement dans le prompt du LLM : simple, mais le passage
pertinent reste absent si le retrieval a échoué.
