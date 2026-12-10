# Bilan d'intégration (2026-12-09)

État de l'assistant Esprimo au regard du [cahier des charges](cahier_des_charges.docx) : exigences F01 à F09, résultats
mesurés, limites et décisions. Ce document décrit le dépôt une fois fusionnée la PR B3 (interface servie par l'API,
Docker, CI, démo Kaggle) ; les fichiers marqués « B3 » n'existent qu'après cette fusion.

## En bref

- Chaîne complète en trois langues : détection de langue, recherche dense, reranking, seuil de refus, génération avec
  citations, interface React avec sources cliquables, feedback et thème sombre.
- Mesure sur Kaggle 2×T4 (54 questions, 9 décembre au soir, avec la traduction LLM des questions arabes) : **21 réponses
  sur 33 questions répondables, 21 refus sur 21 questions sans réponse, p95 de 13,6 s** : la cible de 8 s n'est pas
  atteinte. Première mesure du même jour, sans cette traduction : 19 sur 33, 21 sur 21, p95 13,1 s.
- Must : F01, F02 et F06 faites (F01 sans reformulation des questions de suite) ; F03 faite avec des réserves ; F04 et F05
  faites par des pages dédiées (contenus de M4 servis tels quels, sans clubs ni procédures interrogeables par le chat de
  façon structurée). Should : F07 et F08 faites. Could : F09
  non réalisée.

## Exigences F01 à F09

| ID | Exigence (priorité) | État | Preuve |
|---|---|---|---|
| F01 | Chat FR/EN/AR avec contexte conversationnel et détection de la langue (Must) | **Fait, sauf la reformulation des questions de suite.** La langue est détectée (le front n'envoie jamais `language`) ; l'historique (10 tours) part au LLM. La recherche utilise encore la question brute. | `src/api/main.py` (`POST /api/chat`), `src/api/language.py`, `tests/test_language_detection.py`, `tests/test_api.py` ; `python -m scripts.measure_language_detection` ; [ADR 0003](decisions/0003-reformulation.md) (reformulation en attente de M5) |
| F02 | Réponse sourcée : document, page et lien (Must) | **Fait.** Chaque réponse porte ses sources (titre, page ou feuille/plage, `source_url`) ; marqueurs `[1]`, `[2]` renumérotés et cliquables ; lien `source_url` http(s), sinon `/api/documents/{doc_id}` si le document est public ; 6 sources non publiques citées sans lien. | `src/generation/citations.py`, `tests/test_generation.py`, `tests/test_documents.py`, `frontend/src/sources.test.ts`, `frontend/src/markdown.test.ts` |
| F03 | Refus ou clarification si la preuve est insuffisante, avec le contact officiel (Must) | **Fait, avec des réserves.** 21 refus sur 21 questions sans réponse ; mais 12 questions répondables sur 33 sont aussi refusées (seuil prudent, surtout en français). Le message renvoie au service de scolarité, sans coordonnées précises. Pour une question courte (4 mots ou moins, par exemple « plan d'étude ») sous le seuil, l'assistant ne refuse plus sèchement : il propose jusqu'à 3 documents proches (score du reranker de 0.05 au moins, [mesure](results/clarification/README.md)), avec leurs sources, et demande de préciser la question ; sans document assez proche (« paiement »), refus habituel suivi d'une invitation à reformuler avec plus de détails (`CLARIFY_SHORT_QUESTIONS`, activé par défaut). | `src/common/refusal.py`, `src/common/clarification.py`, `tests/test_pipeline.py`, `tests/test_reranker_adapter.py`, [mesure de latence](results/latency/2026-12-09_kaggle-2xT4-2.csv) |
| F04 | Trois procédures structurées en étapes, pièces et contacts (Must) | **Fait.** `GET /api/procedures` sert les 4 procédures de M4 (`data/content/procedures.json`) : étapes ordonnées, pièces, contact, points non précisés ; chaque étape cite son document et sa page (lien si le document est public). Onglet « Procédures » de l'interface. Contenu rédigé en français, même quand l'interface est en anglais ou en arabe. | `src/api/content.py`, `tests/test_content.py`, `frontend/src/components/Procedures.tsx`, `frontend/src/content.test.ts` |
| F05 | Clubs et événements, via le chat (Must) | **Fait, avec des réserves.** `GET /api/clubs` et l'onglet « Clubs » listent les 9 clubs approuvés dans la source (DOC008, période 2025-2026 ; MecaEsprim et Sport, non approuvés, sont exclus) et 6 activités passées, jamais présentées comme à venir. Les noms des responsables ne sont pas affichés (source non publique, données personnelles). Via le chat : DOC008 est dans le snapshot `review`, mais aucune des 54 questions mesurées ne porte sur les clubs. | `src/api/content.py`, `tests/test_content.py`, `frontend/src/components/Clubs.tsx` |
| F06 | Interface web légère avec affichage RTL de l'arabe (Must) | **Fait.** Interface React Esprimo (FR/EN/AR, RTL, thème clair/sombre), servie par l'API sur `/` (B3) ; interface Gradio conservée en secours. La langue de l'interface est choisie par l'utilisateur (sélecteur FR / EN / ع, mémorisé ; par défaut celle du navigateur) et ne change plus avec la langue des questions ; chaque réponse garde la langue de sa question, avec RTL pour l'arabe. Pas de test de rendu automatisé. | `frontend/` (Vitest : 43 tests, dont `i18n.test.ts`), `src/api/frontend.py` et `tests/test_frontend.py` (B3), `src/app/`, `tests/test_app.py` |
| F07 | Pages dédiées : parcours de procédure et catalogue clubs/événements (Should) | **Fait.** Onglets « Procédures » et « Clubs » (FR/EN/AR, RTL), alimentés par `GET /api/procedures` et `GET /api/clubs`. | `frontend/src/components/Procedures.tsx`, `frontend/src/components/Clubs.tsx` |
| F08 | Feedback utilisateur sur les réponses (Should) | **Fait.** 👍/👎 sous chaque réponse, enregistrés dans PostgreSQL (`POST /api/feedback`, 201) ; sans base (Kaggle) l'API répond 503 et l'interface reste silencieuse. | `src/api/feedback.py`, `tests/test_feedback.py`, `frontend/src/api.test.ts` |
| F09 | Import d'un document par un administrateur avec réindexation ; historique persistant (Could) | **Non réalisé.** Pas d'import ni de réindexation à chaud ; seul le feedback est conservé, pas l'historique des conversations. L'index se construit en ligne de commande (`scripts/build_index.py`, `src/retrieval/pg_index.py`). | `src/retrieval/pg_index.py`, `tests/test_pgvector.py` (import de l'index, pas d'upload) |

Règle métier du cahier : « les contenus non validés ou expirés sont exclus de la recherche ». Le snapshot (`CORPUS_SNAPSHOT`)
choisit les sources de la recherche dense ; le filtre par statut (`PGVECTOR_ACCEPTED_STATUSES=validated`) n'existe qu'avec
`RETRIEVER=pgvector` et n'est pas activé dans la démo (voir les décisions).

## Résultats mesurés

Mesure du 2026-12-09 sur Kaggle 2×T4, Python 3.13.16, commit `1fc220d` : Qwen2.5-7B-Instruct en 4 bits avec
l'adaptateur de M3, bge-m3, reranker cross-encoder, snapshot `review`, une passe, durées des étages par
`Server-Timing`. Sources : [CSV](results/latency/2026-12-09_kaggle-2xT4-2.csv) (une ligne par question, sans texte) et
[rapport](results/latency/2026-12-09_kaggle-2xT4-2.md) ; première mesure du même jour, sans la traduction LLM de l'arabe :
[CSV](results/latency/2026-12-09_kaggle-2xT4.csv), [rapport](results/latency/2026-12-09_kaggle-2xT4.md). Commande : `python -m scripts.measure_latency --config kaggle-2xT4`.

**Questions** : 54 (24 du jeu DEV et 30 de calibration ; 24 en français, 15 en anglais, 15 en arabe), dont 33 répondables et
21 sans réponse (7 par langue). Aucune erreur, aucun timeout.

| Mesure | Résultat |
|---|---|
| Questions répondables ayant reçu une réponse | **21 sur 33** (64 %) : français 10 sur 17, anglais 7 sur 8, arabe 4 sur 8 (2 sur 8 sans la traduction LLM) |
| Questions sans réponse refusées | **21 sur 21** (100 %), 7 sur 7 dans chaque langue ; aucune réponse inventée |
| Latence p50 des réponses générées | 10,5 s |
| Latence p95 des réponses générées | **13,6 s** toutes langues (n = 21) ; 13,1 s en français (n = 10) ; maximum 15,0 s |
| Latence des refus | p50 0,3 s en français, 0,9 s en anglais, 2,0 s en arabe (traduction LLM) ; les refus qui passent par le LLM durent environ 10 s |
| Temps par étage (p50, toutes réponses générées) | génération 9,9 s, reranking 0,77 s (traduction comprise ; environ 2,4 s pour l'arabe), recherche 23 ms |
| Cible p95 | 8 s : **non atteinte** (la génération représente presque toute la durée) |

Lecture : n < 20 par langue, une seule passe : les p95 sont indicatifs (`--repeat 3` les rendrait plus fiables). Les 30
questions de calibration viennent du lot `v1_r2` de M4, utilisé pour régler les seuils de refus
(`scripts/calibrer_seuil.py`) : les chiffres mesurés dessus sont donc optimistes. Aucun test humain final n'est déclaré livré
(passation M4) : cette mesure ne le remplace pas.

## Limites

- **Seuils de refus FR et AR (M2).** Réglés sur le lot de calibration `v1_r2` de M4 ; leur validité sur de nouvelles
  questions et sur le snapshot `review` n'est pas démontrée. Le seuil français (0,564) est prudent : 7 questions répondables
  françaises sur 17 sont refusées.
- **Arabe peu calibré.** Mesure Kaggle : seules 2 questions arabes répondables sur 8 recevaient une réponse (seuil 0,0012,
  sans traduction). Cause : opus-mt traduit mal le vocabulaire universitaire. Correctif (9 décembre) :
  `RERANK_LLM_TRANSLATE_LANGS=ar` fait traduire la question arabe par le LLM de l'application avant le reranker, avec un
  seuil de 0,2933 choisi sur la calibration v1_r2 (règle M2). Sur la calibration, la précision / le rappel du refus passent
  de 0,67 / 0,80 à 0,83 / 1,00 ; sur les 5 questions arabes DEV (non utilisées pour le choix), les 2 sans réponse sont
  refusées et 1 répondable sur 3 est servie (0 sans traduction). Mesure de bout en bout sur Kaggle : 4 questions arabes
  répondables sur 8 reçoivent une réponse (2 avant), les 7 sans réponse restent refusées ; la traduction ajoute environ
  1,5 s par question arabe (`scripts/refus_arabe.py`, `docs/results/reranking/refus_arabe/`). Effectifs faibles, et la
  calibration fait partie des questions mesurées (chiffres optimistes). La rédaction des réponses arabes par le LLM reste
  parfois maladroite.
- **Cible de 8 s non atteinte sur T4** : p95 de 13,6 s. Leviers listés dans le rapport de latence, aucun chiffré (reranker
  sur GPU, `K_RETRIEVE` plus petit, adaptateur fusionné, `max_new_tokens`, LLM distant).
- **Reformulation non branchée.** La recherche utilise la question brute ([ADR 0003](decisions/0003-reformulation.md)) :
  une question de suite (« et pour le PFE ? ») retrouve mal ses passages. Faute de jeu d'évaluation, elle n'a pas été
  branchée ; M4 a préparé un jeu de suivi de 18 cas (revue humaine en attente), le branchement est prévu ensuite.
- **Kaggle est temporaire.** L'URL change à chaque lancement et disparaît avec la session (durée et quota limités). La
  démo publique expose aussi `/api/chat`, `/api/feedback` et l'en-tête `Server-Timing` ; `DEMO_MODE=1` ne retire que
  `/docs`, `/redoc` et `/openapi.json`.
- **URL et droits des 6 documents non publics non documentés.** DOC004, DOC005, DOC006, DOC008, CAP001 et CAP002 sont
  « fournis pour le projet local » : ni URL officielle ni autorisation de redistribution consignées. Avec
  `DOCUMENTS_PUBLIC_ONLY=1` (réglage conservé), 14 des 20 sources du snapshot sont servies et ces 6 sont citées sans lien.
- **Feedback sans base.** Sur Kaggle, `DATABASE_URL` est absente : les 👍/👎 ne sont pas enregistrés.
- **Procédures et clubs en français.** Les contenus de M4 n'existent qu'en français : les onglets les affichent tels quels, avec une mention, quand l'interface est en anglais ou en arabe. F09 n'est pas faite.
- **Versions à figer après une exécution complète du notebook.** `requirements-ml.txt` n'est pas figé : son en-tête
  donne les versions relevées sur Kaggle, liste incomplète (bitsandbytes, sacremoses, lingua, huggingface_hub, pymupdf,
  psycopg et pgvector manquent). Écart à lever : le relevé donne `gradio==6.30.0` alors que `requirements-app.txt`
  épingle `gradio==6.33.0`. Le relevé vient de Python 3.13 ; la CI et Docker utilisent Python 3.11 : à vérifier à
  l'épinglage.

## Décisions

| Décision | Choix | Raison | Où |
|---|---|---|---|
| Recherche pgvector | **Recherche exacte**, sans index approximatif | Avec 115 passages, le top-5 est identique à celui de numpy (test de non-régression sur les questions DEV) ; pas de perte de rappel à expliquer. | `src/retrieval/pg_retriever.py`, `tests/test_pgvector.py`, README |
| Interface | **React Esprimo** (Vite, TypeScript), servie par l'API ; Gradio conservé en secours | Sources cliquables, Markdown sûr, RTL, thème sombre, feedback ; une seule origine (ni proxy ni CORS en production). | `frontend/`, `src/api/frontend.py` (B3), `src/app/` |
| Détection de langue | **`lingua-language-detector`** limité à fr/en, plus une règle d'écriture arabe (plus de 50 % des lettres) | Aucune sélection manuelle : le front n'envoie jamais `language` ; repli sur l'historique puis sur `fr`. Limites : un mot isolé est lu comme du français, l'arabe en lettres latines n'est pas reconnu. | `src/api/language.py`, `tests/test_language_detection.py` |
| Démo publique | **Un seul tunnel vers l'API** (port 8000), qui sert l'interface ; `DEMO_MODE=1` ; replis cloudflared → ngrok → Gradio | Un tunnel de moins, une seule URL à annoncer. Contrepartie : l'API est publique (voir les limites). | `notebooks/demo_kaggle.ipynb`, `tests/test_demo_notebook.py` |
| Filtre `validated` | `PGVECTOR_ACCEPTED_STATUSES=validated` (égalité stricte avec `status` du manifest : `validated`, ou `draft` pour FORM001) | Exclure les sources non validées. Il n'agit qu'avec `RETRIEVER=pgvector` ; non activé dans `.env.demo-gpu` (recherche dense). `validated` n'autorise pas la diffusion publique : DOC004 est `validated` et non public. | `data/corpus/manifest.json`, `src/retrieval/pg_retriever.py`, README |

## Reste à faire

1. Exécuter le notebook en entier et figer `requirements-ml.txt` à partir du `pip freeze` filtré (section 6).
2. Brancher la reformulation avant la recherche, avec le jeu de suivi de M4 pour la mesurer.
3. Traduire les contenus de procédures et de clubs (aujourd'hui en français seulement), après validation par M4.
4. Obtenir les URL et les droits des 6 documents non publics ; tant que ce n'est pas fait, garder `DOCUMENTS_PUBLIC_ONLY=1`.
5. Mesurer sur le jeu de test final, refaire la mesure de latence en trois passes et chiffrer les leviers.
6. Ajouter `DEMO_MODE` et `FRONTEND_DIST` à `.env.example`.
