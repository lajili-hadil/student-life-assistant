# Membre 1 — Recherche : baseline

## Ce qui est en place

| Étape | Fichier | Rôle |
|---|---|---|
| Chargement | `src/ingestion/loader.py` | Lit `manifest.json` et `pages.jsonl` du pack ; n'indexe que les sources `index_default: true` (DOC002, DOC003 ; DOC001 archivé) |
| Nettoyage | `src/ingestion/cleaning.py` | Retire les en-têtes et pieds de page répétés, réduit les pointillés des formulaires, garde les lignes |
| Chunking | `src/ingestion/chunking.py` | Découpe par blocs (étapes numérotées, puces, rubriques), jamais à cheval sur deux pages ; `chunk_id` = `DOC002:p3:c01` ; métadonnées du manifest conservées |
| Embeddings | `src/retrieval/embedders.py` | Candidats `e5-small/base/large` (préfixes `query:` / `passage:`) et `bge-m3` |
| Recherche | `src/retrieval/retriever.py` | `DenseRetriever` (index numpy, cosinus) et `BM25Retriever` ; sortie au format du contrat via `to_contract()` |
| Hybride | `src/retrieval/hybrid.py` | Fusion dense + BM25 par Reciprocal Rank Fusion ; BM25 ignoré quand il ne trouve aucun mot commun (questions AR sur pages FR) |
| Évaluation | `src/evaluation/retrieval_eval.py` | Hit@1, Hit@3, Hit@k, MRR par langue ; scores top-1 avec / sans réponse ; latence |
| Script | `scripts/run_dev_retrieval.py` | Lance plusieurs modèles × tailles de chunks et produit `comparaison.md` |
| Colab | `notebooks/m1_baseline_retrieval_colab.ipynb` | Exécution sur GPU des vrais modèles |

## Lancer

```bash
# données du membre 4, non versionnées
unzip PACK_MEMBRE_1.zip -d data/raw

# test rapide sans modèle
python -m scripts.run_dev_retrieval --pack data/raw/handoff_membre1 --models bm25

# comparaison (GPU) : pip install -r requirements-ml.txt
python -m scripts.run_dev_retrieval --pack data/raw/handoff_membre1 \
    --models bm25 e5-base bge-m3 --chunk-configs 300:50 120:30 60:15
```

## Utiliser la vraie recherche dans le pipeline et l'API

Par défaut (`RETRIEVER=mock`), tout reste simulé : la CI et l'interface marchent sans modèle.
Pour la vraie recherche, dans `.env` :

```
RETRIEVER=dense
CORPUS_DIR=data/raw/handoff_membre1
EMBEDDING_MODEL=bge-m3
INDEX_DIR=data/index/bge-m3
```

- `src/retrieval/service.py` : `build_retriever()` construit l'index une fois, le sauvegarde dans `INDEX_DIR` et le recharge aux démarrages suivants ; il est reconstruit automatiquement si le corpus, le modèle ou le découpage changent.
- `python -m scripts.build_index --corpus ... --out data/index/bge-m3 --question "..."` : préconstruire l'index et tester une question.
- `POST /api/chat` renvoie alors de vrais passages, avec titre, page et URL du PDF dans `sources`.
- Reranker et générateur restent simulés (membres 2 et 3) ; le refus du reranker simulé est désactivé (`RERANK_THRESHOLD=0`), car le score de recherche ne sépare pas les questions sans réponse.
- Modèle affiné : `EMBEDDING_MODEL_PATH=models/<run>` (préfixes de `EMBEDDING_MODEL` conservés).

Pour les membres 2 et 3, en Python :

```python
from src.retrieval.service import build_retriever
retriever = build_retriever("data/raw/handoff_membre1", index_dir="data/index/bge-m3")
passages = retriever.retrieve("ما هي الوثائق المطلوبة بعد التربص؟", k=20)  # list[Passage]
```

## Choix et limites

- **Pas de filtre sur la langue** : une question en arabe ou en anglais doit retrouver des pages en français.
- **Taille des chunks en mots**, pas en tokens du modèle. Les pages font 120 à 240 mots une fois nettoyées : avec 300:50, un chunk = une page. Les tailles plus petites sont là pour comparer.
- **Hit@5 n'est pas informatif aujourd'hui** : avec 6 pages, 5 résultats couvrent presque tout le corpus (BM25 obtient Hit@5 = 1 en arabe sans comprendre la question). Les décisions se prennent sur Hit@1 et MRR, en gardant à l'esprit que le hasard donne Hit@1 ≈ 0,17.
- **Échantillon minuscule** : 18 questions avec réponse (12 FR, 3 EN, 3 AR). Une différence de 1 question en arabe = 33 points. Rien de significatif avant le test humain du membre 4.
- **Vérité terrain au niveau page**, pas au niveau chunk.
- **Pas de seuil de refus** : les 6 questions sans réponse servent seulement à observer l'écart de score avec les questions qui en ont une. Le score de similarité n'est pas une probabilité.
- **Index en mémoire** : pgvector sera branché avec le membre 5 quand le corpus grandira.
- **Titre de contexte** (`Chunk.context`) : famille du document + titre de la page, ajouté devant le passage pour l'indexation seulement (le texte affiché et cité n'est pas modifié). Objectif : distinguer stage d'été et PFE, dont les procédures ont presque le même texte, et aider les pages formulaires. Option `--context non oui` du script pour comparer.

## Fine-tuning contrastif

`training/embeddings/` — prêt, en attente des paires du membre 4.

| Étape | Choix |
|---|---|
| Données | Format du membre 4 (`source_id`, `page`, `evidence`, `intent_group`) ; le passage positif est retrouvé automatiquement à partir de l'evidence |
| Séparation | Train / validation par `intent_group` : les traductions d'une même question restent du même côté. Les 24 DEV ne servent jamais à l'entraînement |
| Négatifs difficiles | Extraits avec le modèle de base. Sont écartés : les chunks de la même page et les quasi-doublons du positif (Jaccard ≥ 0,5). Sur le corpus actuel, les passages stage / PFE équivalents ont un Jaccard de 0,73 à 0,99, les autres ≤ 0,28 |
| Perte | MultipleNegativesRankingLoss (InfoNCE), batch sampler sans doublons |
| Hyperparamètres par défaut | 2 époques, lr 1e-5, batch 16, max_seq_length 256, warmup 10 % |
| Sorties | Modèle dans `models/` (non versionné), rapport avant / après dans `docs/results/finetune/` |

Limite connue : écarter les quasi-doublons supprime aussi le seul négatif qui aiderait à distinguer les étapes propres au stage (ex. documents à remettre après le stage, absents de la procédure PFE).

`--smoke` génère des paires factices pour tester le script : ses chiffres ne sont pas des résultats.

## Prochaines étapes

1. Lancer la comparaison `e5-base` / `bge-m3` sur Colab et analyser les erreurs, surtout en arabe.
2. Recherche hybride : comparer `bge-m3` et `hybrid:bge-m3` sur Colab.
3. Dès que le membre 4 livre les paires : lancer le fine-tuning (notebook, section 7) et comparer avant / après par langue.
