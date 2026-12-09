# Passation M4 pour l'intégration — 9 décembre 2026

## 1. Statuts fixes pour le filtrage

Le statut structuré est `data/corpus/manifest.json[].status`, importé par pg_index comme `source_status`. Valeur acceptée : uniquement `validated`. `draft`, `expired`, valeur absente/inconnue/non textuelle sont rejetés. `verification_status` reste un commentaire de provenance libre ; aucune recherche de sous-chaîne comme « valid » ou « école » ne doit en faire un statut.

Helper fourni : `src.common.source_policy.source_is_validated(manifest_entry)`. Le schéma partagé n'est pas modifié. Oumaima peut appeler ce helper ou appliquer l'égalité stricte dans son filtre SQL. Ce helper n'est pas branché automatiquement dans ses routes. Conserver la sélection du snapshot, content_usable, les locators, la version et les warnings. Une validation rapportée de l'école n'efface pas le millésime 2024/2025–2026 et n'établit pas des modalités actuelles.

`integration_policy.json` formalise ces règles. Ne pas utiliser status=validated comme preuve d'autorisation de diffusion publique.

## 2. Jeu multi-tour livré séparément

`data/evaluation/conversation/dev_followup_v1/` : 18 cas FR/EN/AR, 12 suivis, 6 contrôles indépendants. History, question courante, référence autonome, réponse dans la langue, action attendue, gold et citations sont inclus. Les histoires initiales sont aussi appuyées par des citations. Le jeu est assisté par IA et pending, avec tableau de revue humaine ; aucun flag n'est approuvé automatiquement.

Runner : `python -m scripts.run_followup_eval --model bm25 --allow-provisional --out tmp/followup_bm25.json`. Il produit les comparaisons raw/rewritten par langue et signale les contrôles indépendants modifiés. Le diagnostic BM25 fourni est un essai de développement, pas un résultat validé ni une inférence sur les 90 du test. Le branchement de la reformulation avant retrieval/reranking reste le travail M5 de 0003. Hadil/Mouhib peuvent relire les cas et le runner avant de publier une ablation M1 validée.

## 3. Calibration v2 exclue

`calibration/v2/calibration_a_revalider.jsonl` et `revue_refus_proches.jsonl` sont des brouillons historiques, non autorisés pour le réglage du seuil ou le choix de modèle. Ils ne doivent pas être chargés par glob. Les conserver permet la traçabilité et les contrôles de recoupement ; leurs mentions de DOC004/DOC005 ne rendent pas ces sources disponibles pour calibrer.

Seul lot autorisé ici : `data/evaluation/calibration/v1_r2/calibration_annotations.jsonl`, 30 annotations approuvées, corpus core DOC002/DOC003. Les scripts M2 actifs observés sur develop pointent vers ce fichier. Le nouveau helper `load_approved_calibration(data_dir)` vérifie le chemin, les 30 qid uniques, les flags d'approbation et les références core. Il rejette explicitement un chemin v2 ou une référence hors DOC002/DOC003. Il est fourni pour intégration ; les scripts M2 existants n'ont pas été réécrits dans cette PR. Il ne remplace pas le contrôle d'intégrité signé par les accords/hashes du lot.

La validité du seuil sur core ne démontre pas sa validité sur review. Toute revalidation du refus sur review doit garder les sources et questions réservées au test hors de la calibration. Les 90 candidats du test, toujours en cours de revue dans #33, ne sont utilisés ni modifiés ici.

## 4. URL et droits d'ouverture

`document_access_registry.json` donne les six documents demandés (DOC004/005/006/008/CAP001/002), leur fichier, SHA256, warning, statut et référence Git au commit de départ. Pour ces six documents, aucune URL officielle n'est renseignée dans le manifest. Le lien Git est un repère de dépôt, non une URL officielle de l'école et pas une garantie d'accès public. Il peut nécessiter l'authentification GitHub.

L'autorisation institutionnelle de redistribution n'est pas consignée. Le registre porte donc `public_serving_authorization=not_recorded`, `public_download_route=null`. La route M5 `/api/documents/{doc_id}` existe déjà ; son mode `DOCUMENTS_PUBLIC_ONLY=1` exclut ces six fichiers user_provided. Conserver ce réglage pour une exposition publique. Le helper may_serve_public_document n'autorise que la valeur explicite authorized ; il ne déduit pas l'autorisation d'un document validé ou présent sur GitHub. L'API ne doit pas exposer ces fichiers en téléchargement public sur cette seule base. Une démo en contexte autorisé n'est pas assimilée automatiquement à une diffusion publique.

À compléter avec l'école / détenteur : pour chaque doc_id, URL officielle ou route applicative autorisée, public visé, autorisation, référence et date de l'accord, restrictions d'accès éventuelles. Les captures proviennent d'un formulaire partiel et gardent leurs réserves de contexte. Aucun endpoint de téléchargement ni changement de permission n'est introduit dans cette passation. Une future route devra utiliser une liste de doc_id autorisés et un chemin contrôlé sous data/raw, sans accepter un chemin arbitraire du client.

## Responsabilités restantes

Oumaima : brancher les filtres/source_status et la reformulation en amont, puis les ouvertures autorisées. Hadil/Mouhib : revue du jeu de suivi et mesure M1. Wiem : préserver l'isolation core/calibration et revalider son périmètre si nécessaire. Achref/école : obtenir les URL/droits manquants et terminer les validations humaines du test et des conversations. Cette passation ne désigne pas le compte Kaggle et ne prétend pas à une relecture humaine des textes arabes de l'interface.
