# Brouillons historiques — interdits pour la calibration active

calibration_a_revalider.jsonl et revue_refus_proches.jsonl ne sont pas des jeux approuvés pour régler un seuil. Ils contiennent des références au corpus étendu, dont des sources réservées au test. Ne pas les charger par glob pour calibration, entraînement ou sélection de modèle. Les fichiers restent inchangés pour la traçabilité et les contrôles de recoupement.

Le lot approuvé est ../v1_r2/calibration_annotations.jsonl, sur DOC002/DOC003 (core). Voir docs/membre4/integration_2026-12-09/integration_policy.json et le helper load_approved_calibration de src.common.source_policy. Toute extension exige une revalidation distincte sans réutiliser le test final ni ses sources réservées.
