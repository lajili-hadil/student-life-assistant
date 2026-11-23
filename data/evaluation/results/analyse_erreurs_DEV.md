# Analyse des erreurs du diagnostic DEV

11 des 18 questions positives n’ont pas une page attendue au rang 1. Il s’agit de recherche lexicale uniquement, pas de réponses générées.

Questions avec meilleur score nul : DEV013, DEV016, DEV017, DEV018, DEV021, DEV022, DEV023, DEV024. Les cinq questions arabes ont des scores lexicaux nuls : leur classement découle du départage déterministe des égalités. Le Recall@5 élevé sur six pages ne prouve donc pas une compréhension de l’arabe.

Les cas individuels sont dans bm25_dev_top1_errors.jsonl. L’analyse sémantique humaine, les embeddings, le reranker, le refus et la génération restent à mesurer. Ce diagnostic ne doit pas être cité comme résultat du test final.
