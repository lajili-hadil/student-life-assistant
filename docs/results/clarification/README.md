# Clarification des questions courtes : choix du score minimal

Mesure du 10 décembre 2026 sur le PC d'Hadil, mode CPU réel (`.env.demo-cpu` : bge-m3, reranker bge-reranker-v2-m3,
corpus review, sans LLM). Script : `python -m scripts.clarification_scores --env-file .env.demo-cpu`. Résultats
détaillés : `scores_questions_courtes.csv` (24 questions courtes, 5 passages chacune). Ces questions ont été écrites
pour cette mesure : aucune ne vient des candidates du test final.

| Cas | Questions | Meilleur score |
|---|---|---|
| Sous le seuil, document pertinent retrouvé | plan d'étude (DOC005), bourse (DOC004), absence (DOC004), clubs (DOC008) | 0.179 à 0.513 |
| Sous le seuil, aucun document pertinent | paiement, emploi du temps, parking, cantine, wifi, transport, payment, parking (en) | 0.0001 à 0.013 |
| Arabe sans traduction LLM | الدفع، الغيابات، موقف السيارات، التربص | 0.0002 à 0.0011 |

Choix : `CLARIFY_MIN_SCORE=0.05`, entre 0.013 et 0.179 (facteur 4 de marge de chaque côté). Un document sous ce score
n'est jamais proposé ; sans document au-dessus, le refus habituel s'applique (« paiement » est refusé au lieu de
proposer la demande de PFE).

Limites :
- « frais de scolarité » retrouve bien DOC004, mais avec un score de 0.0011 : il reste refusé.
- En arabe sans traduction par le LLM (mode CPU), les scores restent sous 0.002 : pas de clarification, refus habituel.
  Avec la traduction LLM (mode GPU, `RERANK_LLM_TRANSLATE_LANGS=ar`), les scores sont à l'échelle du français.
- 24 questions seulement : le seuil est à revoir si des documents sans rapport réapparaissent.
