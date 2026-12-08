# Données du projet ESPRIM

Les sources originales sont dans `raw`, par thème. Le registre et les extractions sont reconstruisibles avec les scripts de `scripts/membre4`.

Commencer par **docs/membre4/PASSATION_MEMBRE4.md**, situé à la racine du projet : il décrit les fichiers à transmettre, les limites, les commandes et les validations humaines restantes.

Le profil `core` garde DOC002/DOC003, identiques au corpus initial de Wiem. Les nouvelles sources sont dans un profil `review` : leur collecte ne vaut pas approbation automatique pour l’index de production. Les documents anciens, doublons et captures ont des statuts explicites.

Ne pas entraîner sur les documents réservés au test. Les données synthétiques et annotations non relues sont des brouillons. Le fichier `evaluation/test/questions_test.jsonl` est volontairement vide tant que les 90 questions humaines n’ont pas été rédigées et approuvées.

Un lot supplémentaire de 90 questions avec réponses et preuves est disponible dans `evaluation/test/candidats_90_validation_humaine`. Il est assisté par IA, contient 30 intentions traduites dans trois langues, et attend une validation humaine. Il ne doit pas être présenté comme rédigé humainement ni remplacer automatiquement le test humain final. Le script `scripts/membre4/create_90_candidates.py` le reconstruit.

Les PDF, images et le classeur originaux sont inclus dans `raw/`, avec leurs empreintes dans le registre. Les textes par page sont également inclus dans `processed/texts/`. Un clone de la branche M4 suffit pour accéder aux données ; le pack ZIP est une copie facultative.

Le synthétique v2 du 24 novembre corrige le retour de Hadil : 75 questions formulées comme un étudiant, sans nom de brochure ni réponse nommée dans la question, avec questions et réponses arabes sans lettres latines. Les deux CSV de `training` sont les fichiers de relecture. `approved_for_training=false` est conservé pour chaque ligne. Pour ne régénérer que ces données : `python -X utf8 scripts/membre4/prepare_deliverables.py --synthetic-only`. Le contrôle comparatif est reproductible avec `python -X utf8 scripts/membre4/audit_synthetic.py --before-ref 205d523`.
