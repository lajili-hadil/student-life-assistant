# Calibration V1 R2 — corrections après retour de Wiem

Révision technique du 4 décembre 2026, **approuvée pour calibration par Achref et Wiem, décision commune du 5 décembre 2026**. Ce dossier est distinct de `calibration/v1` et `calibration/v2`, laissés inchangés. L’origine assistée par IA reste indiquée. Aucun seuil ni index exécuté n’est déclaré.

## Changements demandés

1. **Dix reformulations exactement, selon le dernier message de Wiem.** FR-006 à FR-010, EN-006 à EN-008, AR-008 et AR-009 sont précisés par « stage d’été », « summer internship » ou « التربص الصيفي ». CAL-EN-009 contenait déjà summer et reste inchangé. CAL-AR-010 conserve sa formulation précédente sur la rémunération, sans ajout. Les refus PFE ne sont pas transformés en stages d’été.
2. **CAL-AR-013 reliée à DEV006.** Le lien concerne la même intention de délivrance unique ; DEV006 porte sur DOC002 et CAL-AR-013 sur le PFE DOC003. La preuve et la page gold de cette dernière restent DOC003 p1.
3. **Versionnement indépendant.** Les annotations, le tableau de relecture, le snapshot, les différences et leurs empreintes sont regroupés ici, sans remplacer V1/V2. La R2 envoyée précédemment est archivée dans `historique/` pour suivre exactement les modifications.

| Langue | Mention été/summer/الصيفي, positives avant → après | Mention, refus avant → après |
|---|---:|---:|
| FR | 5 → 5 | 0 → 5 |
| EN | 4 → 4 | 1 → 4 |
| AR | 3 → 3 | 0 → 2 |
| Total | 12 → 12 | 1 → 11 |

Comptage par mots complets : « société » ne compte pas comme « été ». Cette modification réduit le déséquilibre de cette mention entre les labels, sans établir une égalité parfaite ni prouver l’absence de tout biais. Le résultat 12 positives / 11 refus suit les dix ajouts demandés ; un résultat 12/12 nécessiterait un onzième ajout non demandé.

## Contrat conservé et provenance

- 30 questions : 5 avec réponse et 5 refus proches par langue FR/EN/AR.
- Identifiants, langues, `answerable`, réponses de référence, pages gold et les 18 citations inchangés par rapport à la R2 envoyée. Les preuves ont de nouveau été retrouvées dans les PDF.
- Wiem confirme le **commit de référence** `2638fe1f8fb3f2a0bba7592714b5ceab3dc23efd` et les empreintes DOC002/DOC003. Son index de calibration **sera construit** sur ce commit avec `CORPUS_SNAPSHOT=core` : sa construction n’est pas déclarée réalisée. Les deux PDF locaux ont été comparés aux blobs de ce commit.
- `corpus_id` historique du lot conservé : `ESPRIM-DOC002-DOC003-7c315cfaca3a`. Le snapshot core prévu porte `ESPRIM-core-6470bd3da9b7a6a6` et figure séparément dans `planned_corpus_id`. Il s’agit de deux conventions d’identification pour les deux PDF dont les empreintes sont enregistrées. Le consommateur doit effectuer ce rapprochement explicitement ; ne pas désactiver un contrôle de corpus pour le contourner.
- Les 15 refus sont valides uniquement pour ces six pages et devront être revalidés si le corpus change, en priorité CAL-FR-006 / DEV019 et CAL-FR-007 / DEV020.
- Les accords explicites d’Achref et Wiem sur les 30 annotations sont consignés dans le [dossier de revue](../../../../docs/membre4/calibration_review_2026-12-05/README.md). `approved_for_calibration=true`, `human_review_status=approved`, relecteurs et date sont enregistrés. Les questions, labels, réponses et citations sont identiques à la version approuvée ; l’archive avant approbation et son SHA256 sont conservés. Training et test final restent non approuvés.

## Fichiers et prochaine étape

`calibration_annotations.jsonl` est la source annotée complète. `calibration_core_gold_pages.jsonl` est une projection minimale des mêmes 30 questions, pas un second lot ; elle ne porte pas les statuts, donc contrôler le snapshot avant de la charger. `TABLEAU_RELECTURE.csv` contient des colonnes distinctes pour les avis Achref et Wiem et la date finale. `changes_from_r2_sent.json` décrit chaque changement. `VERIFICATION_TECHNIQUE.json` et `SHA256SUMS.txt` permettent de contrôler le lot.

La décision commune et le PV sont complets. Wiem peut construire son index sur le commit de référence en core puis régler son seuil sur les scores de son pipeline. Les empreintes ont été actualisées pour les métadonnées d’approbation ; aucune performance de modèle n’en est déduite.

### Intégrité portable sous Windows

Le manifeste du lot et les deux PDF restent vérifiés **octet par octet**. Les 44 textes protégés externes au lot sont vérifiés avec une politique explicite `sha256_utf8_lf` : décodage UTF-8 strict, remplacement CRLF par LF seulement, puis SHA256. Les caractères, espaces, clés JSON et contenus restent contrôlés. Aucun parsing/réencodage JSON n’est utilisé pour ce contrôle. Les anciennes empreintes sont conservées comme historique ; leur correspondance au commit de référence a été vérifiée avant migration. Les régressions testent LF/CRLF, mutation de contenu et altération binaire.

Ce lot ne contient pas les 90 du test final ni la nouvelle banque de 1 200 questions de la PR #12. Les intentions, traductions et paraphrases utilisées en calibration restent exclues du test final. Les limites précédentes subsistent : corpus de six pages, petit effectif, intentions non appariées entre langues et couverture DOC003 limitée. Aucun seuil ni résultat final n’est calculé ici.

Pour vérifier depuis la racine du dépôt :

```bash
python scripts/membre4/check_calibration_v1_r2.py
```

Les PDF sont déjà versionnés dans `data/raw/stages_pfe/` ; ils ne sont pas dupliqués dans ce dossier. Le pack envoyé pour relecture inclut ces deux PDF à leurs chemins de dépôt.
