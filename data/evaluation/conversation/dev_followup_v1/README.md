# Conversations DEV — suivi et contrôles indépendants

18 cas : six scénarios déclinés en FR/EN/AR, dont 12 suivis et 6 questions indépendantes avec historique non pertinent. Quinze cas avec preuve dans DOC002/DOC003 ; trois refus provisoires sur le remplacement d'une lettre de PFE perdue. La délivrance unique n'établit pas une interdiction de remplacement : refuser ou demander une clarification, sans inventer une procédure.

Le jeu est assisté par IA et non validé humainement. `approved_for_evaluation`, training, calibration et final_test sont false. Les scénarios recoupent volontairement les intentions core DEV/calibration : ce n'est ni un nouveau test indépendant ni une extension du test final. Aucun document test_reserved n'est utilisé.

Chaque cas contient history (Turn user/assistant), question, reference_standalone_query, should_use_history, réponse proposée dans la langue du cas, gold_pages, evidence et history_evidence. Les citations françaises sont contrôlées littéralement dans le corpus core ; la qualité des traductions, des réponses et de la référence de reformulation demande encore une relecture. Le CSV RELECTURE_18_A_COMPLETER.csv conserve les champs humains vides. Le générateur s'arrête si une annotation humaine a été saisie.

Cas 001/002 : compléter un contexte de stage d'été. Cas 003 : changer explicitement de stage d'été vers PFE sans confondre les deux procédures. Cas 004 : suivi sans procédure documentée. Cas 005 : question autonome dans un nouvel objet. Cas 006 : question autonome commençant par « Pour… » / « بالنسبة… », qui expose des faux positifs du détecteur de suivi actuel.

## Ablation reproductible

`python -m scripts.run_followup_eval --model bm25 --allow-provisional --out tmp/followup_bm25.json`

Même corpus core, chunk_size 300, overlap 50 et k=20 pour raw / rewritten. Le runner appelle exactement rewrite_query de M3 avec l'historique, puis le retriever. Il compare Hit@k / Recall@k / MRR@10 / nDCG par langue et distingue les questions indépendantes. Les trois refus sont exclus des métriques positives ; cette ablation ne mesure pas la qualité du refus ni la fidélité d'une réponse générée. Aucune modification du pipeline applicatif n'est faite ici : Oumaima doit toujours brancher la reformulation en amont du retrieval/reranking pour appliquer 0003.

Remplacer `--model bm25` par `--model bge-m3` ou `e5-base` pour l'ablation M1 après revue (ces modes peuvent charger un modèle). Sans --allow-provisional, les cas doivent être approuvés humainement ET approved_for_evaluation=true. Tous les résultats de cette petite banque restent des diagnostics DEV. Ne pas ajuster le seuil de refus ni les hyperparamètres sur le test final.

Le premier contrôle BM25 local, sans téléchargement, est dans docs/membre4/integration_2026-12-09/bm25_followup_diagnostic.json. Il met en évidence deux requêtes indépendantes modifiées par rewrite_query (FR et AR, cas006). Ce constat ne prouve pas un gain global ; il est fourni à M3/M5 comme cas de régression. Les métriques sont des observations provisoires sur seulement six scénarios appariés entre langues.
