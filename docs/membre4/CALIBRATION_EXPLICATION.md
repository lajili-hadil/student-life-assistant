# À quoi sert la calibration du refus

La calibration consiste à choisir le seuil à partir duquel le système juge les preuves insuffisantes pour répondre. Elle ne valide pas les documents de l'école et ne remplace pas l'entraînement du reranker.

Le membre 4 fournit 30 questions de calibration annotées : 15 auxquelles le corpus répond et 15 refus proches, répartis en FR/EN/AR. Par exemple, le document indique les pièces d'une demande de stage, mais ne précise pas en combien de jours une affectation sera délivrée. Les deux questions parlent de stages ; le système doit reconnaître la différence entre thème proche et preuve suffisante.

Wiem est responsable du reranker et de la fonction de refus, d'après la répartition du projet et ses messages. Elle exécute son modèle sur ces questions, observe les scores, compare les décisions aux labels, puis choisit le seuil. Le membre 4 doit lui donner les questions, preuves, labels et la version exacte du corpus. Wiem fournit les scores réels et le réglage technique. Aucun score du modèle ni seuil calibré n'a été inventé ici.

Un seuil trop permissif peut laisser passer des réponses sans preuve ; un seuil trop strict peut refuser des questions auxquelles les documents répondent. Le choix doit documenter ce compromis, avec précision et rappel du refus.

Figer le corpus signifie identifier exactement les fichiers et extractions présents dans l'index, avec leurs empreintes et la configuration de recherche. Le dossier collecté et le corpus effectivement indexé ne sont pas automatiquement identiques. Les profils core et review du pack rendent cette différence explicite. Si une nouvelle source est ajoutée, revoir les labels sans réponse et vérifier la calibration.

Les 30 questions servent à régler le seuil. Le jeu final de 90 sert ensuite à mesurer le système avec les paramètres déjà fixés ; il ne sert pas à chercher le meilleur seuil. Les 90 candidats sont actuellement assistés par IA, revus par l'assistant et sans validation humaine déclarée effectuée.
