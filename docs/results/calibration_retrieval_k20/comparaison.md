# Recherche — questions de développement (24 DEV, pas un test final)

| Modèle | Chunks (taille:chev.) | Titre | Hit@1 | Hit@3 | MRR | Hit@1 FR | Hit@1 EN | Hit@1 AR | Score top-1 avec / sans réponse | Latence p95 (ms) |
|---|---|---|---|---|---|---|---|---|---|---|
| BAAI/bge-m3 | 300:50 (6) | oui | 0.733 | 1.0 | 0.867 | 0.6 | 0.8 | 0.8 | 0.5735 / 0.5241 | 68.3 |

Corpus : ESPRIM-core-6470bd3da9b7a6a6, 6 pages. Hit@1 au hasard ≈ 0.167. Avec si peu de pages, Hit@20 est presque toujours proche de 1 : regarder Hit@1 et MRR. Vérité terrain au niveau page ; 15 questions avec réponse (5 FR, 5 EN, 5 AR) : des écarts de quelques points ne sont pas significatifs.
