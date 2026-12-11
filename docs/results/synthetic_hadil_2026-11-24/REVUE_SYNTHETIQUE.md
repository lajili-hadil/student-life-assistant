# Revue du synthétique après le retour de Hadil

Les 75 questions ont été reformulées sans préfixe documentaire ni terme-réponse nommé. Les 25 questions arabes et leurs réponses sont entièrement en arabe ; les preuves originales restent en français. Les identifiants et la séparation de génération train/validation sont conservés. Toutes les approbations restent à false.

Les noms présents dans plusieurs sources ont plusieurs pages positives dans leur split. Aucun chunk de ces pages ne sert de négatif. Les équivalences de l'autre split sont signalées pour l'audit, sans réutilisation dans l'entraînement.

## Contrôles de surface

| Problème | Avant | Après |
|---|---:|---:|
| document_hint | 75 | 0 |
| answer_named_in_question | 30 | 0 |
| latin_in_arabic_question | 25 | 0 |
| latin_in_arabic_answer | 25 | 0 |

Le détecteur vérifie aussi les alias traduits : son décompte avant correction peut différer des 14 cas repérés manuellement par Hadil.

## Diagnostic lexical fixe

Recherche sur les cinq documents, avec le même index et les mêmes pages positives avant/après. Les paramètres n'ont pas été choisis sur ces scores. Un index contenant le seul document de validation rendrait tout Hit@1 trivial ; il n'est pas utilisé ici.

| Validation | Hit@1 avant | Hit@1 après | MRR@10 avant | MRR@10 après | Meilleur score nul après |
|---|---:|---:|---:|---:|---:|
| fr | 1.0 | 1.000 | 1.0 | 1.000 | 0/5 |
| en | 1.0 | 0.200 | 1.0 | 0.333 | 2/5 |
| ar | 1.0 | 0.000 | 1.0 | 0.156 | 5/5 |

Fixed lexical sanity check, not a model-selection result. Arabic zero-score ties are not semantic success. Fifteen validation questions cover only five fact slots from one source. No goal of reaching a chosen lower score; no fine-tuning executed.

Compatibilité avec le loader de Hadil : 75 lignes ignorées par défaut car non approuvées ; 75 lignes mappables en aperçu explicite. Aucun entraînement ni approbation humaine n'a été exécuté. Les noms des disciplines et outils dans les sources ne suffisent pas à garantir tous les détails pédagogiques suggérés par une question : la revue sémantique finale reste nécessaire.
