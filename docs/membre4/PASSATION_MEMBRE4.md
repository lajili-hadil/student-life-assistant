# Passation du membre 4

Academic and Student-Life Assistant — ESPRIM — 23 novembre 2026

Mise à jour du 23 novembre : Achref confirme que l'école a validé les sources, procédures et clubs, y compris le périmètre des documents ESPRIT. Cette confirmation est enregistrée avec les empreintes dans `data/provenance/validation_ecole_2026-11-23.json`. Les 90 candidats ont été revus par l'assistant sur les sources, les réponses et les traductions, avec corrections de formulation consignées dans `revue_assistant_90.json`. Leur validation humaine reste distincte. Le corpus effectivement indexé et le seuil de refus restent à figer avec Wiem.

Mise à jour du 24 novembre après le retour de Hadil : les 75 questions synthétiques sont reformulées sans nom de brochure ni terme-réponse nommé. Les questions et réponses arabes ne contiennent pas de lettres latines. Les pages positives équivalentes sont protégées contre les faux négatifs ; les groupes de concepts communs restent dans le même split. Le rapport reproductible est dans `docs/results/synthetic_hadil_2026-11-24/REVUE_SYNTHETIQUE.md`. Aucun exemple n'est approuvé pour l'entraînement. La branche develop au commit `676e1a1` est intégrée, avec conservation de `data/index/` dans gitignore et des sources originales dans Git.

Le dossier est organisé et le corpus est extrait. Les jeux de développement, de calibration et de données synthétiques sont livrés avec leur état de relecture. La clôture du membre 4 exige encore les validations humaines, les 90 questions humaines et un audit de sorties réelles du chatbot. Aucun de ces résultats n’a été simulé.

## Ce qui est livré

| Livrable | Contenu | État |
|---|---|---|
| Originaux | 12 PDF, 8 PNG, 1 JPG, 1 XLSX et 1 export texte web | Classés dans `data/raw`, empreintes contrôlées |
| Registre | 23 sources, origine, version, date de vérification, droits connus, limites et hash | `data/registre_sources.csv` |
| Corpus | 97 enregistrements avec texte et localisateur, dont 11 feuilles Excel | `data/corpus/pages.jsonl` |
| Corpus historique Wiem | DOC002 et DOC003, 6 pages ; fichiers inchangés | Profil `core` conservé |
| Corpus étendu | 83 enregistrements exploitables pour revue, avec sources historiques ou à confirmer | Profil `review`, pas une approbation de production |
| Plans ingénieur | 216 lignes de modules, cellules, ECTS et volumes tels que fournis | Semestres ambigus non inventés |
| Plans prépa | Six tableaux transcrits visuellement, totaux réconciliés | Relecture humaine des valeurs à faire |
| Procédures | Demande stage, demande PFE, validation fin de stage, plus mobilité | Validation école confirmée par Achref ; détails absents non inventés |
| Clubs et événements | 11 clubs et six entrées d’événements historiques ou à date non résolue | Période 2025–2026, pas un calendrier actuel |
| DEV | 24 questions existantes, format harmonisé | Brouillon assisté par IA |
| Calibration | V1 intacte, V2 de 30 questions dont 15 refus proches | Relecture avec Wiem avant réglage |
| Synthétique | 60 exemples train et 15 validation, FR/EN/AR | Filtrage technique fait, autorisation d’entraînement à false tant que non relus |
| Test humain | Fichier de saisie de 90 lignes, 30 par langue, cible 18 refus | Questions à écrire humainement ; export final vide |
| Candidats pour revue | 90 questions assistées par IA, 30 intentions traduites FR/EN/AR, avec preuves | `data/evaluation/test/candidats_90_validation_humaine` ; validation humaine en attente, aucun remplacement du test humain final |
| Évaluation | Recall@1/3/5, MRR@10, nDCG@5, refus, citations par page, p95 | Script testé ; pas de score de génération inventé |
| Audit | Grille de 30 sorties et protocole LLM-juge | Sorties réelles et jugements humains à fournir |

Les numéros de page des PDF sont les pages physiques, à partir de 1 : le règlement a 5 pages même si ses pieds de page affichent des dénominateurs erronés. Pour Excel, `page` est un ordinal de feuille explicitement typé `xlsx_sheet_ordinal` ; afficher la feuille et les cellules, jamais une prétendue page du classeur original. Les images et exports web possèdent aussi un `locator_kind` distinct.

## Organisation

```text
data/
  raw/                 originaux par thème
  provenance/          anciennes traces de collecte du site
  corpus/              manifest, textes paginés et snapshot
  processed/           textes par document, cellules et modules Excel, prépa
  content/             procédures, clubs et événements
  training/            synthétique en quarantaine et mapping chunks
  evaluation/
    besoins/           relevé initial de 10 besoins étudiants
    dev/               24 questions de développement
    calibration/v1/    lot historique inchangé
    calibration/v2/    lot lié au corpus étendu, à revalider
    test/              90 lignes humaines à compléter
    audit/             30 sorties à auditer
    results/           diagnostics et rapports de contrôle
  registre_sources.csv
```

Sur le poste d’Achref, les anciens documents Word et scripts sont conservés dans `archives_nettoyage` (non publiées sur Git). Les originaux n’ont pas été supprimés : une sauvegarde avant réorganisation y est également conservée. Les chemins des anciens rapports ne constituent plus la référence ; utiliser le registre actuel.

## Pour le membre 1

Le loader du ZIP fourni peut charger `data` avec `load_pages(data_dir)` : seuls DOC002/DOC003 ont `index_default=true`. Cela conserve le corpus historique, sans intégrer silencieusement de nouvelles règles. `pages_review.jsonl` contient le corpus candidat étendu ; il faut valider les sources voulues et créer un nouveau snapshot avant de l’indexer en production.

Ne pas utiliser `include_archived=True` pour fabriquer le corpus étendu : cela réintroduirait aussi des variantes, doublons et sources exclues. Filtrer explicitement par identifiant et par statut. Les avertissements et localisateurs doivent parvenir jusqu’à l’affichage des citations.

Les exemples train/validation possèdent des `gold_pages` stables. Les paires `TrainingPair` sont également mappées sur les vrais chunks produits par le code local M1, taille 300 mots et chevauchement 50 mots. Ce mapping dépend du découpage : le reconstruire si les paramètres ou le code changent. Les négatifs sont des candidats lexicaux à relire, pas des négatifs sémantiquement certifiés. Le jeu est petit et très simple ; il permet de démarrer un essai, pas de garantir un gain de fine-tuning.

## Pour Wiem

Les PDF DOC002/DOC003 sont identiques au snapshot V1. La V1 reste utilisable pour une calibration sur ce corpus exact après relecture humaine. La V2 conserve les mêmes 30 questions, mais toutes ses annotations sont provisoires tant que le corpus étendu n’est pas figé et relu. Les 15 refus proches ont un fichier de notes de revalidation.

Le règlement apporte des règles sur les stages et jurys ; cela ne répond pas automatiquement à la question de la personne qui approuve un sujet PFE. La présentation mobilité donne un parcours général ESPRIT de 2024 ; elle ne prouve pas les conditions actuelles d’un PFE en France pour un étudiant ESPRIM. Ne pas convertir un refus en réponse sur une simple proximité thématique.

Le contrat proposé est `gold_pages: [{doc_id, page}]`, avec `answerable`, `language` et `reference_answer` homogènes FR/EN/AR. Dans develop au commit `cb5d5464f7a4c426a0046546d481d6dee608ecf3`, `EvalQuestion` contient encore `gold_chunk_ids`. Aucun fichier partagé n’a été modifié. Vérifier la branche develop actuelle et faire intégrer le contrat par une PR dédiée si nécessaire. Ne pas passer ces lignes à l’ancien modèle en supposant que les pages seront conservées : un modèle Pydantic peut ignorer les champs supplémentaires.

Message prêt à copier :

> Salut Wiem, le dossier M4 est prêt pour revue. Tu trouveras la calibration V1 inchangée et une V2 explicitement liée au corpus étendu, avec 15 refus proches à revalider. Les nouveaux documents sont tracés mais ne sont pas ajoutés silencieusement à l’index historique. Les labels restent à relire ensemble, notamment en arabe. Dès qu’on choisit le snapshot et qu’on approuve les annotations, tu peux calibrer le seuil. La base develop a été vérifiée au commit cb5d546 ; le contrat gold_pages reste à intégrer via la PR dédiée de l’équipe.

Ce message n’a pas été envoyé automatiquement.

## Répartition sans fuite

La proposition de séparation est dans `data/evaluation/split_manifest.json` :

- Train : brochures DOC009, DOC010, DOC011, DOC012.
- Validation : brochure DOC013.
- DEV et calibration : DOC002, DOC003.
- Test réservé : règlement DOC004, plans DOC005, clubs historiques DOC008, règles prépa DOC014 et six images prépa.
- Mobilité DOC006 : exclue de ces jeux tant que son périmètre ESPRIM n’est pas confirmé.

Une traduction ou une paraphrase doit rester dans le même groupe d’intention et le même split. Les documents du test peuvent être présents dans l’index RAG, mais ne doivent pas fournir de questions d’entraînement ni de calibration. La séparation par source est vérifiée techniquement ; la proximité sémantique doit encore être revue quand les humains rédigent le test. Les testeurs doivent formuler les questions sans consulter les sorties du modèle ni les exemples synthétiques.

## Prochaines actions humaines dans l’ordre

1. La validation métier de l'école est confirmée par Achref. Conserver l'édition et les traces de cette confirmation ; aucune pièce écrite ni identité de signataire non fournie n'est inventée. Choisir avec M1/Wiem les sources effectivement indexées avant le réglage du seuil.
2. Achref et Wiem relisent les 30 annotations de calibration sur le snapshot choisi et renseignent leurs identités. Revoir les refus à chaque ajout de source. Ne régler aucun seuil sur le test.
3. Deux personnes rédigent et relisent les 90 questions humaines dans le CSV fourni : 30 FR, 30 EN, 30 AR ; 24 positives et 6 sans réponse par langue selon le plan proposé. `target_answerable` est une consigne, pas un label établi. Remplir `answerable`, preuves, raison, auteur et relecteur.
4. Relire le synthétique révisé et les négatifs ; ne passer `approved_for_training` à true que pour les exemples acceptés. Les indices documentaires et réponses nommées ont été retirés, mais la suffisance des preuves et des paraphrases doit encore être revue.
5. Exécuter les configurations de l’équipe : baseline, embeddings affinés seuls, reranker seul, combinaison, et LLM retenu. Conserver corpus/modeles/configurations, seed d’entraînement et matériel dans le rapport. Les cibles du cahier sont proposées, pas des résultats acquis.
6. Auditer au moins 30 réponses réelles et comparer le LLM-juge à l’humain ; corriger l’analyse d’erreurs. Vérifier le refus et les citations dans les trois langues avant la démonstration.

## Documents encore à compléter

| Sujet | Ce qui manque |
|---|---|
| Finance | Grille applicable et règlement financier de Madame Hiba. Un lien candidat 2026–2027 avait été repéré mais n’a pas été validé ici. |
| Mobilité | Présentation et usage ESPRIM validés par l'école selon Achref. Compléter uniquement les offres, conditions, calendrier et financement absents des fichiers. |
| Certifications | Conditions, calendrier, prix et contact ; les simples mentions de TOEIC, CCNA ou CSWA ne suffisent pas. |
| Procédures ESPRIM | Les fiches sont validées par l'école selon Achref ; conserver les champs explicitement non précisés plutôt que compléter par supposition. |
| Stage et PFE | Durées et délais, correction affectation, fiche d’accord versus proposition de sujet. |
| Clubs | Sources validées par l'école selon Achref. Compléter les modalités d'adhésion, contacts et prochains événements si ces informations ne figurent pas dans les fichiers. |
| Services étudiants | Accompagnement emploi/stages et avantages carte étudiante. |
| Plans | Année applicable et certaines limites de semestres ; le fichier ingénieur est reçu. |

Le règlement est reçu et son actualité a été confirmée par Achref. Il n’est plus classé absent. Il porte le titre « Extrait » et la date 2018, à conserver comme métadonnées. Les éventuels montants ou réductions doivent être conciliés avec les documents financiers applicables avant réponse.

## Reproduire et évaluer

Utiliser Python avec les dépendances `pypdf`, `openpyxl` et `pydantic`, ainsi que le code M1 de ce dépôt. La base develop a été vérifiée au commit `cb5d5464f7a4c426a0046546d481d6dee608ecf3`. Installer les dépendances optionnelles avec `pip install -r scripts/membre4/requirements_m4.txt`. Les 23 sources originales sont désormais incluses dans Git, avec les extractions ; le pack local n'est plus nécessaire pour reconstruire le corpus. Voir `docs/membre4/IMPORT_SOURCES.md`.

```powershell
python -X utf8 scripts/membre4/build_data.py
python -X utf8 scripts/membre4/prepare_deliverables.py
python -X utf8 scripts/membre4/create_90_candidates.py
python -X utf8 scripts/membre4/record_school_review.py
python -X utf8 scripts/membre4/check_data.py
python -X utf8 scripts/membre4/test_evaluate.py
python -X utf8 scripts/membre4/run_bm25_baseline.py
```

`build_data.py` conserve les originaux et les formulaires humains existants. Il reconstruit les fichiers automatiques DEV/V2/synthétiques : conserver les annotations humaines dans une copie de revue distincte, et exporter les lots approuvés dans un autre fichier. Les archives V1 ne sont pas écrasées.

Après saisie complète du test :

```powershell
python -X utf8 scripts/membre4/finalize_test.py --input data/evaluation/test/test_humain_90_A_COMPLETER.csv --output data/evaluation/test/questions_test.jsonl
python -X utf8 scripts/membre4/evaluate.py --questions data/evaluation/test/questions_test.jsonl --predictions predictions_test.jsonl --out rapport_test.json
```

Chaque prédiction doit contenir `qid`, `corpus_id` et `results: [{doc_id, page, score}]`. Pour mesurer le refus, ajouter un booléen réel `refused`; une liste de résultats vide n’est pas assimilée à un refus. Ajouter `sources` et `latency_ms` seulement si réellement mesurés. Les latences du diagnostic BM25 sont des latences de recherche lexicale, pas du chatbot complet.

Sur le DEV assisté par IA et le corpus historique minuscule, la baseline lexicale retrouve toutes les pages positives dans les cinq premiers chunks. Ce résultat n’est pas une performance finale. Le rang 1 en arabe est nul et les égalités de scores sur un très petit corpus peuvent donner de bons rangs par hasard. Le diagnostic sert à tester l’échange des données et les métriques, pas à conclure sur les embeddings ou le refus.

## Clôture

### Banque de questions supplémentaire — 4 décembre 2026

Le lot [ESPRIM inspiré du site](../../data/question_bank/esprim_web_2026-12-04/README.md) ajoute 1 200 formulations distinctes FR/EN/AR, dédupliquées depuis sept fichiers fournis par Achref. Il est isolé du corpus et des splits actifs : pas de réponse de référence ni de preuve fournie, labels d’origine non vérifiés, `answerable=null` et approbations à `false`. Commencer par le guide du lot avant de sélectionner des questions pour la recherche, la génération, une future calibration ou les parcours applicatifs. Les paraphrases/traductions d’intentions déjà utilisées doivent rester dans le même split.

La préparation technique est livrée et vérifiée. Le membre 4 n’est pas déclaré terminé au sens du cahier tant que les trois procédures ESPRIM ne sont pas validées, les questions humaines non rédigées, le seuil non évalué avec Wiem, les sorties réelles non mesurées et l’audit humain non réalisé. Aucun entraînement GPU ni message à un membre de l’équipe n’a été exécuté. Les données non validées restent explicitement en brouillon dans la contribution GitHub.
