# Pré-tri de la banque de questions par la recherche (membre 1)

Modèle : bge-m3 ; corpus : ESPRIM-review-d02ed655afad22b4 (115 passages) ; 1200 questions ; tranches : haut ≥ 0.6, bas < 0.45.

**Ces résultats ne sont pas une vérité terrain.** La page proposée doit être lue par une personne avant toute annotation. Le score ne décide pas si une question a une réponse.

## Score du premier passage selon l'étiquette fournie

| Étiquette fournie | Questions | Score médian | Tranche haute | Tranche basse |
|---|---:|---:|---:|---:|
| Answerable | 393 | 0.549 | 109 | 22 |
| Not_Documented | 310 | 0.515 | 33 | 31 |
| Requires_Administration | 497 | 0.533 | 62 | 37 |

Les étiquettes viennent du fichier d'origine et ne sont pas vérifiées.

## Par langue

| Langue | Questions | Score médian | Tranche haute | Tranche basse |
|---|---:|---:|---:|---:|
| ar | 400 | 0.511 | 24 | 62 |
| en | 400 | 0.537 | 68 | 12 |
| fr | 400 | 0.553 | 112 | 16 |

## Documents proposés en premier

| Document | Titre | Partition | Questions |
|---|---|---|---:|
| DOC004 | Extrait du règlement interne ESPRIM | test_reserved | 318 |
| DOC006 | Présentation mobilité ESPRIT | excluded | 236 |
| DOC002 | Stage de perfectionnement | dev_calibration | 143 |
| DOC003 | Demande et proposition PFE | dev_calibration | 141 |
| DOC014 | Règles du cycle préparatoire extrait web | test_reserved | 140 |
| DOC008 | Clubs et activités ESPRIM | test_reserved | 62 |
| DOC005 | Plans du cycle ingénieur | test_reserved | 58 |
| CAP001 | Formulaire affectation 1 | excluded | 32 |
| DOC009 | Brochure génie informatique | train | 20 |
| DOC011 | Brochure électronique embarquée et télécom | train | 14 |
| DOC010 | Brochure génie mécatronique | train | 11 |
| DOC012 | Brochure systèmes automatisés et maintenance | train | 9 |
| IMG003 | Plan préparatoire physique1 | test_reserved | 6 |
| DOC013 | Brochure génie industriel froid et climatisation | validation | 4 |
| CAP002 | Formulaire affectation 2 | excluded | 3 |
| IMG001 | Plan préparatoire techno1 | test_reserved | 2 |
| IMG005 | Plan préparatoire chimie1 | test_reserved | 1 |

587 questions ont en premier un document réservé au test : elles ne doivent pas devenir des paires d'entraînement.

## Par catégorie (du plus mal couvert au mieux couvert)

| Catégorie | Questions | Score médian | Tranche basse | Document le plus proposé |
|---|---:|---:|---:|---|
| Vie étudiante et clubs | 120 | 0.498 | 13 | DOC008 |
| Questions générales et assistance | 120 | 0.503 | 16 | DOC004 |
| Emploi du temps et organisation | 120 | 0.518 | 23 | DOC004 |
| Services et informations pratiques | 120 | 0.522 | 11 | DOC004 |
| Procédures administratives | 120 | 0.530 | 6 | DOC002 |
| Admission et inscription | 120 | 0.539 | 1 | DOC006 |
| Stages et projets | 120 | 0.551 | 10 | DOC002 |
| Examens et résultats | 120 | 0.556 | 4 | DOC004 |
| International et mobilité | 120 | 0.560 | 3 | DOC006 |
| Formations et parcours académiques | 120 | 0.566 | 3 | DOC014 |

## Cohérence entre langues

Intentions posées dans au moins deux langues : 70. Même document majoritaire en premier dans toutes les langues : 22.

| Paire de langues | Même document | Total |
|---|---:|---:|
| ar-en | 31 | 67 |
| ar-fr | 32 | 68 |
| en-fr | 32 | 67 |

Une intention dont le document majoritaire change selon la langue est un cas à examiner pour la recherche interlingue (ou une intention trop large).
