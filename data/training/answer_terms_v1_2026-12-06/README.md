# Export des 75 paires avec termes-réponses — 6 décembre 2026

Le script M2 de Wiem, PR #16, lit `pair.expected_term` et `pair.answer_aliases` dans les fichiers mapped. Ces champs étaient présents dans les 75 annotations sources mais absents du `pair` sérialisé. Cet export corrige cette perte et filtre les négatifs sur le terme attendu **et tous ses alias**.

**60 paires train et 15 validation, 25 faits déclinés en FR/EN/AR.** Les questions, réponses, preuves, langues, splits, qid et chunks positifs restent inchangés. Les négatifs restent exclus des pages gold, des sources de l’autre split et des sources réservées au test. Les 12 candidates de la PR #14 restent un autre lot.

**Achref a explicitement approuvé les 75 paires le 6 décembre 2026 après consultation du lot.** `approved_for_training=true`, `human_review_status=approved`, son nom et la date sont consignés dans les sources et les mapped pairs. **TABLEAU_VALIDATION_75.csv** contient son accord sur les 75 lignes. L’origine assistée par IA reste indiquée. `APPROBATION_TRAINING_ACHREF.json` lie les 75 qid aux empreintes avant/après mise à jour des seuls statuts ; les fichiers précédents sont conservés dans `historique_avant_approbation/`. Aucune validation supplémentaire de Hadil ni exécution de modèle n’est prétendue.

## Utilisation par Wiem

Récupérer les fichiers mapped et `chunks_snapshot.jsonl` de cette même version. Dans le script pilote actuel, le dossier `D` est fixé à `data/training` : sélectionner explicitement ce dossier versionné à la place, sans mélanger l’ancien fichier mapped avec les nouveaux chunks :

```python
D = "data/training/answer_terms_v1_2026-12-06"
```

Le pilote consulté dans PR #16 ne vérifie pas `approved_for_training` avant de construire ses exemples. **Avant le fine-tuning final, Wiem doit ajouter un arrêt si une paire utilisée n’est pas approuvée**. Le présent lot est approuvé par Achref ; les anciens fichiers racine restent provisoires. Aucun entraînement n’est exécuté par cette livraison. Les tests de fuite par alias restent nécessaires même après une approbation.

Les anciens fichiers racine de `data/training` restent inchangés, ainsi que DEV, calibration et les 90 du test ; ils font partie des instantanés protégés. Cette livraison doit être sélectionnée explicitement par le consommateur.

## Reproduire / vérifier

Depuis la racine du dépôt, avec les dépendances M4 :

```bash
python scripts/membre4/audit_training_answer_terms.py
```

Le générateur `mapped_pairs(rows, output_dir=...)` conserve désormais les deux champs dans le pair, sans modifier le schéma partagé TrainingPair, et permet un export dans un nouveau dossier pour préserver les jeux figés. Il refuse d’écraser ce dossier approuvé. Le script d’audit revalide sources, preuves, accords et empreintes, positifs et négatifs, et conserve les avis approuvés du tableau.

Les données de validation n’ont pas de hard negatives dans ce mapping : la seule source validation est DOC013 et ses pages gold sont exclues des négatifs. La validation de classement de Wiem utilise les passages candidats ; ce petit lot de cinq faits n’est pas une évaluation finale. Ne pas y substituer les 90 du test.
