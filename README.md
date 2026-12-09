# Academic and Student-Life Assistant

Assistant universitaire trilingue (FR / EN / AR) fondé sur le RAG : recherche dense affinée, reranking, génération par LLM open source et citations des sources officielles.

Projet du module **Deep Learning avancé** — équipe de 5 personnes. Le cahier des charges est dans [`docs/cahier_des_charges.docx`](docs/cahier_des_charges.docx).

## Pipeline

```
question → détection de langue → recherche dense (+ BM25) → reranking → seuil de refus
        → génération avec citations → (vérification NLI) → réponse + sources
```

## Organisation du code

| Dossier | Contenu | Responsable |
|---|---|---|
| `src/common/` | Formats d'échange partagés (`schemas.py`) et interfaces (`interfaces.py`) | Toute l'équipe |
| `src/ingestion/` | Extraction des PDF, nettoyage, chunking avec numéro de page | M1 |
| `src/retrieval/` | Embeddings, index pgvector, recherche dense et hybride | M1 |
| `src/reranking/` | Cross-encoder, seuil de refus, vérification NLI | M2 |
| `src/generation/` | LLM, prompts, citations, reformulation de la question | M3 |
| `src/evaluation/` | Métriques (Recall@k, MRR, fidélité, refus) et banc d'évaluation | M4 |
| `src/api/` | API FastAPI | M5 |
| `src/app/` | Interface de chat (Gradio ou Streamlit) | M5 |
| `training/` | Scripts d'entraînement : `embeddings/`, `reranker/`, `llm_lora/` | M1, M2, M3 |
| `data/` | `raw/` (PDF, non versionnés), `processed/`, `eval/` (jeux de test) | M4 |
| `notebooks/` | Explorations ; ne pas y mettre de code utilisé par le pipeline | Tous |
| `docs/decisions/` | Décisions d'architecture | Tous |

## Démarrage

```bash
git clone <url-du-repo>
cd student-life-assistant
python -m venv .venv && source .venv/bin/activate   # Windows : .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
docker compose up -d db          # PostgreSQL + pgvector
pytest
```

Lancer l'API : `uvicorn src.api.main:app --env-file .env` (copier `.env.example` en `.env`).

`/health` répond dès le démarrage ; `/ready` renvoie 503 tant que le pipeline n'est pas chargé et préchauffé.

`API_TIMEOUT_S` (60 s par défaut, attente comprise) : au-delà, `/api/chat` renvoie 504.

`POST /api/feedback` enregistre les 👍/👎 de l'interface dans PostgreSQL (`DATABASE_URL`, table `feedback`
créée au démarrage). Si la base est injoignable il répond 503 ; `/api/chat` et `/ready` ne sont pas
affectés. Les journaux ne contiennent jamais le texte des questions ni des réponses.

`GET /api/documents/{doc_id}` ouvre les documents sources : seulement ceux du manifest de `CORPUS_DIR` et du
snapshot `CORPUS_SNAPSHOT`, et par défaut (`DOCUMENTS_PUBLIC_ONLY=1`) seulement les sources publiques.
`DOCUMENTS_PUBLIC_ONLY=0` sert aussi les sources « fournies pour le projet local » (redistribution non
autorisée) : à réserver à un usage local, après accord de M4. Derrière un tunnel public (démo Kaggle ou
Colab), toute personne qui a l'URL pourrait les télécharger : garder `1`. `GET /api/documents` liste les
`doc_id` servables ; l'interface ne met un lien que pour eux. `API_PUBLIC_URL` (défaut : `API_URL`) est
l'adresse de l'API vue par le navigateur, utilisée pour ces liens.

Lancer l'interface de chat (Gradio), dans un second terminal et l'API démarrée :

```bash
pip install -r requirements-app.txt
python -m src.app.main      # http://127.0.0.1:7860 ; API_URL (défaut http://127.0.0.1:8000) : adresse de l'API
```

## Règles de travail

Voir [`CONTRIBUTING.md`](CONTRIBUTING.md). En résumé :

- `main` est protégée : on n'y pousse jamais directement.
- Chacun travaille sur sa branche `feature/...` et ouvre une pull request vers `develop`.
- Toute PR est relue par un autre membre et les tests doivent passer.
- Un changement dans `src/common/` doit être annoncé à toute l'équipe : il touche tout le monde.

## Planning

| Semaine | Jalon |
|---|---|
| S1 | Formats d'échange figés, corpus initial |
| S2 | Baseline RAG de bout en bout mesurée |
| S3 | Embeddings et reranker affinés |
| S4 | Noyau validable : intégration, ablations, démo |
| S5–S8 | Extensions : QLoRA, vérification NLI, pages procédures et clubs, import admin |

## Données et évaluation du membre 4

Voir [la passation M4](docs/membre4/PASSATION_MEMBRE4.md) pour le registre, les corpus versionnés, la calibration et les 90 candidats à validation humaine. Les [sources originales](data/raw/) et les textes extraits sont inclus dans Git ; [reconstruire et vérifier le corpus](docs/membre4/IMPORT_SOURCES.md). Aucun test humain final ni seuil de refus calibré n’est déclaré livré.
