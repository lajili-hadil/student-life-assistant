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

## Corpus du membre 4 (PR #6)

Le code lit directement `data/` : `--pack data`.

| Point | Comportement |
|---|---|
| Snapshots | `core` = DOC002/DOC003 (`ESPRIM-core-…`) ; `review` = corpus étendu (`ESPRIM-review-…`, 20 sources). Option `--snapshot` / variable `CORPUS_SNAPSHOT`. Sans snapshot : sources `index_default`. Jamais `include_archived` pour la production |
| Choix automatique | Les questions portent un `corpus_id` : le script indexe le snapshot correspondant (DEV → `core`, paires synthétiques → `review`) |
| Pages non exploitables | `content_usable: false` ignorées |
| Plans d'études Excel (DOC005) | Une ligne lisible par module (« UE : … ; Module : … ; ECTS : … »), groupée par feuille et semestre ; colonnes sans en-tête ignorées ; libellé d'UE coupé sur deux lignes recollé ; lignes « Total du semestre » gardées ; aucun semestre inventé. Une ligne n'est jamais coupée |
| Plans prépa (images transcrites) | Même traitement : « matière : … ; coefficient : … », cellules vides omises |
| Règlement (DOC004) | Lignes très longues coupées aux « Article N – », puis aux fins de phrase |
| En-têtes / pieds de page | Détectés par document, en haut et en bas des pages PDF seulement ; le papier à en-tête commun à 3 documents de plusieurs pages est retiré. Images, Excel et web ne sont pas nettoyés |
| Titre de contexte | Titre du document (manifest) + titre de page : distingue « Stage de perfectionnement » et « Demande et proposition PFE », qui ont la même famille |
| Citations | `Chunk.title`, `locator_kind`, `locator` (ex. feuille `4CC`, plage) jusqu'à `Citation` : pour Excel, afficher la feuille, pas une « page » |
| Questions | Format v2 (`qid`, `gold_pages` multiples) et v1 acceptés |
| Évaluation | `predictions_m4.jsonl` au format de l'évaluateur du membre 4 (`qid`, `corpus_id`, `results`). Sans `refused` : la recherche seule ne refuse pas |
| Fine-tuning | Paires v2 (`gold_pages`, `evidence`, `split`) ; split train / validation du membre 4 respecté ; négatifs pris hors des pages gold ; **paires non relues refusées** (`approved_for_training=false`) sauf `--include-unapproved`, marqué non publiable dans le rapport. Les questions DEV restent évaluées sur leur corpus `core` |

Vérifications sur les données de la PR #6 : 195 chunks (taille 120) sur le snapshot `review` ; les 75 paires synthétiques retrouvent toutes un passage positif qui contient le terme attendu (66 contiennent la citation mot pour mot ; 9 citations commencent au milieu d'un mot) ; l'évaluateur du membre 4 accepte les prédictions DEV.

Limites : les 24 DEV ne couvrent que `core`. Sur `review`, le seul jeu disponible pour M1 est la validation synthétique (15 questions, DOC013), non relue. Les 30 questions de calibration servent au seuil de Wiem et les 90 au test final : ni l'un ni l'autre ne doit servir à régler la recherche.

## Configuration retenue (24 novembre)

| Choix | Valeur | Justification |
|---|---|---|
| Corpus de production | `review` (20 sources du membre 4) | Décision d'équipe : l'assistant doit répondre au-delà du stage et du PFE |
| Modèle | bge-m3 | Seul modèle à retrouver toutes les questions arabes du DEV en première position (Recall@1 AR 1,000 ; BM25 0,000) |
| Taille des passages | 300 mots, chevauchement 50 | Meilleur résultat sur DEV (Recall@1 0,778, MRR 0,889 ; 0,611 et 0,782 avec 120 mots) |

Limites : ces choix reposent sur 18 questions du corpus `core`. Aucun jeu fiable n'existe encore sur `review` (la validation synthétique est trop facile, la calibration sert au seuil du membre 2, les 90 questions au test final). À confirmer sur le test humain.

## Utiliser la vraie recherche dans le pipeline et l'API

Par défaut (`RETRIEVER=mock`), tout reste simulé : la CI et l'interface marchent sans modèle.
Pour la vraie recherche, dans `.env` :

```
RETRIEVER=dense
CORPUS_DIR=data
CORPUS_SNAPSHOT=review
EMBEDDING_MODEL=bge-m3
INDEX_DIR=data/index/bge-m3-review
```

- `src/retrieval/service.py` : `build_retriever()` construit l'index une fois, le sauvegarde dans `INDEX_DIR` et le recharge aux démarrages suivants ; il est reconstruit automatiquement si le corpus, le modèle ou le découpage changent.
- `python -m scripts.build_index --corpus data --out data/index/bge-m3-review --question "..."` : préconstruire l'index (snapshot `review` par défaut) et tester une question.
- `POST /api/chat` renvoie alors de vrais passages, avec titre, page et URL du PDF dans `sources`.
- Reranker et générateur restent simulés (membres 2 et 3) ; le refus du reranker simulé est désactivé (`RERANK_THRESHOLD=0`), car le score de recherche ne sépare pas les questions sans réponse.
- Modèle affiné : `EMBEDDING_MODEL_PATH=models/<run>` (préfixes de `EMBEDDING_MODEL` conservés).

Pour les membres 2 et 3, en Python :

```python
from src.retrieval.service import build_retriever
retriever = build_retriever("data", snapshot="review", index_dir="data/index/bge-m3-review")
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

`training/embeddings/` — exécuté le 6 décembre sur les 75 paires approuvées par le membre 4 (PR #18) : `data/training/answer_terms_v1_2026-12-06/`. Les fichiers à la racine de `data/training/` restent non approuvés : toujours pointer vers ce dossier.

| Étape | Choix |
|---|---|
| Données | Format du membre 4 (`gold_pages`, `evidence`, `expected_term`, `answer_aliases`, `split`) ; le passage positif est retrouvé automatiquement à partir de l'evidence ; seules les paires `approved_for_training=true` sont utilisées |
| Séparation | Split du membre 4 quand il est fourni (60 train sur DOC009–DOC012, 15 validation sur DOC013), sinon par `intent_group` : les traductions d'une même question restent du même côté. Les 24 DEV ne servent jamais à l'entraînement |
| Négatifs difficiles | Extraits avec le modèle de base. Sont écartés : les chunks de la même page, les quasi-doublons du positif (Jaccard ≥ 0,5) et tout passage qui contient le terme-réponse (`expected_term`) ou l'un de ses alias (`answer_aliases`, ex. « apprentissage automatique » pour « machine learning »), en mot entier, sans tenir compte de la casse ni des accents. Sur les paires du membre 4, 39 sur 75 ont leur terme-réponse aussi dans les plans Excel (DOC005, ex. Java, UML, DevOps) : sans ce filtre, ces passages pourraient servir de négatifs alors qu'ils répondent à la question. Sur le corpus actuel, les passages stage / PFE équivalents ont un Jaccard de 0,73 à 0,99, les autres ≤ 0,28 |
| Sources des négatifs | Uniquement la partition **train** du membre 4 (`data/evaluation/split_manifest.json` : DOC009–DOC012), jamais un document de test, de validation ou de DEV (`--negative-partition train`, défaut). La politique `negative_source_policy` d'une paire (liste fermée, source positive exclue) est aussi appliquée. Si `split_manifest.json` est absent ou sa partition train vide, l'entraînement s'arrête avant de charger le modèle (l'accès à tout le corpus exige `--negative-partition all`). Les sources des exemples placés en validation par `split_examples` sont exclues des négatifs, pour qu'aucune brochure de validation n'apparaisse dans l'entraînement. Mesure sur les 60 paires synthétiques d'entraînement : sans ce filtre, 119 négatifs sur 120 venaient de sources hors train ; avec, 0. Le rapport d'entraînement indique les sources autorisées et `rejected_source_policy` |
| Perte | MultipleNegativesRankingLoss (InfoNCE), batch sampler sans doublons |
| Hyperparamètres par défaut | 2 époques, lr 1e-5, batch 16, max_seq_length 512, warmup 10 % |
| Sorties | Modèle dans `models/` (non versionné), rapport avant / après dans `docs/results/finetune/` |

Limite connue : écarter les quasi-doublons supprime aussi le seul négatif qui aiderait à distinguer les étapes propres au stage (ex. documents à remettre après le stage, absents de la procédure PFE).

`--smoke` génère des paires factices pour tester le script : ses chiffres ne sont pas des résultats.

### Résultats (6 décembre, bge-m3, GPU T4, corpus review, passages de 300 mots)

| Run | max_seq_length | Recall@1 validation (15) | MRR validation | Recall@1 DEV (18) | MRR DEV |
|---|---|---|---|---|---|
| bge-m3 de base | 512 | 0,667 | 0,689 | 0,778 | 0,889 |
| **affiné, 2 époques** | 512 | 0,667 | 0,713 | 0,778 | 0,889 |
| bge-m3 de base | 256 | 0,600 | 0,622 | 0,722 | 0,852 |
| affiné, 2 époques | 256 | 0,467 | 0,550 | 0,722 | 0,852 |

Rapports : `docs/results/finetune/bge-m3-ft-20261206-2050/` (512) et `bge-m3-ft-20261206-2043/` (256). Dans les deux runs : 60 négatifs difficiles, tous dans DOC009–DOC012, aucun ne contenant la réponse ; DOC013 (validation) exclu.

- **Pas de gain mesurable** : Recall@1 inchangé sur la validation et sur DEV ; MRR +0,024 et une question gagnée au rang 5, dans le bruit de 15 questions. 60 paires sur 4 brochures d'une page donnent 8 pas d'entraînement : trop peu pour modifier bge-m3.
- **Troncature** : avec 256 tokens, les passages de 300 mots (~400–500 tokens) sont coupés ; le modèle de base perd déjà une question sur DEV et l'affinage dégrade la validation (−2 questions). La valeur par défaut est passée à 512.
- **Décision** : bge-m3 de base est conservé dans l'application. Un nouvel essai demanderait beaucoup plus de paires, sur plus de documents (règlement, plans d'études), sans recouvrement avec le test.
- Aucun réglage supplémentaire (lr, époques) n'a été cherché : avec 15 questions de validation, ce serait du sur-ajustement.

## Corpus review : analyse d'erreurs et preuves acceptées (7 décembre)

Sur le corpus review (115 passages), 7 des 18 questions DEV avec réponse ont une autre page au rang 1. Le passage classé premier a été lu pour chacune :

- 3 cas répondent à la question : DOC002 p. 2 pour DEV001 et DEV004, CAP001 pour DEV006.
- 4 sont de vraies erreurs (DEV007, DEV008, DEV011, DEV018). Dans les 4 cas, la bonne page est au rang 2 ou 3, donc le reranker peut les corriger.

Décision du membre 4 :

- DOC002 p. 2 est acceptée comme page alternative pour DEV001 et DEV004 ;
- CAP001 n'est pas retenue (contexte et provenance incertains) ;
- DOC003 p. 1 n'est pas retenue pour DEV007 (PFE, et non stage d'été).

Les annotations sont versionnées à part, dans `data/evaluation/dev/review/`. Le tableau suivant est calculé sur les mêmes prédictions (`scripts/compare_gold_versions.py`) :

| Annotations (24 questions, 18 avec réponse) | Hit@1 | Hit@3 | MRR@10 | Recall@1 (évaluateur) |
|---|---:|---:|---:|---:|
| Avant | 0,611 | 1,000 | 0,796 | 0,611 |
| Après | 0,722 | 1,000 | 0,852 | 0,667 |

C'est une correction des preuves acceptées, pas une amélioration du modèle. Le recall de l'évaluateur compte la part des pages gold trouvées : avec deux pages alternatives, une réussite au rang 1 n'y vaut que 0,5.

## Pré-tri de la banque de 1 200 questions (7 décembre)

`scripts/scan_question_bank.py` propose, pour chaque question de la banque, les pages les plus proches. Les résultats sont dans `docs/results/question_bank_scan/`. Ce sont des propositions de relecture, pas une vérité terrain. Constats :

- le score ne sépare pas les étiquettes fournies (médianes 0,549 / 0,515 / 0,533), donc le refus ne peut pas reposer sur ce score ;
- les catégories vie étudiante, questions générales, emploi du temps et services sont mal couvertes ;
- DOC006 est classé premier pour 236 questions, y compris hors sujet ;
- l'arabe est moins bien servi (médiane 0,511 contre 0,553 en français).

Le lot de 40 questions à annoter qui fait référence est celui du membre 4 (`docs/membre4/hadil_followup_2026-12-07/`).

## Reformulation des questions de suivi (9 décembre)

Mesurée sur le jeu de suivi DEV de M4 (diagnostic provisoire, bge-m3 ; détails dans la décision 0003). Sur le corpus review, pour les 9 suivis, Hit@1 vaut 0,444 avec la question brute, 0,333 avec `rewrite_query` (M3) et 0,889 avec une question autonome de référence. La reformulation actuelle (ajout de la question précédente) dégrade la recherche, y compris sur les questions autonomes détectées à tort comme des suites. Recommandation : ne pas la brancher telle quelle ; une reformulation en question autonome aurait un fort potentiel.

## Prochaines étapes

1. Mesurer une reformulation en question autonome (LLM) sur le jeu de suivi avec `scripts/m1_followup_ablation.py`, avant tout branchement.
2. Réévaluer la recherche sur le test humain final (90 questions) quand le membre 4 le livre.
3. Un nouveau fine-tuning n'a de sens qu'avec beaucoup plus de paires, sur plus de documents.
