# Recherche — questions de développement (24 DEV, pas un test final)

| Modèle | Chunks (taille:chev.) | Titre | Hit@1 | Hit@3 | MRR | Hit@1 FR | Hit@1 EN | Hit@1 AR | Score top-1 avec / sans réponse | Latence p95 (ms) |
|---|---|---|---|---|---|---|---|---|---|---|
| BAAI/bge-m3 | 300:50 (6) | oui | 0.778 | 1.0 | 0.889 | 0.667 | 1.0 | 1.0 | 0.5809 / 0.5005 | 59.9 |

Corpus : ESPRIM-core-6470bd3da9b7a6a6, 6 pages. Hit@1 au hasard ≈ 0.167. Avec si peu de pages, Hit@20 est presque toujours proche de 1 : regarder Hit@1 et MRR. Vérité terrain au niveau page ; 18 questions avec réponse (12 FR, 3 EN, 3 AR) : des écarts de quelques points ne sont pas significatifs.
