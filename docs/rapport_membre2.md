# Membre 2 : Reranking et vérification de fidélité

## 1. Reranker cross-encoder
Reranker multilingue intégré après la recherche bge-m3 (chunks 300:50). Configuration retenue : modèle de base, max_length 256.

| Config | Hit@1 | MRR | nDCG@5 tout | nDCG@5 FR | nDCG@5 AR |
|---|---|---|---|---|---|
| Sans reranker | 0,778 | 0,889 | 0,918 | 0,877 | 1,000 |
| Base 512 | 0,722 | 0,852 | 0,890 | 0,866 | 0,877 |
| Base 256 | 0,833 | 0,917 | 0,938 | 0,938 | 0,877 |
| Affiné (pilote) | 0,722 | 0,843 | 0,883 | 0,886 | 0,754 |

EN : nDCG@5 = 1 partout ; R@5 = 1 partout.

**Analyse.** Avec 512 tokens, le reranker dégrade légèrement la recherche seule (nDCG@5 0,918 → 0,890). Avec 256 tokens, il l'améliore (0,938), surtout en français (0,877 → 0,938), et il est plus rapide. Une explication possible : avec des passages plus courts, le modèle se concentre sur le début du passage, où se trouve souvent l'information utile. L'arabe recule (1,000 → 0,877) : le reranker déplace parfois un bon passage déjà en tête. Le fine-tuning pilote n'aide pas, faute de données validées (60 paires provisoires). DEV = 18 questions : l'écart de 256 sur la recherche seule tient à 2 questions, à confirmer.

## 2. Fine-tuning
Script reproductible scripts/finetune_reranker.py (seed 42, 1 époque). Pilote sur 60 paires provisoires : pas de gain (val Hit@1 0,4 → 0,4 ; MRR 0,625 → 0,586), et l'arabe régresse. **Biais du pilote :** d'après le membre 1, 119 négatifs sur 120 de l'ancien échantillonnage venaient de documents de test, de validation ou de DEV. Les résultats du pilote ne sont donc pas interprétables. Pour le fine-tuning final, les négatifs seront tirés uniquement de la partition train (DOC009 à DOC012, split_manifest.json), en excluant ceux qui contiennent la réponse ou un de ses alias. Fine-tuning final en attente des données validées.

**Fine-tuning final (paires approuvées par Achref, PR #18, 60 train / 15 val, négatifs limités à DOC009–DOC012 sans alias de réponse).** Validation : Hit@1 0,40 → 0,40, MRR 0,625 → 0,647. DEV nDCG@5 tout/fr/ar/en : base 256 0,938/0,938/0,877/1 ; affiné 0,931/0,928/0,877/1. À 512 : base 0,890/0,866/0,877, affiné 0,903/0,917/0,754. L'affiné ne dépasse pas la base. À 512, il dégrade l'arabe comme le pilote (0,754) ; à 256, l'arabe reste à 0,877. Le gain vient donc de max_length 256, pas du fine-tuning. Config retenue : modèle de base, max_length 256.

## 3. Latence (CPU, après chauffe)
| Passages | p50 | p95 |
|---|---|---|
| 6 | 5,6 s | 6,4 s |
| 20 | 19,2 s | 21,0 s |
| 6, max_length 256 | 3,3 s | 3,6 s |

**Analyse.** Le coût croît à peu près linéairement avec le nombre de passages (environ 1 s par passage sur CPU). Reranker 20 passages (p95 21 s) n'est pas acceptable pour un assistant interactif. Avec 6 passages et 256 tokens (p95 3,6 s), le coût reste raisonnable, et c'est aussi la meilleure configuration en qualité. Sur GPU, ces temps seraient nettement plus courts (non mesuré).

**Top-20 réel (corpus review, PR #19 d'Hadil, 24 questions, 20 passages distincts, max_length 256).** p50 9,7 s, p95 17,3 s. Reranker 20 passages coûte environ 3 fois plus que 6 passages : en production, on garde un top-5/6 à reranker.

## 4. Seuil de refus (lot v1_r2 approuvé le 5 décembre 2026, 30 questions)
Objectif : rappel des refus ≥ 80 %, meilleure précision.

| Variante | Seuil global | Précision | Rappel |
|---|---|---|---|
| Sans traduction | 0,062 | 0,59 | 0,87 |
| Traduction opus-mt vers FR | 0,062 | 0,75 | 0,80 |
| Traduction NLLB vers FR | 0,042 | 0,71 | 0,80 |
| NLLB + glossaire arabe (*) | 0,042 | 0,92 | 0,80 |

(*) Glossaire de 6 termes (PFE, stage d'été…) construit en regardant ces mêmes questions : résultat optimiste, à confirmer sur d'autres questions. Il montre que l'échec en arabe vient de la traduction du vocabulaire universitaire, pas du reranker.

- FR : seuil 0,564, précision 0,83, rappel 1,00.
- EN : sans traduction, les scores s'effondrent (≈ 0,001). La traduction vers le français règle le problème.
- AR : même avec traduction, les bonnes questions restent très basses (≤ 0,026), à cause de la traduction du vocabulaire universitaire (PFE traduit par « projet de scellé »).
- Limites : 5 + 5 questions par langue ; lot approuvé (décision commune Achref et Wiem, PR #15). Les dossiers de résultats gardent le suffixe _PROVISOIRE, mais la relance sur le lot approuvé donne des résultats identiques.


**Courbes précision/rappel du refus (lot v1_r2, 30 questions).**

![Sans traduction](results/reranking/calibration_v1_r2_PROVISOIRE/courbe_pr_refus.png)
![Traduction opus-mt](results/reranking/calibration_v1_r2_PROVISOIRE_traduction/courbe_pr_refus.png)


Sans traduction, chaque langue se sépare bien seule (EN : précision 1 jusqu'à un rappel de 0,8 ; AR : jusqu'à 0,6 ; FR ≥ 0,8), mais la courbe globale chute vers 0,5–0,6 : les scores EN/AR sont proches de 0 et ne sont pas comparables aux scores FR. Un seuil unique exige donc de traduire la question en français (voir la seconde courbe), ou un seuil par langue, peu fiable avec 10 questions par langue.

![NLLB](results/reranking/calibration_v1_r2_PROVISOIRE_nllb/courbe_pr_refus.png)
![NLLB + glossaire arabe](results/reranking/calibration_v1_r2_PROVISOIRE_nllb_glossaire/courbe_pr_refus.png)

Le glossaire arabe a été construit sur ces mêmes 30 questions : sa courbe est optimiste (biais).


## 5. Vérificateur de fidélité (NLI)
mDeBERTa NLI, phrase par phrase, sur le top-3 reranké. Sur les réponses de référence DEV, taux de phrases soutenues :

| Contexte | FR | EN | AR |
|---|---|---|---|
| Passage entier | 0,563 | 0,631 | 0,359 |
| Fenêtres de 80 mots | 0,652 | 0,686 | 0,465 |

**Analyse.** Le test de contrôle sépare nettement une phrase soutenue (0,996) d'une phrase non soutenue (0,0005). Découper les passages en fenêtres de 80 mots aide dans les trois langues (+0,06 à +0,11), car le modèle NLI gère mal les textes longs. L'arabe reste le plus faible (0,465), comme pour le reranker. On reste loin de la cible de 90 %, même sur des réponses de référence. Une partie de l'écart vient probablement de phrases qui reformulent ou combinent plusieurs passages, ce qu'une vérification phrase contre fenêtre ne capte pas.

**Cas faibles (5 questions DEV).** Deux causes : (1) DEV006 et DEV010 : la première phrase est soutenue (0,97), mais une phrase méta-documentaire (« le document ne décrit pas… », « dates préimprimées 2025 ») ne peut pas être impliquée par le texte, et la confiance, qui prend le minimum des phrases, s'effondre. Piste : exclure ou traiter à part les phrases d'absence. (2) DEV009, DEV014, DEV017 (même question en FR/EN/AR) : la liste « attestation, journal, rapport » n'est pas dans le top-3 ; le vérificateur refuse à juste titre, l'erreur vient de la recherche. Détails : docs/results/reranking/fidelite_faibles.json.


**Amélioration du vérificateur : phrases d'absence.** Les phrases qui signalent une absence (« ne précise pas », « does not mention », « لا يذكر »…) sont repérées par motif et exclues du minimum ; l'ancienne valeur reste disponible (confiance_brute). DEV006 : 0,157 → 0,973. DEV010 inchangé (0,005) : sa phrase méta (« dates préimprimées 2025 ») n'a pas de tournure d'absence. DEV009/014/017 inchangés (bon passage absent du top-3, problème de recherche). Limite : motif lexical, il peut manquer des formulations ; une piste serait un petit classifieur de phrases méta.

Taux sur les réponses générées : voir la sous-section « Fidélité des réponses générées » en fin de rapport.

## 6. Limites et suite
- Latence sur le vrai top-20 : faite (section 3).
- Arabe : meilleure traduction ou seuil dédié à étudier.


### Fidélité des réponses générées (Membre 3, Qwen2.5-7B, prompt v2)

Vérificateur NLI mDeBERTa, seuil 0,5, passages = top-5 de `docs/results/dev_review_k20/bge-m3__cs300_ov50_ctx/resultats_dev.jsonl`, réponses `refused=true` exclues. Les marqueurs [pN] sont notés phrase par phrase puis retirés avant le NLI (script `scripts/taux_citations_mouhib.py`, sortie `docs/results/reranking/taux_mouhib_qwen.json`).

| | FR | EN | AR | Tout |
|---|---|---|---|---|
| Réponses gardées | 12 | 4 | 4 | 20 (4 refus exclus) |
| Phrases | 13 | 8 | 5 | 26 |
| (1) soutenue par le passage cité | 0,385 | 0,125 | 0,000 | 0,231 |
| (2) soutenue par au moins un passage du top-5 | 1,000 | 0,625 | 0,600 | 0,808 |

Lecture : le contenu des réponses est globalement fidèle (81 % des phrases soutenues), surtout en français, mais les citations le sont peu. 13 réponses sur 20 n'ont aucun marqueur [pN], et une phrase non citée compte comme non soutenue en (1). Cas notables : DEV023 (AR) dérive en chinois au milieu de la réponse ; DEV022 aurait dû être refusée (procédure absente des documents) mais reçoit une réponse. Effectifs faibles en EN/AR (4 réponses chacune), à lire avec prudence. Les autres modèles et précisions de Membre 3 seront ajoutés avec le même script.

**Comparaison prompt v2 / adaptateur QLoRA (Membre 3, mêmes 24 questions, même top-5).** Sortie : `docs/results/reranking/taux_mouhib_qlora.json`.

| | Prompt v2 | QLoRA |
|---|---|---|
| Réponses gardées (FR/EN/AR) | 20 (12/4/4) | 16 (11/2/3) |
| Refus | 4 | 8 |
| (1) soutenue par le passage cité, tout | 0,231 | 0,688 |
| (1) FR / EN / AR | 0,385 / 0,125 / 0,000 | 0,818 / 0,500 / 0,333 |
| (2) soutenue par au moins un passage du top-5, tout | 0,808 | 0,750 |
| (2) FR / EN / AR | 1,000 / 0,625 / 0,600 | 0,818 / 1,000 / 0,333 |

Lecture : QLoRA cite beaucoup mieux (chaque phrase a un [pN], fidélité des citations ×3) et refuse correctement DEV022 et DEV023. En contrepartie, il refuse à tort DEV006 et DEV015, et l'arabe reste faible (DEV016 attribue la signature au service des affaires étudiantes au lieu de l'entreprise). Effectifs EN/AR très petits (2 et 3 réponses).
