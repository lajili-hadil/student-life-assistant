# Récapitulatif Membre 2 : reranking et vérification de fidélité

Ce document résume mon travail. Les chiffres viennent de `docs/rapport_membre2.md` et des fichiers de `docs/results/reranking/`.

## 1. Résumé en 5 lignes

1. J'ai ajouté un **reranker** (cross-encoder `BAAI/bge-reranker-v2-m3`) après la recherche bge-m3 : il réordonne les passages trouvés.
2. Config retenue : **modèle de base, max_length 256**. Sur les questions DEV, le nDCG@5 passe de 0,918 à 0,938 et le reranker va plus vite qu'à 512 tokens.
3. Le **fine-tuning** du reranker (sur les paires approuvées) **n'apporte aucun gain** : c'est le passage à 256 tokens qui améliore les résultats.
4. J'ai **calibré un seuil de refus** sur le score du reranker (30 questions). Traduire la question en français est nécessaire pour avoir un seuil unique pour les trois langues.
5. J'ai construit un **vérificateur de fidélité NLI** (mDeBERTa), phrase par phrase. Je l'ai appliqué aux réponses de référence et aux réponses Qwen de Membre 3 : le contenu est fidèle à 81 %, mais les citations ne le sont qu'à 23 %.

## 2. Fichiers, rôle et commande

Tous les scripts se lancent **depuis la racine du dépôt** avec `python -m scripts.<nom>`, car ils importent `src.reranking`. Seuls `taux_phrases_soutenues.py` et `taux_citations_mouhib.py` ont des arguments (argparse). Les autres n'en ont pas : les chemins sont écrits en dur au début du fichier.

| Fichier | Rôle | Commande pour le lancer |
|---|---|---|
| `src/reranking/reranker.py` | Classe `Reranker` : cross-encoder `BAAI/bge-reranker-v2-m3`, `max_length=256`. Note chaque paire (question, titre + passage), ajoute `score_rerank` et trie les passages. | Module, pas de commande. Utilisation : `Reranker().rerank(question, passages)` |
| `src/reranking/fidelite.py` | Classe `VerificateurFidelite` : NLI `MoritzLaurer/mDeBERTa-v3-base-xnli-multilingual-nli-2mil7`. Découpe la réponse en phrases et les passages en fenêtres de 80 mots (pas de 40), puis donne à chaque phrase son meilleur score d'implication. `confiance` = minimum des phrases, sans les phrases d'absence (« ne précise pas »…). `confiance_brute` = minimum de toutes les phrases. | Module, pas de commande. Utilisation : `VerificateurFidelite().verifier(reponse, passages)` |
| `scripts/eval_reranker.py` | Hit@1 et MRR avant/après reranking sur les questions DEV (top-20 bge-m3, chunks 300:50), par langue, avec la latence. Écrit `resultats_rerank.jsonl`. | `python -m scripts.eval_reranker` |
| `scripts/ndcg_dev.py` | nDCG@5, R@5 et MRR sur les 18 questions DEV avec réponse : sans reranker, base 512, base 256, affiné 512, affiné 256. Il faut d'abord avoir `models/reranker_ft_final`. | `python -m scripts.ndcg_dev` (sortie gardée dans `ndcg_dev_final.txt`) |
| `scripts/ablation_dev.py` | Ablation Hit@1 / MRR : sans reranker, base, affiné (`models/reranker_ft_final`). | `python -m scripts.ablation_dev` |
| `scripts/finetune_reranker.py` | Fine-tuning reproductible (seed 42, 1 époque, lr 2e-5, batch 4, max_length 256). Données : `data/training/answer_terms_v1_2026-12-06`. Négatifs pris seulement dans les documents train de `split_manifest.json`, sans ceux qui contiennent la réponse ou un alias. Sauvegarde `models/reranker_ft_final`. | `python -m scripts.finetune_reranker` (journal gardé dans `finetune_final.log`) |
| `scripts/latence_reranker.py` | Latence p50/p95 du reranker sur 6 et 20 passages (CPU, après chauffe). | `python -m scripts.latence_reranker` (affichage seulement) |
| `scripts/latence_256.py` | Compare max_length 512 et 256 : Hit@1, MRR, p50, p95. | `python -m scripts.latence_256` (sortie gardée dans `latence_256.txt`) |
| `scripts/latence_top20_review.py` | Latence sur le vrai top-20 du corpus review (24 questions, `dev_review_k20`). | `python -m scripts.latence_top20_review` (affichage seulement) |
| `scripts/calibrer_seuil.py` | Seuil de refus sur le score top-1 du reranker, sans traduction (lot de calibration v1_r2, 30 questions), global et par langue. | `python -m scripts.calibrer_seuil` |
| `scripts/calibrer_seuil_traduction.py` | Même chose, mais les questions EN/AR sont d'abord traduites en français avec opus-mt (`Helsinki-NLP/opus-mt-en-fr`, `opus-mt-ar-fr`). | `python -m scripts.calibrer_seuil_traduction` |
| `scripts/calibrer_seuil_nllb.py` | Même chose avec la traduction NLLB (`facebook/nllb-200-distilled-600M`). Écrit `scores.jsonl` et `seuils.json`. | `python -m scripts.calibrer_seuil_nllb` |
| `scripts/calibrer_seuil_glossaire.py` | Reprend les traductions NLLB et corrige 6 termes universitaires avec un glossaire (ex. « projet de scellé » → « projet de fin d'études »). Il faut lancer `calibrer_seuil_nllb` avant. | `python -m scripts.calibrer_seuil_glossaire` |
| `scripts/courbes_pr_refus.py` | Trace la courbe précision/rappel du refus (TOUT, fr, en, ar) dans chaque dossier `calibration_v1_r2_PROVISOIRE*`. | `python -m scripts.courbes_pr_refus` |
| `scripts/inspecter_fidelite.py` | Détail NLI phrase par phrase pour les 5 questions DEV faibles (DEV006, 009, 010, 014, 017). | `python -m scripts.inspecter_fidelite` |
| `scripts/taux_phrases_soutenues.py` | Taux de phrases soutenues (implication ≥ seuil) sur le top-3 reranké, par langue. Sans `--reponses`, il teste les réponses de référence DEV. | `python -m scripts.taux_phrases_soutenues [--reponses FICHIER.jsonl] [--seuil 0.5] [--out docs/results/reranking/taux_phrases_soutenues.json]` |
| `scripts/taux_citations_mouhib.py` | Fidélité des réponses générées par Membre 3 : (1) phrase soutenue par le passage qu'elle cite [pN] ; (2) phrase soutenue par au moins un passage du top-k. Les réponses refusées sont exclues. | `python -m scripts.taux_citations_mouhib --reponses docs/results/generation/reponses_dev_qwen_prompt_v2.jsonl --out docs/results/reranking/taux_mouhib_qwen.json [--passages ...] [--k 5] [--seuil 0.5]` (`--reponses` et `--out` sont obligatoires) |

Aucun des fichiers demandés n'est absent.

## 3. Résultats clés

Rappel : les questions DEV sont peu nombreuses (18 avec réponse : 12 FR, 3 EN, 3 AR). Une question en arabe pèse donc 33 points. Ce ne sont pas des résultats de test final.

### 3.1 Reranker : config retenue = base, max_length 256

| Config | Hit@1 | MRR | nDCG@5 tout | nDCG@5 FR | nDCG@5 AR |
|---|---|---|---|---|---|
| Sans reranker | 0,778 | 0,889 | 0,918 | 0,877 | 1,000 |
| Base 512 | 0,722 | 0,852 | 0,890 | 0,866 | 0,877 |
| **Base 256 (retenue)** | **0,833** | **0,917** | **0,938** | **0,938** | 0,877 |

- EN : nDCG@5 = 1 dans toutes les configs. R@5 = 1 partout.
- À 512 tokens, le reranker est un peu moins bon que la recherche seule. À 256, il fait mieux, surtout en français (0,877 → 0,938).
- L'arabe recule (1,000 → 0,877) : le reranker déplace parfois un bon passage qui était déjà en tête.
- L'écart avec la recherche seule tient à 2 questions : il faudra le confirmer.

### 3.2 Fine-tuning : pas de gain

- Paires approuvées par Achref (PR #18) : 60 en train, 15 en validation, 294 exemples d'entraînement.
- Validation : Hit@1 0,40 → 0,40 ; MRR 0,625 → 0,647.
- nDCG@5 DEV (tout / fr / ar / en) :
  - base 256 : 0,938 / 0,938 / 0,877 / 1
  - affiné 256 : 0,931 / 0,928 / 0,877 / 1
  - affiné 512 : 0,903 / 0,917 / 0,754 (l'arabe baisse)
- Conclusion : le modèle affiné ne dépasse jamais le modèle de base. **Le gain vient de max_length 256, pas du fine-tuning.**
- Avant cela, il y a eu un fine-tuning pilote. Ses résultats ne sont pas interprétables : 119 négatifs sur 120 venaient de documents de test, de validation ou DEV.

### 3.3 Latence (CPU, après chauffe)

| Cas | p50 | p95 |
|---|---|---|
| 6 passages, 512 tokens | 5,6 s | 6,4 s |
| 20 passages, 512 tokens | 19,2 s | 21,0 s |
| **6 passages, 256 tokens** | **3,3 s** | **3,6 s** |
| Vrai top-20 du corpus review (24 questions, 256 tokens) | 9,7 s | 17,3 s |

Le temps augmente à peu près avec le nombre de passages (environ 1 s par passage à 512 tokens). Reranker 20 passages coûte environ 3 fois plus que 6. **En production, on reranke seulement un top-5/6.** Le GPU n'a pas été mesuré.

### 3.4 Seuil de refus et traduction (lot v1_r2 approuvé, 30 questions)

Règle : on refuse si le score top-1 du reranker est sous le seuil. Objectif : rappel des refus ≥ 80 %, avec la meilleure précision possible.

| Variante | Seuil global | Précision | Rappel |
|---|---|---|---|
| Sans traduction | 0,062 | 0,59 | 0,87 |
| Traduction opus-mt vers FR | 0,062 | 0,75 | 0,80 |
| Traduction NLLB vers FR | 0,042 | 0,71 | 0,80 |
| NLLB + glossaire arabe (*) | 0,042 | 0,92 | 0,80 |

(*) Le glossaire a été construit en regardant ces mêmes questions, donc ce résultat est trop optimiste.

- **FR** : seuil 0,564, précision 0,83, rappel 1,00.
- **EN** : sans traduction, les scores tombent presque à 0 (≈ 0,001). Traduire en français règle le problème.
- **AR** : même traduites, les questions avec réponse restent très basses (≤ 0,026). La cause est la traduction du vocabulaire universitaire (PFE traduit par « projet de scellé »), pas le reranker.
- À retenir : avec un seuil unique, il faut **traduire la question en français**, car les scores EN/AR ne sont pas comparables aux scores FR.

### 3.5 Vérification de fidélité (NLI)

**Test de contrôle** : une phrase soutenue obtient 0,996, une phrase non soutenue 0,0005.

**Réponses de référence DEV (top-3 reranké).** Deux mesures différentes :

| Mesure | FR | EN | AR | Tout | Source |
|---|---|---|---|---|---|
| Confiance moyenne par réponse, passage entier | 0,563 | 0,631 | 0,359 | – | rapport, section 5 |
| Confiance moyenne par réponse, fenêtres de 80 mots | 0,652 | 0,686 | 0,465 | – | rapport, section 5 |
| Part des phrases soutenues (implication ≥ 0,5) | 0,733 | 0,667 | 0,333 | 0,667 | `taux_phrases_soutenues_reference.json` |

- Les fenêtres de 80 mots aident dans les trois langues, car le modèle NLI gère mal les textes longs.
- L'arabe reste le plus faible. On est loin de la cible de 90 %, même sur des réponses de référence.
- **Phrases d'absence** (« ne précise pas »…) : elles sont maintenant exclues du minimum. DEV006 passe de 0,157 à 0,973. DEV010 ne change pas (0,005). Pour DEV009/014/017, le bon passage n'est pas dans le top-3 : c'est un problème de recherche, et le vérificateur a raison de refuser.

**Réponses générées par Membre 3 (Qwen2.5-7B, prompt v2)**, top-5, seuil 0,5 (`taux_mouhib_qwen.json`) :

| | FR | EN | AR | Tout |
|---|---|---|---|---|
| Réponses gardées | 12 | 4 | 4 | 20 (4 refus exclus) |
| Phrases | 13 | 8 | 5 | 26 |
| (1) soutenue par le passage cité | 0,385 | 0,125 | 0,000 | 0,231 |
| (2) soutenue par au moins un passage du top-5 | 1,000 | 0,625 | 0,600 | 0,808 |

- Le contenu est globalement fidèle (81 %), mais les citations le sont peu : 13 réponses sur 20 n'ont aucun marqueur [pN].
- DEV023 (AR) passe au chinois au milieu de la réponse.
- DEV022 aurait dû être refusée (la procédure n'est pas dans les documents), mais elle reçoit une réponse.

## 4. Où sont les sorties

| Dossier ou fichier | Contenu |
|---|---|
| `docs/rapport_membre2.md` | Rapport complet, avec les analyses |
| `docs/results/reranking/bge-reranker-v2-m3__cs300/resultats_rerank.jsonl` | Passages rerankés pour les 24 questions DEV (sortie de `eval_reranker`, utilisée par les scripts NLI) |
| `docs/results/reranking/ndcg_dev_final.txt` | nDCG@5 / R@5 / MRR : sans, base 512/256, affiné 512/256 |
| `docs/results/reranking/latence_256.txt` | Comparaison 512 / 256 : Hit@1, MRR, latence |
| `docs/results/reranking/finetune_final.log` | Journal du fine-tuning final |
| `docs/results/reranking/calibration_v1_r2_PROVISOIRE/` | Seuil sans traduction : `calibration.json` + `courbe_pr_refus.png` |
| `docs/results/reranking/calibration_v1_r2_PROVISOIRE_traduction/` | Seuil avec opus-mt : `calibration.json` + courbe |
| `docs/results/reranking/calibration_v1_r2_PROVISOIRE_nllb/` | Seuil avec NLLB : `scores.jsonl`, `seuils.json` + courbe |
| `docs/results/reranking/calibration_v1_r2_PROVISOIRE_nllb_glossaire/` | Seuil avec NLLB + glossaire : `scores.jsonl`, `seuils.json` + courbe |
| `docs/results/reranking/fidelite_faibles.json` | Détail NLI des 5 questions faibles |
| `docs/results/reranking/taux_phrases_soutenues_reference.json` | Taux de phrases soutenues sur les réponses de référence |
| `docs/results/reranking/taux_mouhib_qwen.json` | Fidélité des réponses Qwen de Membre 3 |
| `models/reranker_ft_final/` | Modèle affiné (local, non retenu) |

Le suffixe `_PROVISOIRE` est resté dans les noms de dossiers. La relance sur le lot approuvé donne pourtant les mêmes résultats.

## 5. Limites et suite

**Limites**
- Peu de questions : 18 questions DEV avec réponse, et 10 questions par langue pour le seuil. Aucun écart n'est significatif. Il faut confirmer sur le jeu de test de Membre 4.
- **Arabe** : c'est le point faible partout (reranker, seuil de refus, NLI). Pistes : une meilleure traduction, ou un seuil dédié.
- Le glossaire arabe est biaisé : il a été construit sur les questions de calibration.
- Le fine-tuning manque de données (60 paires train) et n'apporte pas de gain.
- La latence est mesurée sur CPU seulement.
- Le NLI reste loin de 90 %. Il rate les phrases qui reformulent ou combinent plusieurs passages. La détection des phrases d'absence repose sur un motif de mots et peut manquer des formulations : une piste serait un petit classifieur de phrases méta.

**Suite**
- **Évaluer les autres modèles et prompts de Membre 3** avec le même script, sans rien modifier :
  ```
  python -m scripts.taux_citations_mouhib --reponses docs/results/generation/<fichier_du_modele>.jsonl --out docs/results/reranking/taux_<modele>.json
  ```
  Puis ajouter une ligne par modèle au tableau de la section 3.5.
- Relancer les mesures sur le jeu de test final de Membre 4.
- Refaire le fine-tuning si plus de paires validées arrivent.

## 6. Expliquer mon travail à l'oral en 2 minutes

> « Dans notre assistant, Membre 1 trouve des passages avec la recherche bge-m3, et Membre 3 génère la réponse. Mon rôle se place entre les deux, puis juste après la génération.
>
> **D'abord, le reranking.** La recherche rapide ramène des passages, mais pas toujours dans le bon ordre. J'ai ajouté un cross-encoder multilingue, bge-reranker-v2-m3, qui relit chaque paire question-passage et les reclasse. Une découverte : en coupant les passages à 256 tokens au lieu de 512, le reranker devient meilleur et plus rapide. Le nDCG@5 passe de 0,918 à 0,938, surtout grâce au français, et la latence tombe à 3,6 secondes au p95 pour 6 passages. J'ai aussi essayé un fine-tuning du reranker : pas de gain. Je garde donc le modèle de base.
>
> **Ensuite, le refus.** Quand la réponse n'est pas dans les documents, l'assistant doit le dire. J'ai calibré un seuil sur le score du reranker. J'ai vu que les scores anglais et arabes s'effondrent si on ne traduit pas la question en français. Avec la traduction, on garde 80 % de rappel sur les refus avec 75 % de précision. L'arabe reste difficile, car le traducteur traduit mal le vocabulaire universitaire, par exemple "PFE".
>
> **Enfin, la fidélité.** J'ai construit un vérificateur NLI qui contrôle chaque phrase de la réponse contre les passages. Sur les réponses de Qwen, 81 % des phrases sont soutenues par les documents, mais seulement 23 % par le passage qu'elles citent. Le contenu est donc plutôt fiable, mais les citations doivent être améliorées.
>
> **Limites** : peu de questions de développement, et l'arabe est le point faible. La suite : appliquer le même script aux autres modèles de Membre 3. »
