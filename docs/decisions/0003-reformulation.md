# 0003 — Place de la reformulation dans le pipeline

**Statut :** validé par M3 et M1 — en attente de M5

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

## Validation M1 (8 décembre 2026)

- D'accord sur le principe : la recherche doit recevoir la question effective. Sinon, une question de suivi ne retrouve pas le bon passage. `Retriever.retrieve` n'a pas besoin de changer : il reçoit simplement `effective_query`.
- Dans `src/pipeline.py`, la recherche utilise toujours la question brute. Le branchement (point 2) reste à faire par M5.
- Le gain n'est pas encore mesuré. Les jeux DEV, calibration et validation ne contiennent pas de questions de suivi avec historique. Pour l'ablation avec / sans reformulation (Hit@1, MRR), il faut un petit jeu de conversations à deux tours, annoté par M4 (question initiale, question de suivi, pages attendues). M1 lancera la mesure dès que ce jeu existera.
- Point d'attention : la reformulation actuelle ajoute « — contexte : <question précédente> » à la requête. Avec bge-m3, ce texte ajouté peut aussi déplacer la recherche vers le document de la question précédente. L'ablation doit donc aussi vérifier que les questions qui ne sont pas des suites ne se dégradent pas.

## Mesure M1 (9 décembre 2026)

Le jeu de suivi DEV de M4 (`data/evaluation/conversation/dev_followup_v1/`) compte 18 cas : 9 suivis avec réponse, 6 contrôles indépendants et 3 refus exclus. Il est en revue humaine, donc ces chiffres sont un **diagnostic provisoire** (`scripts/m1_followup_ablation.py`, bge-m3, 300/50, k=20, `docs/results/followup_ablation/`). On compare trois requêtes :

- la question **brute** ;
- la question **reformulée** par `rewrite_query` (M3) ;
- la **référence** autonome écrite par M4, qui sert de borne haute.

| Corpus | Groupe | Brute Hit@1 / MRR | Reformulée Hit@1 / MRR | Référence Hit@1 / MRR |
|---|---|---|---|---|
| core | suivis (9) | 0,667 / 0,833 | 0,556 / 0,759 | 0,889 / 0,944 |
| core | contrôles (6) | 0,667 / 0,833 | 0,500 / 0,722 | 0,667 / 0,833 |
| review | suivis (9) | 0,444 / 0,667 | 0,333 / 0,639 | 0,889 / 0,944 |
| review | contrôles (6) | 0,667 / 0,833 | 0,500 / 0,722 | 0,667 / 0,833 |

Constats :

- **La reformulation actuelle dégrade la recherche**, sur les suivis comme sur les contrôles. Le suffixe « — contexte : <question précédente> » attire bge-m3 vers la page de la question précédente. Exemple : pour le cas 001 (« Et qui remplit mes informations ? »), le rang de la bonne page passe de 1 à 2 dans les trois langues, au profit de DOC002 p.3 (la question précédente).
- **Faux positifs du détecteur de suivi** : les questions autonomes commençant par « Pour… » ou « بالنسبة… » (cas 006 FR et AR) sont modifiées, et leur rang se dégrade.
- **Une bonne reformulation apporterait un gain net.** La référence autonome atteint Hit@1 0,889 sur les suivis (0,444 en brut sur review), sans dégrader les contrôles.

**Recommandation M1 :** ne pas brancher `rewrite_query` dans sa forme actuelle. La recherche doit garder la question brute tant qu'une reformulation produisant une **question autonome** (par exemple avec le LLM, seulement quand la question est une suite) n'a pas été mesurée sur ce jeu avec le même script. Ces chiffres portent sur six scénarios déclinés en trois langues : ce sont des tendances, pas une preuve statistique.
