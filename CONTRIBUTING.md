# Règles de travail

## Branches

| Branche | Rôle |
|---|---|
| `main` | Version stable, démontrable. Mise à jour à chaque jalon depuis `develop`. |
| `develop` | Intégration. Toutes les PR arrivent ici. |
| `feature/retrieval` | M1 — ingestion, embeddings, recherche |
| `feature/reranking` | M2 — reranker, refus, vérification |
| `feature/generation` | M3 — LLM, prompts, citations |
| `feature/data-eval` | M4 — corpus, jeux de données, évaluation |
| `feature/app` | M5 — API, interface, Docker |

Pour une tâche précise, on peut créer une sous-branche : `feature/retrieval-chunking`, `fix/rtl-affichage`, etc.

## Cycle de travail

```bash
git checkout develop && git pull
git checkout feature/retrieval
git merge develop                 # récupérer le travail des autres
# ... travail ...
git add . && git commit -m "retrieval: ajoute la recherche hybride BM25"
git push
# puis ouvrir une pull request feature/retrieval → develop sur GitHub
```

## Messages de commit

Format : `<module>: <ce qui change>`, au présent.
Modules : `ingestion`, `retrieval`, `reranking`, `generation`, `eval`, `data`, `api`, `app`, `common`, `docs`, `ci`.

## Pull requests

- Une PR = un sujet. Éviter les PR de plus de 400 lignes.
- Au moins une relecture par un autre membre.
- Tests verts (la CI tourne automatiquement).
- Résultats d'expérience : joindre le tableau de métriques dans la description.

## Sources documentaires et fichiers hors Git

Les sources documentaires du projet (PDF, images et plans Excel) sont versionnées dans `data/raw/`, à la demande explicite du membre 4, avec leurs empreintes dans le registre. Les dates et versions originales sont conservées. `.gitattributes` préserve leurs octets pour que les vérifications SHA256 soient reproductibles après clonage.

On ne pousse jamais :

- Les poids de modèles (`models/`, `*.safetensors`, `*.bin`) : les partager via Hugging Face Hub ou Google Drive, et noter le lien dans `docs/models.md`.
- Le fichier `.env` et toute clé ou token.

## Formats partagés

`src/common/schemas.py` et `src/common/interfaces.py` sont le contrat entre les modules. Les modifier demande l'accord de l'équipe et une PR dédiée.

## Expériences

Chaque expérience est reproductible : script dans `training/` ou `src/evaluation/`, graine fixée, configuration notée, résultats dans `docs/results/`.
