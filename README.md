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
| `frontend/` | Interface React (Vite, TypeScript), servie par l'API | M5 |
| `src/app/` | Interface Gradio de secours | M5 |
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

`language` (`fr`, `en` ou `ar`) est optionnel dans `POST /api/chat` ; `null` vaut absent, une autre valeur
(`de`…) renvoie 422. La langue est résolue dans cet ordre : `language` fourni, détection sur la question
(plus de 50 % des lettres en écriture arabe → `ar`, sinon `lingua-language-detector` limité à fr/en), langue
d'un tour de l'historique (le plus récent d'abord, 10 tours et 500 caractères au plus), puis `fr`. Cette langue
est celle du reranker, du générateur et de `Answer.language`. Le journal donne
`language=… source=explicit|detected|history|default`, sans texte. Le détecteur se charge en tâche de fond au
démarrage (`/ready` ne l'attend pas) et n'est pas utilisé quand `language` est fourni.
Limites : un mot isolé ou un sigle sans historique (« Stage PFE ? ») est traité comme du français ; l'arabe
écrit en lettres latines n'est pas reconnu. `python -m scripts.measure_language_detection` mesure la détection
sur les questions DEV et de calibration.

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

### Interface React (Esprimo)

`frontend/` : Vite, React, TypeScript (Node ≥ 22.12). **En développement**, deux terminaux, deux commandes :

```bash
uvicorn src.api.main:app --env-file .env       # terminal 1 : API, http://127.0.0.1:8000
cd frontend && npm ci && npm run dev           # terminal 2 : interface, http://localhost:5173
```

Vite relaie `/api` vers l'API (`API_URL`, défaut `http://127.0.0.1:8000`). `npm ci` n'est utile qu'à la première fois
ou quand `package-lock.json` change. Tests : `npm test` (Vitest) et `npx tsc --noEmit`.

**Servie par l'API** : après `npm run build`, l'API sert `frontend/dist` sur `/`, à la même adresse que `/api` (ni
proxy, ni CORS) :

```bash
cd frontend && npm ci && npm run build && cd ..
uvicorn src.api.main:app --env-file .env       # interface et API sur http://127.0.0.1:8000
```

Sans `frontend/dist`, l'API tourne seule. Les pages du front reçoivent `index.html` ; `/api/*`, `/health` et `/ready`
ne sont jamais masqués (un chemin d'API inconnu ou un fichier manquant reste un 404). `FRONTEND_DIST` change le
dossier servi. `DEMO_MODE=1` retire `/docs`, `/redoc` et `/openapi.json` (démo exposée par un tunnel public).

### Interface Gradio de secours

`src/app/` reste disponible, dans un second terminal et l'API démarrée :

```bash
pip install -r requirements-app.txt
python -m src.app.main      # http://127.0.0.1:7860 ; API_URL (défaut http://127.0.0.1:8000) : adresse de l'API
```

## Docker Compose

Deux services par défaut : `db` (PostgreSQL + pgvector) et `api`, qui sert aussi l'interface React : l'image se
construit en deux étapes (Node fait `npm ci && npm run build`, puis l'image Python copie `frontend/dist`). Le service
`app` (interface Gradio de secours) est optionnel, profil `gradio`. `.env` est facultatif.

**Mode mock** (aucun modèle, une commande) :

```bash
docker compose up --build    # interface React et API : http://localhost:8000
docker compose --profile gradio up --build   # + interface Gradio de secours : http://localhost:7860
docker compose down          # arrêt ; -v supprime aussi la base, l'index et le cache des modèles
```

`api` attend `db` (`pg_isready`) ; `app` (profil `gradio`) attend `/ready` de l'API. Si un port est déjà pris,
définir `API_PORT`, `APP_PORT` (Gradio) ou `DB_PORT` (la base n'est publiée que sur `127.0.0.1`). Compose impose
`DATABASE_URL`, `CORPUS_DIR`, `INDEX_DIR`, et pour Gradio `API_URL=http://api:8000` (dans le réseau Docker) et
`API_PUBLIC_URL=http://localhost:<API_PORT>` (liens de documents ouverts par le navigateur) ;
`DOCUMENTS_PUBLIC_ONLY` reste à 1 par défaut. `DEMO_MODE=1` dans `.env` retire `/docs` si l'API est exposée.

**Mode réel sur CPU** : dans `.env`, `RETRIEVER=dense` et `RERANKER=cross` (voir `.env.example`), puis
`ML=1 docker compose up --build` (image avec torch CPU, `requirements-ml.txt`). Trois volumes, rien de cela
n'est dans les images : `hf-cache` (modèles Hugging Face, téléchargés au premier démarrage ; `/ready` reste
à 503 pendant ce temps, voir `API_START_PERIOD`), `index` (index mis en cache dans `INDEX_DIR`) et `data/`,
monté en lecture seule. Un LLM de 7 milliards de paramètres (`GENERATOR=hf`) est très lent sur CPU : garder
`mock` ou `fake`.

**NVIDIA** : `docker compose -f docker-compose.yml -f docker-compose.gpu.yml up --build` (NVIDIA Container
Toolkit requis). La démo GPU de référence est celle de Kaggle (étape 5), qui ne passe pas par Docker.

## Démo Kaggle

`notebooks/demo_kaggle.ipynb` lance l'API sur Kaggle (2×T4) avec `.env.demo-gpu` (recherche dense
bge-m3, reranker cross-encoder avec seuils par langue et traduction EN → FR, Qwen2.5-7B en 4 bits avec l'adaptateur
de M3). Il construit l'interface React, que l'API sert sur `/`, puis expose l'API (donc l'interface) par **un seul
tunnel public** vers le port 8000 : cloudflared sans compte, avec ngrok puis un lien Gradio en repli.

- **Réglages Kaggle** : *Accelerator* = GPU T4 ×2 et *Internet* = On (clone, `pip`, Hugging Face, tunnels).
  Le secret Kaggle `HF_TOKEN` n'est utile que si un modèle ou l'adaptateur est privé : le notebook le lit avec
  `kaggle_secrets`, ne le donne qu'à l'API et ne l'écrit ni ne l'affiche. Le secret `NGROK_AUTHTOKEN` n'est utile
  que pour le repli ngrok : lu de la même façon, il ne passe que par l'environnement du processus ngrok (ni ligne
  de commande, ni fichier, ni affichage). Kaggle fournit Python 3.13 alors que le dépôt cible 3.11 : la cellule de
  contrôle ne fait qu'avertir.
- **Interface React** : le notebook installe Node ≥ 22.12 s'il manque (binaire officiel de nodejs.org dans
  `/kaggle/working`, somme SHA-256 vérifiée), puis lance `npm ci && npm run build` dans `frontend/` avant
  l'API, qui sert `frontend/dist`. La branche `BRANCH` doit donc contenir `frontend/`. Il définit `DEMO_MODE=1`.
- **Paramètres** (première cellule) : `BRANCH` (défaut `develop`, branche clonée du dépôt public), `CUDA_DEVICES`
  (`0,1` ; `0` pour tout mettre sur un seul GPU), `LOAD_TIMEOUT_MIN` (15), `KEEP_ALIVE_MIN` (120), `CONFIG_NAME`
  (`kaggle-2xT4`, nom de la mesure de latence), `TUNNEL` (`auto` par défaut, ou `cloudflared`, `ngrok`, `gradio`).
- **GPU** : `device_map="auto"` doit répartir le LLM sur les deux GPU ; bge-m3 et le reranker vont sur `cuda:0` et le
  traducteur opus-mt reste sur CPU (le tableau `nvidia-smi` du notebook montre le placement réel). Réserver un GPU au LLM demanderait de modifier `src/generation/`, sans gain : le
  pipeline traite une question à la fois.
- **Durée** : *Run All* prend plusieurs minutes (installation, téléchargement des modèles, index bge-m3, environ 60 s
  pour le LLM). `/ready` répond 503 jusqu'à la fin du préchauffage fr/en/ar, dont les durées sont dans
  `demo_logs/api.log` (lignes `warmup lang=…`) ; le notebook attend 15 minutes au plus.
- **URL publique** : affichée par la cellule du tunnel, avec le nom du tunnel retenu (`trycloudflare.com`, ngrok ou
  `gradio.live`). Le tunnel expose l'API et l'interface : `/api/chat`, `/api/feedback` et `/api/documents` sont
  joignables par toute personne qui a l'URL (l'interface en a besoin) ; `DEMO_MODE=1` retire `/docs` et
  `/openapi.json`. L'en-tête `Server-Timing` (`API_DEBUG_TIMINGS=1`, utile à la mesure de latence) est donc visible
  aussi : durées par étage, aucun texte. Les sources s'ouvrent par leur `source_url` (site de l'école) ou, à
  défaut, par `/api/documents/{doc_id}` quand le document est public ; `API_PUBLIC_URL` est inutile.
  Passer `DOCUMENTS_PUBLIC_ONLY=0` sur Kaggle est interdit (documents non redistribuables).
- **Tunnel** (`TUNNEL = "auto"`) : cloudflared d'abord, en 4 tentatives au plus (attentes de 30, 60 puis 120 s) ;
  une erreur 429 de trycloudflare (limite des tunnels rapides, fréquente car les IP de Kaggle sont partagées) est
  retentée sans attendre la fin du délai de 90 s. Puis ngrok si le secret `NGROK_AUTHTOKEN` existe (binaire installé
  par `pyngrok`, URL lue sur l'API locale `127.0.0.1:4040`), puis le lien public Gradio (interface Gradio de secours
  lancée avec `GRADIO_SHARE=True`, sans modifier `src/app/` ; elle n'expose pas l'interface React). Si aucun tunnel ne fonctionne, la cellule explique quoi faire
  (rejouer plus tard, ajouter `NGROK_AUTHTOKEN`) et le notebook continue : le test de fumée et la mesure de latence
  n'ont pas besoin du tunnel. Gradio se partage de lui-même quand il détecte Kaggle (`KAGGLE_KERNEL_RUN_TYPE`, voir
  sa source) : le notebook retire cette variable pour l'interface, donc aucun lien `gradio.live` n'existe hors du
  repli Gradio.
- **Vérifications** : `python -m scripts.smoke_pipeline` (3 questions par langue dont une sans réponse ; code de
  sortie non nul si une erreur HTTP apparaît ou si une réponse attendue manque ; `--strict` exige aussi le refus de
  la question sans réponse), puis `python -m scripts.measure_latency --config kaggle-2xT4` avec le CSV et le
  Markdown à télécharger. L'API démarre avec `API_DEBUG_TIMINGS=1` (l'en-tête reste sur la machine) : pas de
  redémarrage pour mesurer, mais la démo est ralentie pendant la mesure. Le notebook écrit aussi un `pip freeze`
  filtré, pour figer les versions de `requirements-ml.txt`. Essai local sans GPU :
  `uvicorn src.api.main:app --env-file .env.demo-cpu`, avec `RETRIEVER=mock RERANKER=mock` dans le shell pour se
  passer des modèles.
- **Limites** : l'URL est temporaire (elle change à chaque lancement et disparaît à l'arrêt de la session, qui a une
  durée et un quota limités) ; l'arabe est peu calibré (seuil de refus très bas, pas de traduction AR → FR) ;
  `DOCUMENTS_PUBLIC_ONLY=1` : 14 des 20 sources du snapshot `review` sont servies, les 6 autres sont citées sans
  lien ; sans PostgreSQL (`DATABASE_URL` absente), `/api/feedback` répond 503 et les 👍/👎 ne sont pas enregistrés.

## Recherche dans PostgreSQL (pgvector)

`RETRIEVER=pgvector` fait la même recherche que `dense`, mais les vecteurs sont dans PostgreSQL (`DATABASE_URL`).
La recherche est exacte, sans index approximatif : avec 115 passages le top-5 est identique à celui de numpy
(test de non-régression sur les questions DEV, exécuté quand `DATABASE_URL` est défini).

1. Construire l'index une fois avec `RETRIEVER=dense` (il est écrit dans `INDEX_DIR`).
2. L'importer, de façon idempotente et en une transaction (`--force` pour réimporter) :
   `python -m src.retrieval.pg_index`, ou dans Docker `docker compose run --rm api python -m src.retrieval.pg_index`.
   Variables : `DATABASE_URL`, `INDEX_DIR`, `CORPUS_DIR`, `EMBEDDING_MODEL` (et `EMBEDDING_MODEL_PATH`) comme pour
   l'index ; hors Docker, le script ne lit pas `.env`. Le statut structuré de chaque source (`validated`, `draft`...)
   est lu dans le manifest et stocké dans `source_status`, à côté du texte libre `verification_status`.
3. Lancer l'API avec `RETRIEVER=pgvector`. Au démarrage, `EMBEDDING_MODEL` et la dimension doivent être ceux de
   l'import, sinon le chargement échoue (`/ready` reste à 503, message dans le journal). Un chemin de modèle ou un
   `CORPUS_SNAPSHOT` différents de l'import ne donnent qu'un avertissement.

`PGVECTOR_ACCEPTED_STATUSES` (valeurs de `source_status` séparées par `|`, égalité exacte) restreint la recherche ;
vide par défaut : aucun filtre, tant que M4 n'a pas fixé le vocabulaire de `verification_status`.

## Mesure de la latence

`scripts/measure_latency.py` n'appelle que l'API (`/api/chat`), après un préchauffage, avec les questions DEV et de
calibration de M4. Le lancer à côté de l'API, démarrée avec `API_DEBUG_TIMINGS=1` pour obtenir les temps par étage
(en-tête `Server-Timing`, absent par défaut) :

```bash
python -m scripts.measure_latency --config kaggle-t4 --api-url http://127.0.0.1:8000
```

Sorties dans `docs/results/latency/<date>_<config>.csv` (une ligne par question, sans texte) et `.md` (p50, p95 et max
par langue, refus séparés des réponses générées, erreurs, timeouts, leviers pour passer sous 8 s). `--repeat 3` rend le
p95 plus fiable ; `--hardware`, `--timeout`, `--target`, `--dev` et `--calibration` ajustent la mesure.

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
