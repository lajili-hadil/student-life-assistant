# Scénario de soutenance (≈ 5 minutes)

Démonstration de l'interface React Esprimo en français, anglais et arabe : réponses sourcées, ouverture d'une
source, refus, feedback et thème sombre. Les questions viennent de la mesure de latence du 2026-12-09 (Kaggle 2×T4,
54 questions, [CSV](results/latency/2026-12-09_kaggle-2xT4.csv) et [rapport](results/latency/2026-12-09_kaggle-2xT4.md)) :
seules des questions pour lesquelles l'API a répondu (`generated`) ou refusé à raison (`refused`) y figurent.
Chaque question a été posée **une seule fois** : la rejouer à la répétition avant de s'y fier.

## Avant de commencer

1. **Instance.** Les vraies réponses demandent le GPU : lancer `notebooks/demo_kaggle.ipynb` (*Run All*, plusieurs
   minutes) et ouvrir l'URL du tunnel. En mock (`docker compose up --build`, `http://localhost:8000`) les réponses sont
   simulées : à réserver au plan B.
2. **Prêt ?** `…/ready` doit répondre 200 (503 tant que les modèles chargent). Ne rien poser pendant la cellule de
   mesure de latence du notebook : elle ralentit la démo.
3. **Feedback.** L'interface ne remercie que si `/api/feedback` répond 201, donc avec PostgreSQL. Sur Kaggle il n'y a
   pas de base : le clic ne montre rien (voir l'étape 6). Pour montrer le message, faire cette étape sur une instance
   `docker compose up --build` (base incluse).
4. **Écran.** Navigateur en plein écran, zoom 100 %, onglet vierge, thème **clair** (le bouton ☾/☀ en haut à droite
   bascule ; l'interface retient le dernier choix, sinon suit le système). La langue de l'interface suit la langue de la
   dernière réponse : on commence en français.

## Déroulé

| Temps | Étape | Action | À dire / à montrer |
|---|---|---|---|
| 0:00 | **Accueil** | Page d'accueil | Esprimo, assistant étudiant, 4 suggestions (2 en français, 1 en anglais, 1 en arabe) ; la langue n'est jamais choisie à la main : l'API la détecte. Ne pas cliquer la 2ᵉ carte française (DEV011, 15,0 s : la réponse la plus lente de la mesure). |
| 0:30 | **1. Français** | Cliquer la suggestion « Quels documents présenter à l'entreprise pour demander un stage ? » (DEV002, 10,3 s mesurés) | Texte en Markdown (liste), marqueurs `[1]`, `[2]` cliquables, pastilles de sources sous la réponse. |
| 1:30 | **2. Ouvrir une source** | Cliquer un marqueur ou une pastille, puis le lien du panneau | Titre du document, page et lien ; le lien s'ouvre dans un nouvel onglet. Il n'existe que pour une source publique (`source_url` du site de l'école ou `/api/documents/{doc_id}`) : vérifier à la répétition que la source citée en a un. |
| 2:15 | **3. Anglais** | Cliquer « What must I submit to the administration after the internship? » (DEV014, 11,2 s) | L'interface passe en anglais (textes et pied de page) ; mêmes sources. |
| 3:00 | **4. Arabe** | Cliquer la suggestion arabe (CAL-AR-011, 9,8 s) | Affichage de droite à gauche, bulle et pastilles inversées, pied de page arabe. Repli : CAL-AR-012 (12,9 s). |
| 3:45 | **5. Refus** | Taper « Combien de jours faut-il pour obtenir la lettre d'affectation ? » (DEV019, 0,3 s) | Encadré neutre, sans alerte rouge : « Je n'ai pas trouvé cette information dans les documents officiels. Contactez le service de scolarité. » L'assistant refuse plutôt que d'inventer. |
| 4:15 | **6. Feedback** | Survoler la réponse en français, cliquer 👍 | Les boutons n'apparaissent qu'au survol. Avec la base : « Merci pour votre retour ! ». Sans base (Kaggle) : rien (503 silencieux), comportement prévu. |
| 4:40 | **7. Thème sombre** | Cliquer ☾ en haut à droite | Thème sombre, tous les éléments restent lisibles ; le choix est mémorisé. |
| 4:50 | **Conclusion** | Cliquer « Nouvelle conversation » | Chiffres : 19 réponses sur 33 questions répondables, 21 refus sur 21 sans réponse, p95 de 13,1 s sur T4 (voir le [bilan](integration_bilan.md)). |

Attente cumulée des trois réponses générées : environ 31 s. Pendant l'attente, parler de la chaîne : détection de
langue, recherche dense, reranking, seuil de refus, génération avec citations.

## Questions qui fonctionnent (`generated`)

| Langue | Identifiant | Question | Durée mesurée |
|---|---|---|---|
| fr | DEV002 | Quels documents présenter à l'entreprise pour demander un stage ? | 10,3 s |
| fr | DEV003 | Qui remplit la partie Identification Étudiant ? | 10,4 s |
| fr | DEV004 | Qui remplit et signe la fiche d'accord côté entreprise ? | 10,7 s |
| fr | DEV005 | À qui présenter la fiche d'accord après signature ? | 10,0 s |
| fr | CAL-FR-002 | Quels sont les deux documents à transmettre à l'entreprise pour demander un stage d'été ? | 10,5 s |
| en | DEV014 | What must I submit to the administration after the internship? | 11,2 s |
| en | DEV015 | When must I give the internship assignment document to the company? | 9,7 s |
| en | DEV013 | Who completes and signs the internship agreement for the host company? | 11,4 s |
| en | CAL-EN-002 | Where should I submit the completed summer internship agreement? | 9,1 s |
| ar | CAL-AR-011 | ما أول خطوة يجب أن أقوم بها في وثيقة الموافقة على التربص الصيفي قبل إرسالها إلى المؤسسة؟ | 9,8 s |
| ar | CAL-AR-012 | انتهيت من التربص الصيفي، فما الوثائق التي يجب أن أسلمها إلى إدارة المدرسة؟ | 12,9 s |

DEV011 (« Quelles informations la fiche de proposition de sujet PFE demande-t-elle sur le projet ? », 15,0 s) est la
réponse la plus lente de la mesure : c'est pourtant une carte de la page d'accueil, à ne pas cliquer.

## Questions sans réponse (refus, 21 sur 21 refusées)

| Langue | Identifiant | Question |
|---|---|---|
| fr | DEV019 | Combien de jours faut-il pour obtenir la lettre d'affectation ? |
| fr | DEV020 | Quelle est la durée minimale obligatoire du stage technicien ? |
| en | DEV021 | What is the internship application deadline for 2027? |
| en | DEV022 | How can I replace a lost internship assignment letter? |
| ar | DEV023 | ما هي شروط إنجاز مشروع ختم الدراسة في فرنسا؟ |
| ar | DEV024 | كم تبلغ رسوم التسجيل الحالية؟ |

Cinq de ces refus sur six sont rendus en 0,3 à 0,8 s (le LLM n'est pas appelé) ; DEV022 passe par le LLM et dure 10,1 s :
ne pas le choisir pour l'étape 5.

## À éviter : questions répondables mais refusées pendant la mesure

Le seuil de refus est prudent : 14 des 33 questions répondables ont été refusées. Ne pas les poser en soutenance
(ou les présenter comme une limite) :

- français : DEV001 « Quels types de stages d'été sont concernés par ce document ? », DEV006 « Peut-on obtenir plusieurs
  lettres d'affectation de stage ? », DEV008 « Est-il recommandé de garder une copie de la lettre d'affectation ? »,
  DEV009 « Quels documents remettre à l'administration après le stage ? », DEV010 « Quelles dates faut-il indiquer dans la
  fiche d'accord ? », CAL-FR-004, CAL-FR-005 ;
- anglais : CAL-EN-001 « Which types of summer internship are covered by these instructions? » ;
- arabe : DEV016, DEV017, DEV018, CAL-AR-002, CAL-AR-005, CAL-AR-013 (six questions répondables sur huit sont refusées :
  n'utiliser que CAL-AR-011 et CAL-AR-012).

Ne pas montrer de question de suite (« et pour le PFE ? ») : la reformulation à partir de l'historique n'est pas
branchée avant la recherche (voir le [bilan](integration_bilan.md)).

## Si quelque chose se passe mal

| Problème | Réponse |
|---|---|
| Aucune réponse après 30 s, ou « La réponse prend trop de temps » | Réessayer une fois ; sinon montrer la capture préparée de l'étape et passer à la suivante. |
| « L'assistant démarre : réessayez » | `/ready` est encore à 503 : attendre la fin du préchauffage. |
| Le tunnel répond 429 ou ne s'ouvre pas | Rejouer la cellule du tunnel, ou `TUNNEL = "ngrok"` avec le secret `NGROK_AUTHTOKEN`. Sans tunnel, la démo n'est pas joignable depuis le navigateur : passer au plan B. |
| Plus de GPU ni de session | Plan B : `docker compose up --build` (mock, `http://localhost:8000`) ; dire que les réponses sont simulées et montrer l'interface, les sources, le refus, le feedback et le thème. |

**À préparer avant la soutenance** : une capture (ou un GIF) de chaque étape 1 à 7 sur l'instance Kaggle, pour le plan B ;
l'URL du tunnel est temporaire et disparaît à l'arrêt de la session.
