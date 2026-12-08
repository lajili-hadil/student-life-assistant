# Rapport du membre 3 — Génération des réponses

## 1. Objectif

Le module `src/generation/` produit, à partir des passages transmis par la chaîne de
recherche, une réponse rédigée dans la langue de la question (français, anglais ou
arabe), appuyée sur des citations (document et page) et capable de refuser lorsque
les passages ne contiennent pas l'information demandée (`docs/m3_plan.md`).

Ce rapport présente les expériences du sprint 3 : comparaison de deux LLM,
étude de l'effet de la quantification, ablation du prompt, puis choix du modèle
retenu pour l'intégration. Les chiffres proviennent de
`docs/results/dev_generation/comparaison.md` et des fichiers `metrics.json`
de chaque configuration.

## 2. Protocole

- **Matériel** : environnement Kaggle avec deux GPU Tesla T4 de 15 Go chacun
  (`gpu.txt`).
- **Questions** : 54 questions au total, soit les 24 questions DEV et les
  30 questions de calibration approuvées (version v1_r2), dont 15 refus proches.
  21 questions n'ont pas de réponse dans le corpus (7 par langue) ; elles servent
  à mesurer le refus. Répartition par langue : 24 en français, 15 en anglais,
  15 en arabe.
- **Passages** : top-5 du modèle d'embedding bge-m3 (top-k précalculé pour les
  questions DEV, recherche dense sur le snapshot `core` pour la calibration).
- **Génération** : graine 42, décodage glouton (`do_sample=False`),
  256 nouveaux tokens au maximum.
- **Jeu de test** : non utilisé. Le script refuse explicitement tout fichier
  situé sous `data/evaluation/test`.

Métriques, calculées par `scripts/run_dev_generation.py` :

| Métrique | Définition |
|---|---|
| Langue OK | langue déclarée égale à celle de la question, et non contredite par une détection légère |
| Citations OK | au moins une page citée appartient aux pages de référence (questions avec réponse) |
| Refus OK | refus si et seulement si la question est sans réponse |
| Refus P / R | précision et rappel du refus, la classe positive étant « sans réponse » |
| JSON valide | la sortie brute du LLM est un objet JSON |
| Phrases soutenues | part des phrases portant un marqueur `[pN]` (heuristique) |
| Latence | p50 et p95 du temps de génération, en millisecondes |

## 3. Comparaison des deux LLM (quantification 4 bits)

Deux modèles ont été comparés avec le prompt v1 et une quantification 4 bits NF4 :
Qwen/Qwen2.5-7B-Instruct et microsoft/Phi-3.5-mini-instruct.

**Résultats globaux (n = 54)**

| Modèle | Langue OK | Citations OK | Refus OK | Refus P / R | JSON valide | p50 (s) | p95 (s) |
|---|---|---|---|---|---|---|---|
| Qwen2.5-7B | 0,759 | 0,750 | 0,870 | 0,938 / 0,714 | 1,000 | 6,8 | 9,5 |
| Phi-3.5-mini | 0,796 | 0,939 | 0,611 | — / 0,000 | 0,315 | 7,5 | 14,9 |

**Résultats par langue**

| Modèle | Langue | Langue OK | Citations OK | Refus OK | JSON valide |
|---|---|---|---|---|---|
| Qwen2.5-7B | fr (24) | 1,000 | 0,765 | 0,875 | 1,000 |
| Qwen2.5-7B | en (15) | 0,267 | 0,750 | 0,800 | 1,000 |
| Qwen2.5-7B | ar (15) | 0,867 | 0,714 | 0,933 | 1,000 |
| Phi-3.5-mini | fr (24) | 1,000 | 0,941 | 0,708 | 0,458 |
| Phi-3.5-mini | en (15) | 0,867 | 1,000 | 0,533 | 0,000 |
| Phi-3.5-mini | ar (15) | 0,400 | 0,875 | 0,533 | 0,400 |

Qwen2.5-7B respecte le format de sortie dans tous les cas et refuse correctement :
son rappel du refus atteint 0,714 globalement et 1,0 en arabe. Sa faiblesse est
la langue de réponse en anglais (0,267) : avec le prompt v1, il répond
majoritairement en français aux questions anglaises, les passages étant en français.

Phi-3.5-mini ne refuse jamais (rappel nul) et ne produit un JSON valide que dans
31,5 % des cas (0 % en anglais). Il répond mal en arabe (0,400). Son score de
citations élevé doit être interprété avec prudence : lorsque la sortie n'est pas
un JSON exploitable, la fonction de repli (`fallback_answer`) cite l'ensemble des
passages reçus, ce qui augmente mécaniquement la probabilité de couvrir une page
de référence. Ce score reflète donc en partie la qualité de la recherche plutôt
que celle du modèle.

## 4. Étude de quantification (Phi-3.5-mini)

| Précision | Langue OK | Citations OK | Refus OK | Refus P / R | JSON valide | p50 (s) | p95 (s) |
|---|---|---|---|---|---|---|---|
| 4 bits NF4 | 0,796 | 0,939 | 0,611 | — / 0,000 | 0,315 | 7,5 | 14,9 |
| 8 bits | 0,704 | 0,879 | 0,667 | 1,000 / 0,143 | 0,648 | 9,9 | 23,7 |
| fp16 | 0,759 | 1,000 | 0,611 | — / 0,000 | 0,444 | 5,0 | 13,5 |

**Qualité.** Aucune précision ne corrige les défauts de fond de Phi-3.5-mini : le
rappel du refus reste nul en 4 bits et en fp16, et n'atteint que 0,143 en 8 bits
(un seul refus correct sur 7 par langue). La validité du JSON varie de 0,315 à
0,648 sans tendance monotone avec la précision. Les écarts de langue et de
citations entre configurations restent faibles au regard de la taille de
l'échantillon (54 questions) et ne permettent pas de conclure à une dégradation
due à la quantification 4 bits.

**Latence.** La version 8 bits est la plus lente (p50 9,9 s, p95 23,7 s). Ce
résultat est cohérent avec le fonctionnement de la quantification 8 bits de
bitsandbytes, dont la multiplication matricielle en précision mixte ajoute un coût
de calcul à chaque couche. La version fp16 est la plus rapide (p50 5,0 s) car elle
ne nécessite aucune déquantification ; la version 4 bits se situe entre les deux
tout en divisant la mémoire occupée par environ quatre.

## 5. Ablation du prompt (Qwen2.5-7B, 4 bits) : v1 contre v2

Le prompt v2 apporte deux modifications : (1) le champ `sources` contient des
marqueurs de passages (`["p1", "p3"]`) au lieu d'identifiants de chunks, et chaque
phrase factuelle doit se terminer par un marqueur `[pN]` ; (2) le message
utilisateur se termine par une consigne de langue rédigée dans la langue cible.

| Prompt | Langue OK | Citations OK | Refus OK | Refus P / R | JSON valide | Phrases soutenues | p50 (s) | p95 (s) |
|---|---|---|---|---|---|---|---|---|
| v1 | 0,759 | 0,750 | 0,870 | 0,938 / 0,714 | 1,000 | 0,026 | 6,8 | 9,5 |
| v2 | 1,000 | 0,645 | 0,833 | 0,875 / 0,667 | 0,944 | 0,250 | 6,8 | 11,5 |

| Langue | Langue OK v1 → v2 | Citations OK v1 → v2 |
|---|---|---|
| fr | 1,000 → 1,000 | 0,765 → 0,765 |
| en | 0,267 → 1,000 | 0,750 → 0,625 |
| ar | 0,867 → 1,000 | 0,714 → 0,333 |

**Langue.** La consigne finale dans la langue cible fait passer la langue correcte
de 0,76 à 1,0, l'essentiel du gain venant de l'anglais (0,267 → 1,0). Placée en
fin de message, juste avant la génération, la consigne n'est plus supplantée par la
langue des passages.

**Citations.** Le taux de citations correctes baisse de 0,75 à 0,65. La baisse est
nulle en français, modérée en anglais et forte en arabe (0,714 → 0,333).

Cette baisse ne traduit pas une dégradation du modèle mais la correction d'un biais
de mesure. Avec le prompt v1, le modèle indiquait des sources de la forme
`DOC002:p1`, que l'analyseur v1 ne reconnaissait pas. Aucune source n'étant alors
retenue, l'analyseur citait par repli l'ensemble des cinq passages du top-5
(`build_citations` appelé sans filtre), ce qui gonflait artificiellement le taux
de citations correctes. Avec le prompt v2, seuls les passages effectivement
désignés par le modèle sont cités : la valeur de 0,65 est donc la mesure la plus
fidèle de sa capacité d'attribution.

L'écart entre langues s'explique par la tâche elle-même : lorsqu'il rédige dans une
langue différente de celle des passages (anglais, arabe), le modèle doit à la fois
traduire et associer chaque phrase au bon numéro de passage, et l'erreur
d'attribution augmente avec cette charge (voir l'exemple DEV016 en section 8).

Le taux de phrases portant un marqueur progresse de 0,026 à 0,25, ce qui montre que
la consigne de citation par phrase est partiellement suivie, surtout en français
(0,45). Le refus et la validité du JSON reculent légèrement (0,870 → 0,833 et
1,0 → 0,944).

## 6. Modèle retenu

Le modèle retenu pour l'intégration est **Qwen2.5-7B-Instruct, quantifié en 4 bits
NF4, avec le prompt v2**, pour les raisons suivantes :

- c'est le seul modèle qui refuse de façon fiable (rappel 0,667 à 0,714, précision
  supérieure à 0,87), ce qui est une exigence centrale de l'assistant
  (`src/common/refusal.py`) ; Phi-3.5-mini ne refuse presque jamais ;
- il produit un JSON valide dans au moins 94 % des cas, contre 31 à 65 % pour
  Phi-3.5-mini, ce qui rend les citations exploitables plutôt que reconstruites par
  repli ;
- le prompt v2 lui donne une langue correcte dans 100 % des cas, dans les trois
  langues ;
- en 4 bits, il tient sur un seul T4 de 15 Go avec une latence p50 de 6,8 s.

La baisse des citations correctes induite par le prompt v2 est acceptée : une
réponse dans la mauvaise langue est inutilisable pour l'étudiant, alors que
l'attribution des citations peut être améliorée par l'adaptation du modèle
(section 10).

## 7. Taux de phrases soutenues

Mesure NLI par le membre 2, à compléter.

La valeur rapportée dans les tableaux ci-dessus (part des phrases portant un
marqueur `[pN]`) n'est qu'une heuristique de forme : elle ne vérifie pas que le
passage cité implique effectivement la phrase.

## 8. Analyse d'erreurs

Les trois exemples suivants sont tirés de la configuration retenue
(Qwen2.5-7B 4 bits, prompt v2).

**Exemple 1 — Citation erronée (DEV016, arabe).** À la question « من يملأ ويمضي
وثيقة الموافقة على التربص من جهة المؤسسة؟ » (qui remplit et signe la fiche
d'accord côté entreprise ?), la réponse est correcte sur le fond (le responsable
ou l'encadrant de l'entreprise), mais le modèle cite le marqueur `p4`, qui renvoie
à la page 2 du document DOC002, absente des pages de référence. La même question
posée en français (DEV004) est correctement citée. Cet exemple illustre la
difficulté d'attribution lorsque la réponse est traduite.

**Exemple 2 — Refus manqué (CAL-FR-006, français, refus proche).** À la question
« Après dépôt de la fiche d'accord de stage d'été, dans combien de jours la lettre
d'affectation est-elle délivrée ? », le corpus décrit la procédure mais n'indique
aucun délai. Le modèle répond que la lettre est délivrée après la présentation de
la fiche d'accord, en citant `[p1]`. La réponse est fidèle au passage mais ne
répond pas à la question posée (un délai) : le modèle confond « information
voisine présente » et « information demandée présente ». C'est précisément le
type de piège que constituent les refus proches de la calibration.

**Exemple 3 — Dérive de langue non détectée (DEV023, arabe).** Pour une question
sans réponse sur les conditions de réalisation du PFE en France, le modèle ne
refuse pas et produit une réponse qui commence en arabe puis bascule en chinois
au milieu de la phrase, avec un mot français (« soutenu »). La métrique de langue
la compte pourtant comme correcte, car la détection légère ne compare que la part
de caractères arabes et latins et ignore les autres écritures. Cet exemple cumule
un refus manqué, une dérive de langue propre à Qwen2.5 sous décodage glouton et une
limite de l'évaluation automatique.

## 9. Limites

- **Taille de l'échantillon** : 54 questions (15 par langue pour l'anglais et
  l'arabe, 7 questions sans réponse par langue). Un écart d'une question
  représente 6,7 points en anglais ou en arabe ; les différences de quelques
  points ne sont pas significatives.
- **Latence** : la latence p95 de la configuration retenue (11,5 s) dépasse la
  cible de 8 s fixée pour la chaîne complète avec le reranker.
- **Détection de langue** : la vérification de langue ne détecte pas les
  changements d'écriture, comme la dérive vers le chinois observée sur DEV023.
- **Phrases soutenues** : le taux de phrases soutenues reste une heuristique en
  attendant la mesure NLI.
- **Repli de citation** : lorsque la sortie n'est pas un JSON valide, toutes les
  pages sont citées, ce qui gonfle le score de citations des configurations les
  moins fiables.

## 10. Travaux futurs

- **Adaptation QLoRA** de Qwen2.5-7B sur des exemples
  `(question, passages, réponse citée)` et des refus, au format défini par
  l'ADR 0004 (`docs/decisions/0004-schema-generation.md`), afin d'améliorer
  l'attribution des marqueurs (notamment en arabe) et le refus sur les questions
  proches.
- **Réduction de la latence** avec le membre 5 (traitement par lots, cache KV,
  limitation du nombre de tokens générés) pour revenir sous la cible de 8 s.
- **Détection de langue** tenant compte de toutes les écritures, et rejet des
  réponses mélangeant plusieurs langues.
