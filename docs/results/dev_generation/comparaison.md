# Génération — questions de développement

| Configuration | n | langue OK | citations OK | refus OK | phrases soutenues | p95 (ms) |
|---|---|---|---|---|---|---|
| gen_fake__fake | 6 | 1 | 1 | 0.833 | 0.5 | 0.1 |

Jeu de démonstration : le `MockRetriever` renvoie toujours un passage. Le refus sur la question sans réponse ne peut donc pas être reproduit, et le taux de phrases soutenues ne mesure que la présence des marqueurs. Ces chiffres valident le contrat, pas la qualité du modèle.
