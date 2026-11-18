# Membre 2 — Reranking et refus

Question centrale : **le score du cross-encoder sépare-t-il mieux que le score dense les questions avec et sans réponse ?**
Le membre 1 a montré que le meilleur score dense (bge-m3) des 6 questions sans réponse va de 0,37 à 0,58, alors que certaines questions avec réponse sont à 0,54 : un seuil dense ne sépare pas les deux cas.

## Ce qui est en place

| Étape | Fichier | Rôle |
|---|---|---|
| Reranker | `src/reranking/cross_encoder.py` | `CrossEncoderReranker` (Protocol `Reranker`) : `rerank()`, `should_refuse()`, `rerank_timed()` (latence en ms). transformers + torch, `AutoModelForSequenceClassification`, sigmoïde du logit, batch configurable, `max_length=512`, CPU, graine 42. Modèle chargé au premier appel. |
| Candidats | idem, `RERANKER_CANDIDATES` | `bge-v2-m3` = `BAAI/bge-reranker-v2-m3` (par défaut, compagnon de bge-m3) ; `mmarco-minilm` = `cross-encoder/mmarco-mMiniLMv2-L12-H384-v1` (plus léger, réaliste sur CPU) ; `lexical-test` = faux reranker sans modèle, pour les tests uniquement |
| Évaluation | `src/reranking/evaluation.py` | Rang au niveau page (réutilise `page_ranks` du membre 1) ; Hit@1, Hit@3, MRR par langue avant / après ; séparation des scores top-1 (min, max, moyenne, chevauchement, AUC) ; balayage de seuil (précision et rappel via `refusal_scores`, F1). Les analyses de score sont faites **sur le score dense et sur le score du cross-encoder**. |
| Script | `scripts/run_dev_reranking.py` | Index du membre 1 (réutilise `build_retriever`, `build_chunks`, `load_pages`), top-20 dense, reranking, tableaux dans `results/m2_reranking/` |
| Colab | `notebooks/m2_reranking_colab.ipynb` | Lancement GPU (bge-m3 + bge-v2-m3, 120:30), cache Hugging Face et index sur Drive, affichage des deux AUC et du chevauchement, téléchargement des résultats |
| Tests | `tests/test_reranking.py` | Sans téléchargement : tri, troncature, `stage="rerank"`, seuil de refus, rang au niveau page, AUC, balayage |

## Lancer

```bash
pip install -r requirements-ml.txt   # torch CPU suffit

# test rapide sans modèle
python -m scripts.run_dev_reranking --pack data/raw/handoff_membre1 \
    --retriever hashing-test --rerankers lexical-test

# vrais modèles
python -m scripts.run_dev_reranking --pack data/raw/handoff_membre1 \
    --retriever bge-m3 --rerankers bge-v2-m3 mmarco-minilm --chunk-configs 300:50 120:30

# reranking seul, sur les résultats déjà écrits par le membre 1
# (les lancer avec --k 20 : par défaut il n'écrit que 5 résultats par question)
python -m scripts.run_dev_reranking --pack data/raw/handoff_membre1 --rerankers bge-v2-m3 \
    --from-contract docs/results/dev_retrieval/<modele>__<config>/resultats_dev.jsonl

pytest tests/test_reranking.py
```

- **Index en cache** : `--index-dir` (défaut `data/index/bge-m3`, ignoré par git) contient un sous-dossier par découpage (`cs120_ov30/`…). L'index est rechargé sans réencoder tant que le corpus, le modèle et le découpage n'ont pas changé. Ce cache s'appuie sur `src/retrieval/service.py` du membre 1 (fusionné depuis `feature/retrieval`), qui indexe avec l'en-tête de contexte. Si le module est absent, le script se replie sur la construction en mémoire (sans cache, sans en-tête) et l'indique.
- **Sorties brutes** (`results/m2_reranking/`, ignoré par git) : un dossier par configuration avec `resultats_rerank.jsonl` (format `to_contract` + champ `refused`), `metrics.json`, `config.json`.
- **Sortie versionnée** : `comparaison.md` est aussi écrit dans `docs/results/m2_reranking/`, comme le fait le membre 1 sous `docs/results/`. Les lancements avec les faux modèles de test n'y écrivent pas.

## Résultats

_À remplir après le lancement avec les vrais modèles, à partir de `results/m2_reranking/comparaison.md`._

## Choix et limites

- **Le reranking ne peut améliorer que l'ordre, pas le rappel, sur le corpus actuel.** Avec 300:50, un chunk = une page, et le top-20 dense contient tout le corpus (6 pages). C'est une limite du corpus, pas du module. La configuration 120:30 donne plus de chunks, mais toujours sur 6 pages. Le gain attendu se lit donc sur Hit@1 et MRR.
- **MRR avant / après sur la même liste** : le cross-encoder réordonne les 20 passages denses, puis on évalue. Le pipeline n'en garde ensuite que `k=5`.
- **Pas de nDCG@5** : avec 6 pages, il n'est pas informatif (cf. `docs/m1_recherche.md`). Hit@1 et MRR font foi.
- **AUC plutôt qu'une comparaison de seuils** : le score dense (cosinus) et le score du cross-encoder (sigmoïde) n'ont pas la même échelle. L'AUC ne dépend d'aucun seuil, elle compare directement leur capacité de séparation.
- **Échantillon trop petit pour un seuil définitif** : 18 questions avec réponse et 6 sans réponse. Le seuil de meilleur F1 sur ces 24 questions est **provisoire** : une seule question déplace fortement précision et rappel. La calibration finale attend le jeu de test du membre 4. Ce jeu devra être séparé en une partie calibration et une partie test : calibrer et évaluer sur les mêmes questions surestime la qualité du refus.
- **Couverture de l'arabe de mMiniLM à vérifier.** La carte Hugging Face du modèle indique un entraînement sur mMARCO (MS MARCO traduit automatiquement), « traduit en 14 langues », sans les lister. L'arabe n'y est pas nommé. Selon les sources, l'arabe serait une langue zero-shot dans mMARCO, pas une langue d'entraînement multilingue. Les écarts AR–FR étant une métrique centrale du projet, les chiffres arabes de ce modèle sont à lire avec prudence (et ne portent de toute façon que sur 3 questions).
- **Pas de jina-reranker-v2** : il exige `trust_remote_code`, c'est-à-dire l'exécution de code distant. On l'évite tant qu'on n'en a pas besoin.
- **Latence** : mesurée sur CPU par question (top-20, batch 8), chargement du modèle exclu (un appel d'échauffement). bge-reranker-v2-m3 (~568 M paramètres) est nettement plus lent que mMiniLM (~118 M).
- **Aucun modèle dans le dépôt** : les poids vont dans le cache Hugging Face ; `models/*`, `data/raw/*` et `results/` sont ignorés par git.
- **⚠ Point de vigilance à lever : le refus est désactivé par défaut.** La fusion de `feature/retrieval` fixe `RERANK_THRESHOLD=0` dans `build_pipeline()` (`src/pipeline.py`, `.env.example`) : `should_refuse()` ne se déclenche jamais et l'assistant répond toujours, y compris quand la preuve manque. C'est le bon choix tant que le seuil n'est pas calibré, mais il faut le réactiver avant la démonstration : le refus (F03 du cahier des charges) est un **Must**. **Condition de levée** : un seuil calibré sur la partie calibration du jeu du membre 4, puis branché dans `build_pipeline()` avec `CrossEncoderReranker`.

## Changements de contrat proposés (non appliqués)

`src/common/schemas.py` et `src/common/interfaces.py` n'ont pas été modifiés. Propositions à discuter en PR dédiée :

1. **`Passage` perd le score dense après reranking.** `Passage` n'a qu'un champ `score` : `rerank()` le remplace par le score du cross-encoder, et le score dense disparaît. Il serait pourtant utile en aval (combinaison des deux scores pour le refus, diagnostic, affichage de la confiance). Proposition : un champ optionnel `dense_score: float | None = None`, ou `scores: dict[Stage, float] = {}`. En attendant, le script garde les deux listes côté évaluation.
2. **`EvalQuestion.gold_chunk_ids` est au niveau chunk**, alors que la vérité terrain DEV et l'évaluation sont au niveau page. Les identifiants de chunk changent avec la configuration de découpage. Proposition (déjà discutée avec le membre 4 pour le jeu de 90 questions) : `gold_pages: list[{doc_id, page}]`, vide si et seulement si `answerable` est faux.
3. ~~`MockReranker.threshold` attribut de classe~~ : réglé par le membre 1 (paramètre du constructeur depuis `feature/retrieval`). Le seuil réel sera celui de `CrossEncoderReranker`, fixé après calibration ; `src/pipeline.py` désactive aujourd'hui le refus (`RERANK_THRESHOLD=0`).
4. **`Chunk.context`** (ajouté par le membre 1) : la recherche dense indexe `context + texte`, le reranker ne lit que `chunk.text`. Asymétrie à mesurer : voir l'ablation en prochaine étape 2.

## Vérificateur de fidélité NLI (extension, non commencé)

Ne démarre qu'une fois le noyau chiffré (séparation des scores et Hit@1 / MRR avant / après sur Colab).

Choix validés :
- **Modèles** : `MoritzLaurer/mDeBERTa-v3-base-xnli-multilingual-nli-2mil7` en principal (0,3 Md paramètres, arabe explicitement dans les données d'entraînement, XNLI arabe 0,794 selon la carte) ; `MoritzLaurer/multilingual-MiniLMv2-L6-mnli-xnli` en second (0,1 Md, XNLI arabe 0,687 ; l'arabe n'est pas nommé dans ses données d'entraînement sur la carte). Écarté : `joeddav/xlm-roberta-large-xnli` (0,6 Md, entraîné sur le test XNLI, aucun chiffre par langue).
- **Ordre des étiquettes** lu dans `config.id2label`, jamais écrit en dur : il diffère d'un modèle à l'autre.
- **Jeu de contrôle** depuis `questions_reponses_dev.jsonl` : 18 paires positives (`evidence`, `expected_answer`) ; négatifs = réponse appariée à l'evidence d'une autre question, **seulement si le texte de l'evidence ET l'`intent_group` diffèrent** (DEV004 / DEV013 / DEV016 partagent la même evidence : ce seraient de faux négatifs). Les paires réponse EN / AR contre evidence FR sont gardées : c'est la situation réelle du projet.

À ne pas oublier :
- **Décalage de domaine.** Les modèles XNLI sont entraînés sur des paires de phrases courtes. Ici la prémisse est un passage entier et l'hypothèse une phrase générée : les scores annoncés sur XNLI peuvent ne pas tenir. **À vérifier, pas à supposer.**
- **Proxy, pas mesure de fidélité.** Le jeu de contrôle oppose `expected_answer` (réponses de référence, rédigées) à l'evidence, pas des réponses générées. Il valide la chaîne technique ; la vraie mesure de fidélité attendra les sorties du membre 3.

## Prochaines étapes

1. Lancer `bge-v2-m3` et `mmarco-minilm` sur les configurations 300:50 et 120:30, remplir la section Résultats et répondre à la question centrale (AUC dense vs cross-encoder, chevauchement).
2. **Ablation « reranker avec / sans en-tête de contexte ».** La recherche indexe `context + texte`, le reranker ne lit que `chunk.text`. Lancer le cross-encoder sur les deux entrées (même top-20 dense, 120:30) et comparer Hit@1, MRR et l'AUC de séparation. Hypothèse à tester : l'en-tête aide à désambiguïser les passages de formulaires, mais peut aussi gonfler le score de passages hors sujet de la même famille.
3. Analyser les erreurs par langue, surtout en arabe, et les questions dans la zone de chevauchement.
4. Si aucun score seul ne sépare bien : tester une règle combinant score dense et score du cross-encoder (nécessite le point 1 du contrat).
5. Calibrer le seuil sur la partie calibration du jeu du membre 4, évaluer le refus sur la partie test, puis réactiver le refus dans `build_pipeline()` (lève le point de vigilance F03).
6. Vérification de fidélité de la réponse générée (avec le membre 3).
