# Recherche — questions de développement (24 DEV, pas un test final)

| Modèle | Chunks (taille:chev.) | Titre | Hit@1 | Hit@3 | MRR | Hit@1 FR | Hit@1 EN | Hit@1 AR | Score top-1 avec / sans réponse | Latence p95 (ms) |
|---|---|---|---|---|---|---|---|---|---|---|
| bm25 | 120:30 (13) | oui | 0.389 | 0.667 | 0.553 | 0.5 | 0.333 | 0.0 | 4.8015 / 1.9796 | 0.1 |
| bm25 | 300:50 (6) | oui | 0.389 | 1.0 | 0.63 | 0.5 | 0.333 | 0.0 | 3.4244 / 1.6437 | 0.1 |
| BAAI/bge-m3 | 120:30 (13) | oui | 0.611 | 0.944 | 0.782 | 0.583 | 0.667 | 0.667 | 0.6054 / 0.5068 | 85.0 |
| BAAI/bge-m3 | 300:50 (6) | oui | 0.778 | 1.0 | 0.889 | 0.667 | 1.0 | 1.0 | 0.5809 / 0.5005 | 26.6 |

Corpus : ESPRIM-core-6470bd3da9b7a6a6, 6 pages. Hit@1 au hasard ≈ 0.167. Avec si peu de pages, Hit@5 est presque toujours proche de 1 : regarder Hit@1 et MRR. Vérité terrain au niveau page ; 18 questions avec réponse (12 FR, 3 EN, 3 AR) : des écarts de quelques points ne sont pas significatifs.
