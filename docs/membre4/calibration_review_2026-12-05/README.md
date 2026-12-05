# Relecture des 30 questions de calibration

**Décision commune Achref/Wiem approuvée le 5 décembre 2026.** Les 15 réponses restent soutenues par leurs 18 citations et les 15 refus sont validés pour les six pages DOC002/DOC003. Les questions, labels, réponses et preuves n’ont pas changé ; seules les métadonnées d’approbation et leurs empreintes ont été actualisées. La revue technique reste attribuée à Codex (IA), les accords humains aux deux membres.

La PR #13 est fusionnée dans develop au commit `54ed1746f6fdd2967442646cc0e6105ee25f95a1`. Le corpus convenu avec Wiem garde pour référence `2638fe1f8fb3f2a0bba7592714b5ceab3dc23efd`, snapshot core ; la construction de son index est annoncée, sans résultat d’exécution fourni. Les empreintes des deux PDF sont identiques à celles du lot et aux fichiers de ce commit de référence.

## Lire et décider

1. Ouvrir **[QUESTIONS_REPONSES_PREUVES_30.md](QUESTIONS_REPONSES_PREUVES_30.md)** : les 30 questions, leur réponse ou une formulation de refus proposée, la page et le texte source sont réunis au même endroit.
2. Le fichier **PV_RELECTURE_COMMUNE_A_COMPLETER.csv** conserve son nom pour les liens existants, mais est désormais **complété** : avis Achref, avis final Wiem, décision commune et date du 5 décembre 2026 sur les 30 lignes.
3. `approved_for_calibration=true`, les relecteurs et la date sont enregistrés dans les 30 annotations et le snapshot. Wiem peut construire son index core et lancer sa calibration ; aucune exécution d’index ni mesure de seuil n’a encore été communiquée.

`APPROBATION_ACHREF.json` et `APPROBATION_WIEM.json` consignent les accords sur les 30 qid et l’empreinte exacte de la version avant mise à jour des statuts. `ANNOTATIONS_AVANT_APPROBATION.jsonl` préserve ces octets. `DECISION_COMMUNE_2026-12-05.json` lie les accords, le contenu substantiel inchangé et le SHA256 de la version approuvée. Les mentions d’attente dans l’ancien accord individuel d’Achref décrivent son état historique, remplacé par cette décision commune.

Dans son dernier message fourni par Achref, Wiem donne explicitement son accord final sur les 30 annotations et déclare la décision commune du 5 décembre 2026. Cet accord est consigné sur cette base ; aucune signature cryptographique ou réunion en personne n’est inventée. La validation autorise la calibration sur le corpus core convenu, pas le training ou l’usage comme test final.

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

Après approbation, le second script vérifie la décision commune, les empreintes, le contenu lié aux accords et le PV complété, puis conserve les supports sans les régénérer. Toute différence de contenu ou d’approbation provoque un échec. Aucun entraînement, index ni seuil n’est calculé.

Le problème Windows sur `eval_question_v2.schema.json` était une différence LF/CRLF. Le vérificateur normalise uniquement ces fins de ligne pour les textes protégés, sans ignorer leurs caractères ou espaces. Les fichiers du lot approuvé et les PDF restent contrôlés sur leurs octets exacts.

`VALIDATION_WINDOWS_LF_CRLF.json` consigne deux vrais checkouts Git avec `core.autocrlf=true` et `false` : vérificateur réussi dans les deux cas ; mutation d’une clé du schema et altération d’un PDF rejetées. Les 65 tests unitaires passent. Récupérer ensemble le nouveau vérificateur, son helper `calibration_integrity.py`, le rapport d’intégrité et le lot approuvé ; ne pas mélanger un ancien script avec les nouveaux fichiers d’approbation.
