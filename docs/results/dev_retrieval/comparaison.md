# Recherche — questions de développement (24 DEV, pas un test final)

| Modèle | Chunks (taille:chev.) | Titre | Hit@1 | Hit@3 | MRR | Hit@1 FR | Hit@1 EN | Hit@1 AR | Score top-1 avec / sans réponse | Latence p95 (ms) |
|---|---|---|---|---|---|---|---|---|---|---|
| BAAI/bge-m3 | 120:30 (13) | oui | 0.667 | 0.944 | 0.792 | 0.583 | 1.0 | 0.667 | 0.6075 / 0.5088 | 43.6 |

Hit@1 au hasard ≈ 0.167 (1 / nombre de pages). Avec 6 pages, Hit@20 est presque toujours proche de 1 et ne distingue pas les modèles : regarder Hit@1 et MRR. Vérité terrain au niveau page ; 18 questions avec réponse (12 FR, 3 EN, 3 AR) : écarts de quelques points non significatifs.
