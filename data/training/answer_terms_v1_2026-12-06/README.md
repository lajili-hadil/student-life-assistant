# Export des 75 paires avec termes-réponses — 6 décembre 2026

Le script M2 de Wiem, PR #16, lit `pair.expected_term` et `pair.answer_aliases` dans les fichiers mapped. Ces champs étaient présents dans les 75 annotations sources mais absents du `pair` sérialisé. Cet export corrige cette perte et filtre les négatifs sur le terme attendu **et tous ses alias**.

**60 paires train et 15 validation, 25 faits déclinés en FR/EN/AR.** Les questions, réponses, preuves, langues, splits, qid et chunks positifs restent inchangés. Les négatifs restent exclus des pages gold, des sources de l’autre split et des sources réservées au test. Les 12 candidates de la PR #14 restent un autre lot.

`approved_for_training=false` et `human_review_status=pending` restent explicites : la revue technique ne constitue pas l’accord humain de formation. **TABLEAU_VALIDATION_75.csv** présente pour chaque paire la question, la réponse, les preuves, le terme, tous les alias, le positif et les négatifs ; les colonnes d’avis humain, relecteur et date sont à compléter avant de figer une version approuvée. L’origine assistée par IA n’est pas masquée.

## Utilisation par Wiem

Récupérer les fichiers mapped et `chunks_snapshot.jsonl` de cette même version. Dans le script pilote actuel, le dossier `D` est fixé à `data/training` : sélectionner explicitement ce dossier versionné à la place, sans mélanger l’ancien fichier mapped avec les nouveaux chunks :

```python
D = "data/training/answer_terms_v1_2026-12-06"
```

Le pilote consulté dans PR #16 ne vérifie pas `approved_for_training` avant de construire ses exemples. **Avant le fine-tuning final, Wiem doit ajouter un arrêt si une paire utilisée n’est pas approuvée**. Aucun entraînement n’est exécuté par cette livraison et aucun accord n’est inventé. Les tests de fuite par alias restent nécessaires même après une approbation.

Les anciens fichiers racine de `data/training` restent inchangés, ainsi que DEV, calibration et les 90 du test ; ils font partie des instantanés protégés. Cette livraison doit être sélectionnée explicitement par le consommateur.

## Reproduire / vérifier

Depuis la racine du dépôt, avec les dépendances M4 :

```bash
python scripts/membre4/audit_training_answer_terms.py
```

Le générateur `mapped_pairs(rows, output_dir=...)` conserve désormais les deux champs dans le pair, sans modifier le schéma partagé TrainingPair, et permet un export dans un nouveau dossier pour préserver les jeux figés. Le script d’audit revalide sources, preuves, statuts, positifs et négatifs. Ne pas régénérer un tableau dont les avis humains ont été remplis sans les archiver.

Les données de validation n’ont pas de hard negatives dans ce mapping : la seule source validation est DOC013 et ses pages gold sont exclues des négatifs. La validation de classement de Wiem utilise les passages candidats ; ce petit lot de cinq faits n’est pas une évaluation finale. Ne pas y substituer les 90 du test.
