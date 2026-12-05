# Relecture des 30 questions de calibration

**Revue technique terminée le 5 décembre 2026 par Codex (IA).** Les 15 réponses restent soutenues par leurs 18 citations. Les 15 refus restent justifiés sur les six pages de DOC002/DOC003. Aucun changement de label, réponse, question, preuve ou statut n’a été nécessaire ou appliqué au lot canonique.

La PR #13 est fusionnée dans develop au commit `54ed1746f6fdd2967442646cc0e6105ee25f95a1`. Le corpus convenu avec Wiem garde pour référence `2638fe1f8fb3f2a0bba7592714b5ceab3dc23efd`, snapshot core ; la construction de son index est annoncée, sans résultat d’exécution fourni. Les empreintes des deux PDF sont identiques à celles du lot et aux fichiers de ce commit de référence.

## Lire et décider

1. Ouvrir **[QUESTIONS_REPONSES_PREUVES_30.md](QUESTIONS_REPONSES_PREUVES_30.md)** : les 30 questions, leur réponse ou une formulation de refus proposée, la page et le texte source sont réunis au même endroit.
2. **La colonne Achref est approuvée et datée du 5 décembre 2026 sur son instruction explicite.** Wiem renseigne son avis final dans **PV_RELECTURE_COMMUNE_A_COMPLETER.csv**, puis les deux membres consignent la décision commune et sa date. Les avis techniques IA restent distincts des avis humains.
3. Une fois leurs décisions consignées pour la version exacte du lot, reporter cette validation dans une révision contrôlée du snapshot et des annotations, mettre à jour leurs empreintes et adapter le vérificateur qui constate actuellement le statut pending. Wiem pourra ensuite lancer sa calibration. Ce dossier ne réalise pas cette étape à leur place.

`APPROBATION_ACHREF.json` consigne son accord individuel sur les 30 qid et l’empreinte exacte des annotations. L’accord est saisi par l’assistant sur instruction d’Achref ; il n’atteste ni une réunion commune ni une lecture manuelle de chaque PDF. Si le fichier d’annotations change, le script refuse de reporter cette approbation sur une autre version.

Le message fourni par Achref indique que Wiem a vérifié les dix reformulations et le lien DEV006 et que les formulations lui conviennent. Elle propose encore la relecture commune. Son avis final et la décision commune restent à consigner ; aucune réunion ni signature de Wiem n’est déclarée réalisée ici. Le champ `approved_for_calibration` reste à `false` dans le lot canonique tant que cette décision commune n’est pas enregistrée.

## Précisions préparées pour éviter les erreurs de refus

- Les textes proposés pour les 15 refus explicitent ce qui manque et ce que le document dit déjà. Ils servent à la discussion, **pas de nouvelles réponses gold** : `reference_answer=null`, `gold_pages=[]` et `evidence=[]` restent inchangés pour ces questions.
- Les extraits de contexte illustrent la proximité du sujet, mais ne deviennent pas des preuves positives.
- Une délivrance unique est documentée ; la procédure de remplacement d’une lettre perdue ne l’est pas. Ne pas transformer cette absence en impossibilité de remplacement.
- Les documents ne précisent ni l’acceptation ni le rejet de la signature électronique, du dépôt exclusivement par e-mail ou du stage entièrement à distance.
- « À la fin du stage » indique une étape, sans fixer le dernier jour d’un délai administratif. Les dates libres du formulaire n’établissent pas une durée minimale obligatoire.
- Le responsable en entreprise et le jury de soutenance ne sont pas une preuve du responsable de l’approbation académique finale d’un sujet. Les autres documents du projet sont hors du corpus core de cette calibration.
- DOC003 p1 annonce une fiche d’accord en p3 alors que cette page est intitulée proposition de sujet : conserver cette particularité du document, sans inventer une étape de validation absente.

## Périmètre et contrôles

30 questions, 5 positives et 5 refus proches par langue. Les dix reformulations convenues et DEV006 sont conservés ; mentions été/summer/الصيفي : 12 positives et 11 refus. Les petites tailles, les intentions répétées et les différences de contenu entre langues restent des limites ; aucune performance ou stabilité du seuil n’est déduite de la revue.

DEV019 et DEV020 restent prioritaires en cas d’ajout de sources. Tout changement de corpus exige de revoir les refus avant de recalibrer. Les 90 du test et les autres jeux restent inchangés et séparés.

`REVUE_TECHNIQUE_30.jsonl` conserve le détail de la revue ; `BILAN_TECHNIQUE.json` enregistre le périmètre et les empreintes des fichiers laissés intacts. Pour reconstruire les supports, depuis un clone complet avec les dépendances M4 :

```bash
python scripts/membre4/check_calibration_v1_r2.py
python scripts/membre4/review_calibration30.py
```

Le second script conserve l’approbation individuelle d’Achref uniquement si elle correspond au registre et à l’empreinte du lot. Il s’arrête si un nouvel avis Wiem, une décision commune ou un avis Achref différent a été saisi dans le procès-verbal, pour ne pas l’effacer. Aucun entraînement, index ni seuil n’est calculé.
