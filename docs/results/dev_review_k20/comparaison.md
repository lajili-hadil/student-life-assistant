# Recherche — questions de développement (24 DEV, pas un test final)

| Modèle | Chunks (taille:chev.) | Titre | Hit@1 | Hit@3 | MRR | Hit@1 FR | Hit@1 EN | Hit@1 AR | Score top-1 avec / sans réponse | Latence p95 (ms) |
|---|---|---|---|---|---|---|---|---|---|---|
| BAAI/bge-m3 | 300:50 (115) | oui | 0.611 | 1.0 | 0.796 | 0.5 | 1.0 | 0.667 | 0.5943 / 0.5323 | 69.6 |

Corpus : ESPRIM-review-d02ed655afad22b4, 83 pages. Hit@1 au hasard ≈ 0.012. Vérité terrain au niveau page ; 18 questions avec réponse (12 FR, 3 EN, 3 AR) : des écarts de quelques points ne sont pas significatifs.
