# Calibration V1 R2 — corrections après retour de Wiem

Révision technique du 4 décembre 2026, **en attente de relecture humaine finale conjointe Achref/Wiem**. Ce dossier est distinct de `calibration/v1` et `calibration/v2`, laissés inchangés. L’origine assistée par IA reste indiquée ; aucune approbation finale ou mesure de seuil n’est déclarée.

## Changements demandés

1. **Mention du stage d’été équilibrée entre labels.** Onze refus portant sur DOC002 sont précisés par « stage d’été », « summer internship » ou « التربص الصيفي ». CAL-EN-009 contenait déjà summer et reste inchangé. Les refus PFE ne sont pas transformés en stages d’été.
2. **CAL-AR-013 reliée à DEV006.** Le lien concerne la même intention de délivrance unique ; DEV006 porte sur DOC002 et CAL-AR-013 sur le PFE DOC003. La preuve et la page gold de cette dernière restent DOC003 p1.
3. **Versionnement indépendant.** Les annotations, le tableau de relecture, le snapshot, les différences et leurs empreintes sont regroupés ici, sans remplacer V1/V2. La R2 envoyée précédemment est archivée dans `historique/` pour suivre exactement les modifications.

| Langue | Mention été/summer/الصيفي, positives avant → après | Mention, refus avant → après |
|---|---:|---:|
| FR | 5 → 5 | 0 → 5 |
| EN | 4 → 4 | 1 → 4 |
| AR | 3 → 3 | 0 → 3 |
| Total | 12 → 12 | 1 → 12 |

Comptage par mots complets : « société » ne compte pas comme « été ». Cette modification retire cette corrélation marginale entre mot et label ; elle ne prouve pas l’absence de tout biais ni une qualité de calibration donnée.

## Contrat conservé et provenance

- 30 questions : 5 avec réponse et 5 refus proches par langue FR/EN/AR.
- Identifiants, langues, `answerable`, réponses de référence, pages gold et les 18 citations inchangés par rapport à la R2 envoyée. Les preuves ont de nouveau été retrouvées dans les PDF.
- Wiem confirme le snapshot **core**, commit `2638fe1f8fb3f2a0bba7592714b5ceab3dc23efd`, et les empreintes DOC002/DOC003. Les deux PDF locaux ont aussi été comparés aux blobs de ce commit.
- `corpus_id` historique du lot conservé : `ESPRIM-DOC002-DOC003-7c315cfaca3a`. Le snapshot du pipeline porte `ESPRIM-core-6470bd3da9b7a6a6` et figure séparément dans `indexed_corpus_id`. Il s’agit de deux conventions d’identification pour les deux PDF dont les empreintes sont enregistrées. Le consommateur doit effectuer ce rapprochement explicitement ; ne pas désactiver un contrôle de corpus pour le contourner.
- Les 15 refus sont valides uniquement pour ces six pages et devront être revalidés si le corpus change, en priorité CAL-FR-006 / DEV019 et CAL-FR-007 / DEV020.
- Achref a déclaré avoir relu et validé la R2 précédente ; Wiem a communiqué ses vérifications techniques et ces trois propositions. **La relecture finale des présentes formulations par les deux membres reste à consigner** : `approved_for_calibration=false`, `human_review_status=pending` et `reviewer=null` restent explicites.

## Fichiers et prochaine étape

`calibration_annotations.jsonl` est la source annotée complète. `calibration_core_gold_pages.jsonl` est une projection minimale des mêmes 30 questions, pas un second lot ; elle ne porte pas les statuts, donc contrôler le snapshot avant de la charger. `TABLEAU_RELECTURE.csv` contient des colonnes distinctes pour les avis Achref et Wiem et la date finale. `changes_from_r2_sent.json` décrit chaque changement. `VERIFICATION_TECHNIQUE.json` et `SHA256SUMS.txt` permettent de contrôler le lot.

Les deux membres complètent la relecture puis font une révision explicite des statuts et des empreintes. Wiem peut ensuite figer la révision approuvée et régler son seuil sur les scores de son pipeline. Le présent contenu est enregistré et identifié, mais **ne remplace pas cette approbation**. Ne pas modifier le manifeste à la main pour faire passer un contrôle d’intégrité.

Ce lot ne contient pas les 90 du test final ni la nouvelle banque de 1 200 questions de la PR #12. Les intentions, traductions et paraphrases utilisées en calibration restent exclues du test final. Les limites précédentes subsistent : corpus de six pages, petit effectif, intentions non appariées entre langues et couverture DOC003 limitée. Aucun seuil ni résultat final n’est calculé ici.

Pour vérifier depuis la racine du dépôt :

```bash
python scripts/membre4/check_calibration_v1_r2.py
```

Les PDF sont déjà versionnés dans `data/raw/stages_pfe/` ; ils ne sont pas dupliqués dans ce dossier. Le pack envoyé pour relecture inclut ces deux PDF à leurs chemins de dépôt.
