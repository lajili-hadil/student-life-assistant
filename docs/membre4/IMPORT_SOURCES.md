# Accéder aux sources et reconstruire le corpus

Les 23 sources originales sont incluses dans data/raw : 12 PDF, 8 PNG, 1 JPG, 1 classeur Excel et 1 extrait texte du site. Le registre, le corpus, les extractions par page, les jeux de questions et les scripts sont également présents. Le pack séparé n’est plus nécessaire après clonage de la branche M4.

Depuis une copie du dépôt, sélectionner la branche codex/membre4-data-evaluation-20261123, installer les dépendances optionnelles et vérifier les données :

    pip install -r scripts/membre4/requirements_m4.txt
    python -X utf8 scripts/membre4/check_data.py

Pour reconstruire les fichiers générés, conserver les annotations humaines dans une copie distincte, puis exécuter :

    python -X utf8 scripts/membre4/build_data.py
    python -X utf8 scripts/membre4/prepare_deliverables.py
    python -X utf8 scripts/membre4/create_90_candidates.py
    python -X utf8 scripts/membre4/record_school_review.py
    python -X utf8 scripts/membre4/check_data.py

Le registre donne le chemin et l’empreinte SHA256 de chaque original. Le fichier .gitattributes empêche la conversion des fins de ligne dans data/raw, y compris pour l’extrait texte du site. Les octets des sources restent identiques après clonage.

Le script import_sources.py reste disponible pour restaurer les mêmes originaux depuis un pack facultatif. Il ne lit que les fichiers du manifeste et refuse un contenu dont l’empreinte diffère.

Les anciens dossiers de nettoyage et les ZIP de sauvegarde sont des doublons locaux ; les données actives sont dans data. Les poids de modèles et secrets restent exclus de Git. La présence de tous les fichiers ne signifie pas que la calibration, le test humain et l’audit du chatbot sont terminés.
