# Questions supplémentaires ESPRIM — lot du 4 décembre 2026

Banque de **1 200 formulations distinctes après normalisation**, 400 FR / 400 EN / 400 AR, à annoter. Ces questions sont fournies par Achref, inspirées du site ESPRIM ; leur méthode de rédaction n’est pas attestée. Elles ne sont pas déclarées humaines, vérifiées par l’école, ni prêtes pour l’entraînement.

## Ce qui est conservé

- Les sept fichiers originaux, inchangés, dans `data/raw/question_bank/esprim_web_2026-12-04/` ; empreintes et onglets dans `source_files.json`.
- Une version dédupliquée dans `questions_candidates.jsonl`, avec question, langue, catégorie, intentions proposées, information recherchée, URL et provenance jusqu’au fichier/onglet/ligne d’origine.
- Des identifiants stables `WEB-{langue}-{empreinte}`. Les anciens FR001/AR001/EN001, etc. sont réutilisés pour des questions différentes dans deux familles de fichiers : ils ne doivent pas servir de clé globale.
- Les doublons documentés dans `duplicate_groups.jsonl`, et les contrôles dans `audit.json`.

Les tableaux principaux contiennent 2 400 occurrences ; 1 200 occurrences répétées sont retirées de la vue unifiée. Les feuilles French/Arabic/English ont été rapprochées de All_Questions et ne sont pas recomptées. Le CSV de 600 correspond exactement au lot `(1)` et au `Lot2` réunis ; les paires CSV/Excel de 300 sont des exports équivalents. En revanche, les fichiers sans `(1)` et `Part2` apportent bien d’autres formulations. Il ne s’agit pas de 1 200 intentions indépendantes : paraphrases et traductions restent à regrouper.

## Qualité et statut

| Contrôle | Résultat |
|---|---:|
| Questions sans URL fournie | 365 |
| Questions n’ayant qu’une URL d’accueil | 251 |
| Questions arabes contenant des caractères latins | 72 |
| Même formulation normalisée qu’un jeu existant | 0 |
| Questions avec rapprochement lexical à examiner | 13 |
| Réponses de référence et preuves par page fournies | 0 |

`Expected_information` décrit **ce qu’il faudrait chercher**, pas la réponse correcte. Les étiquettes d’origine sont conservées dans `submitted_answerability` : 393 `Answerable`, 497 `Requires_Administration`, 310 `Not_Documented`. Aucune n’a été transformée en vérité terrain. Une URL seule ne prouve pas que la page répond à la question ; aucune vérification de ces pages web n’est revendiquée par cet import.

Par conséquent : `answerable=null`, `reference_answer=null`, `gold_pages=[]`, `corpus_id=null`, statut de relecture `pending`, split non attribué et trois approbations à `false` (training, calibration, test final). Ce format de banque est volontairement distinct d’un `EvalQuestion` validé. **Ne pas interpréter `null` comme `false` et ne pas charger ce dossier avec un évaluateur de refus.**

Les 72 questions AR avec lettres latines ne sont pas supprimées : certains noms propres, sigles et termes étudiants peuvent être intentionnels. Une version entièrement arabe peut être préparée pour une comparaison contrôlée, en conservant l’original et la filiation.

## À qui ce lot peut servir

| Personne / module | Utilisation possible | Travail nécessaire avant utilisation |
|---|---|---|
| M4 — Achref | Recenser les besoins, prioriser la collecte, constituer une FAQ à valider | Grouper les intentions, vérifier les sources et les labels |
| M1 — Hadil, recherche | Exemples question–passage pour entraînement des embeddings et diagnostic de recherche | Associer une preuve réelle, contrôler les négatifs, vérifier les splits et approuver |
| M2 — Wiem, reranking / refus | Candidats à un futur lot de refus proches | Revalider l’absence de preuve sur **son corpus figé** ; la mention Not_Documented ne suffit pas |
| M3 — génération | Variété de formulations pour essais exploratoires et futures réponses documentées | Préparer une réponse soutenue par les sources, sans fabriquer de preuve |
| M5 — application | Parcours de démonstration, recherche par thème, suggestions FAQ FR/EN/AR | Choisir les formulations adaptées ; les suggestions ne deviennent pas des réponses officielles |

## Suite recommandée

1. Sélectionner un premier sous-lot de 30 à 50 questions utiles, variées et sans doublons d’intention.
2. Vérifier pour chacune la page officielle ou le document archivé ; enregistrer date/version, preuve exacte et emplacement. Si la source manque, recueillir l’information auprès de l’administration.
3. Déterminer `answerable` **par rapport à une version précise du corpus**, puis rédiger la réponse dans la langue de la question ou justifier le refus. Une information administrative privée/personnelle ne se déduit pas d’une FAQ générale.
4. Faire relire le fond et la langue par un membre humain et enregistrer son identité et son avis.
5. Affecter les intentions, traductions et paraphrases à un seul usage. Vérifier aussi les documents réservés au test dans `data/evaluation/split_manifest.json` avant tout entraînement.

Les 13 rapprochements lexicaux sont seulement des pistes, pas une détection complète de fuite. Exemple à contrôler : `WEB-EN-d48d0618f2cf` est proche de `CAND-EN-023` du test candidat sur les concours nationaux du cycle préparatoire. D’autres questions reprennent la remise de l’affectation ou les documents de fin de stage, déjà présents en DEV/calibration. **Ne pas entraîner sur ces intentions avant arbitrage des splits, y compris leurs versions dans d’autres langues.**

Le corpus documentaire, les 90 candidats du test, DEV, calibration V1/V2 et le synthétique existant restent inchangés (44 fichiers contrôlés par empreinte). Les questions ne sont pas ajoutées à l’index RAG : elles sont des requêtes candidates, pas des sources de réponses. La R2 de calibration préparée séparément pour Wiem ne fait pas partie de ce lot ni de cette PR.

## Reproduire l’import

Depuis la racine du dépôt, avec les dépendances M4 existantes :

```bash
python scripts/membre4/import_question_bank.py
```

Le script lit les originaux déjà versionnés, vérifie les copies/onglets, les comptes, les identifiants, les statuts et l’intégrité des jeux existants. Il régénère uniquement cette banque et ses audits. Pour importer depuis les fichiers remis par Achref : ajouter `--input-dir <dossier_des_sept_fichiers>`.
