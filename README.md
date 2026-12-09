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

## Installation de zéro

Prérequis : Git ; **Python 3.11** (celui de la CI et de Docker) ; Docker avec Compose (base PostgreSQL, mode
conteneurs) ; **Node ≥ 22.12**, seulement pour construire ou modifier l'interface React. Le mode mock ne demande ni
GPU ni modèle.

```bash
git clone <url-du-repo>
cd student-life-assistant
python -m venv .venv && source .venv/bin/activate   # Windows : .venv\Scripts\activate
pip install -r requirements.txt                     # socle, mocks et tests (comme la CI)
cp .env.example .env                                # Windows : copy .env.example .env
docker compose up -d db                             # PostgreSQL + pgvector (feedback, RETRIEVER=pgvector)
pytest                                              # les tests pgvector sont ignorés sans DATABASE_URL
uvicorn src.api.main:app --env-file .env            # API en mode mock : http://127.0.0.1:8000
```

Contrôle : `/health` répond `{"status":"ok"}` tout de suite ; `/ready` répond 200 quand le pipeline est prêt (503
avant). L'interface est décrite plus bas (« Interface React »).

## Modes de fonctionnement

| Mode | Contenu | Réglages (`.env`) | Installation | Lancement |
|---|---|---|---|---|
| **Mock** (défaut) | Rien à télécharger : passages et réponse simulés (source `doc-demo`). Sert aux tests, à la CI et à l'interface. | `RETRIEVER=mock` `RERANKER=mock` `GENERATOR=mock` | `requirements.txt` | `uvicorn src.api.main:app --env-file .env` ou `docker compose up --build` |
| **CPU réel** | Vraie recherche (bge-m3) et vrai reranker sur le corpus ; réponse sans LLM (`GENERATOR=fake`, construite à partir des passages). Premier démarrage long : modèles téléchargés, index construit dans `INDEX_DIR`. | `RETRIEVER=dense` `RERANKER=cross` `GENERATOR=fake` | `pip install -r requirements-ml.txt` | comme le mock, ou `ML=1 docker compose up --build` |
| **GPU** | Pipeline complet : Qwen2.5-7B en 4 bits et adaptateur QLoRA de M3. Configuration de référence : `.env.demo-gpu`. | `GENERATOR=hf` `LLM_QUANT=4bit` `LLM_ADAPTER=…`, en plus des réglages du mode CPU réel | `requirements-ml.txt`, pilote NVIDIA | `uvicorn src.api.main:app --env-file .env.demo-gpu` ou `docker compose -f docker-compose.yml -f docker-compose.gpu.yml up --build` |
| **Kaggle** | Démo publique sur 2×T4, par un tunnel temporaire. | `.env.demo-gpu` et `DEMO_MODE=1`, posés par le notebook | automatique | `notebooks/demo_kaggle.ipynb` (section « Démo Kaggle ») |

`requirements-ml.txt` n'est pas encore figé : son en-tête donne les versions relevées sur Kaggle (liste incomplète).
Un LLM de 7 milliards de paramètres est trop lent sur CPU : sans GPU, garder `fake` ou `mock`.

## Lancer l'API et l'interface

Lancer l'API : `uvicorn src.api.main:app --env-file .env` (copier `.env.example` en `.env`) ; modes et réglages
dans le tableau ci-dessus.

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

`GET /api/procedures` et `GET /api/clubs` servent les procédures (étapes, pièces, contact) et le catalogue des clubs
préparés par M4 dans `CORPUS_DIR/content/`, avec la source de chaque information ; l'interface les affiche dans les
onglets « Procédures » et « Clubs ». Les noms des responsables de clubs ne sont pas exposés.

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

## Variables d'environnement

Modèle commenté : [`.env.example`](.env.example). Le code ne charge pas `.env` : hors Docker, utiliser
`uvicorn … --env-file .env`, ou exporter les variables dans le shell (scripts, interface Gradio).

**Pipeline**

| Variable | Rôle | Défaut |
|---|---|---|
| `RETRIEVER` | `mock`, `dense` (numpy) ou `pgvector` | `mock` |
| `RERANKER` | `mock` ou `cross` (cross-encoder de M2) | `mock` |
| `GENERATOR` | `mock`, `fake` (sans LLM) ou `hf` (LLM local) | `mock` |
| `CORPUS_DIR`, `CORPUS_SNAPSHOT` | corpus de M4 et snapshot (`review` : 20 sources ; `core` : DOC002 et DOC003) | `data`, `review` |
| `EMBEDDING_MODEL`, `EMBEDDING_MODEL_PATH`, `INDEX_DIR` | modèle d'embeddings, son chemin local, dossier de l'index | `bge-m3`, vide, `data/index/bge-m3-review` |
| `K_RETRIEVE` | passages envoyés au reranker | 6 avec `cross`, 20 sinon |
| `RERANK_THRESHOLD` | seuil de refus unique ; vide : seuils par langue | vide |
| `RERANK_THRESHOLD_FR`, `_EN`, `_AR` | seuil par langue | FR 0,564 ; EN 0,0663 ; AR 0,0012 (0,0147 si l'arabe est traduit) |
| `RERANK_TRANSLATE_LANGS`, `RERANKER_MODEL` | langues traduites en français avant le reranker ; modèle du reranker | `en`, vide |
| `LLM_MODEL`, `LLM_QUANT`, `LLM_ADAPTER` | LLM, quantification, adaptateur QLoRA (vide : modèle de base) | `Qwen/Qwen2.5-7B-Instruct`, `4bit`, vide |
| `LLM_MAX_TIME` | durée maximale de génération en secondes ; une sortie coupée passe par le repli | 20 (15 dans `.env.demo-gpu`) |
| `HF_TOKEN` | jeton Hugging Face, seulement pour un modèle ou un adaptateur privé | vide |
| `PGVECTOR_ACCEPTED_STATUSES` | statuts de source acceptés avec `RETRIEVER=pgvector` (`validated`), séparés par une barre verticale | vide : aucun filtre |

**API**

| Variable | Rôle | Défaut |
|---|---|---|
| `API_TIMEOUT_S` | délai maximal d'une question, attente comprise (504 au-delà) | 60 |
| `API_DEBUG_TIMINGS` | `1` : durées par étage dans l'en-tête `Server-Timing` (mesure de latence) | vide |
| `DATABASE_URL` | PostgreSQL pour le feedback et `RETRIEVER=pgvector` ; absente : `/api/feedback` répond 503 | vide |
| `DOCUMENTS_PUBLIC_ONLY` | `1` : `/api/documents` ne sert que les sources publiques. Jamais `0` derrière un tunnel public | `1` |
| `DEMO_MODE` | `1` : ni `/docs`, ni `/redoc`, ni `/openapi.json` | vide |
| `FRONTEND_DIST` | dossier de l'interface React servie sur `/` | `frontend/dist` |

**Interface Gradio et Docker**

| Variable | Rôle | Défaut |
|---|---|---|
| `API_URL`, `API_PUBLIC_URL` | adresse de l'API pour Gradio et pour le proxy de Vite en développement ; adresse vue par le navigateur pour les liens de Gradio | `http://127.0.0.1:8000`, `API_URL` |
| `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB` | base de Docker Compose | `assistant`, `change-me`, `assistant` |
| `API_PORT`, `APP_PORT`, `DB_PORT` | ports publiés : API et interface React, Gradio, base | 8000, 7860, 5432 |
| `ML`, `API_START_PERIOD` | `1` : image avec torch ; délai laissé à l'API pour charger ses modèles | `0`, `10m` |

`DEMO_MODE` et `FRONTEND_DIST` ne figurent pas encore dans `.env.example`.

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
  filtré (section 6) : à relever après une exécution complète pour figer `requirements-ml.txt`, pas encore figé. Essai local sans GPU :
  `uvicorn src.api.main:app --env-file .env.demo-cpu`, avec `RETRIEVER=mock RERANKER=mock` dans le shell pour se
  passer des modèles.
- **Limites** : l'URL est temporaire (elle change à chaque lancement et disparaît à l'arrêt de la session, qui a une
  durée et un quota limités) ; l'arabe est peu calibré (seuil de refus très bas, pas de traduction AR → FR par défaut : `RERANK_TRANSLATE_LANGS=en,ar`
  existe mais n'a pas été mesuré de bout en bout sur Kaggle) ;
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
vide par défaut : aucun filtre. `source_status` reprend le champ `status` du manifest (`validated`, ou `draft` : seule
la source FORM001 l'est aujourd'hui) : `PGVECTOR_ACCEPTED_STATUSES=validated` écarte les sources non validées.
Le filtre ne vaut qu'avec `RETRIEVER=pgvector` (la recherche dense choisit ses sources par `CORPUS_SNAPSHOT`) et
`validated` n'autorise pas la diffusion publique : des sources `validated` sont « fournies pour le projet local »
(voir `DOCUMENTS_PUBLIC_ONLY`).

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

## Dépannage

| Symptôme | Cause probable | Remède |
|---|---|---|
| `/ready` répond 503, l'interface dit « L'assistant démarre » | Modèles en cours de chargement (téléchargement au premier démarrage, préchauffage fr/en/ar) | Attendre ; suivre le journal (lignes `warmup`). Docker : `API_START_PERIOD`. Avec `pgvector` : si ça dure, `EMBEDDING_MODEL` ou la dimension diffèrent de l'import (message dans le journal). |
| Réponse « La réponse prend trop de temps » (504) | Génération lente ou file d'attente (une question à la fois) | `API_TIMEOUT_S` (60 s), `LLM_MAX_TIME`. Sur T4, compter environ 10 s par réponse. |
| Message « Question trop longue » (422) | Plus de 1000 caractères | Raccourcir la question. |
| 👍/👎 sans message de remerciement | `/api/feedback` répond 503 : `DATABASE_URL` absente ou base arrêtée (cas de Kaggle) | `docker compose up -d db` et `DATABASE_URL` dans `.env`. Le silence est voulu : l'interface n'affiche rien si l'envoi échoue. |
| Source citée sans lien | Source non publique (`access_scope` autre que `public_site`, avec `DOCUMENTS_PUBLIC_ONLY=1`) ou `CORPUS_DIR` absent | Normal pour 6 des 20 sources du snapshot `review`. Vérifier `GET /api/documents` (liste des `doc_id` servis). |
| Les variables de `.env` n'ont aucun effet | Le code ne charge pas `.env` | `uvicorn … --env-file .env` ; exporter les variables pour les scripts et pour Gradio. |
| `ModuleNotFoundError: No module named 'src'` | Commande lancée hors de la racine du dépôt | Se placer à la racine et utiliser `python -m scripts.<nom>`. |
| `/` répond 404, l'API répond mais pas d'interface | `frontend/dist` absent : l'API tourne seule | `cd frontend && npm ci && npm run build`, ou utiliser Vite sur le port 5173. |
| Erreur de version Node au build | Vite 8 demande Node ≥ 22.12 | `node --version` ; installer Node 22. Docker n'a pas ce souci. |
| Port 8000 ou 5173 déjà pris | Autre processus | `uvicorn … --port 8765` puis `API_URL=http://127.0.0.1:8765 npm run dev` ; Docker : `API_PORT`. |
| Windows : « Unlink failed » en changeant de branche | Vite (ou un terminal, un éditeur) garde `frontend/node_modules` ou `frontend/dist` ouverts | **Arrêter Vite** et fermer les programmes qui ouvrent `frontend/`, puis `git switch`. `node_modules` et `dist` sont ignorés par Git : on peut les supprimer et refaire `npm ci`. |
| Mode mock : texte `[p1]` visible, source `doc-demo` | Le générateur simulé ne renumérote pas les marqueurs | Normal ; le vrai générateur donne `[1]`, `[2]`, cliquables. |
| `pytest` : tests ignorés (`skipped`) | Les tests `pgvector` demandent `DATABASE_URL` | `docker compose up -d db`, puis définir `DATABASE_URL` dans le shell. |
| Docker GPU : échec au chargement de CUDA | Pilote NVIDIA trop ancien pour l'index `cu132` | Changer `TORCH_INDEX_URL` (voir `docker-compose.gpu.yml`). |
| Kaggle : cloudflared répond 429 | Limite des tunnels rapides (IP Kaggle partagées) | Rejouer la cellule du tunnel plus tard, ou ajouter le secret `NGROK_AUTHTOKEN` (`TUNNEL = "ngrok"`). |
| Kaggle : l'interface React n'est pas construite | `BRANCH` ne contient pas `frontend/` | Choisir une branche qui le contient (voir « Démo Kaggle »). |

## Soutenance et bilan

- [`docs/demo.md`](docs/demo.md) : scénario de démonstration de 5 minutes (français, anglais, arabe).
- [`docs/integration_bilan.md`](docs/integration_bilan.md) : exigences F01 à F09, résultats mesurés, limites, décisions.
- [`docs/results/latency/`](docs/results/latency/) : mesure de latence sur Kaggle 2×T4 (CSV et rapport).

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
