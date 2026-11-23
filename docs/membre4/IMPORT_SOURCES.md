# Importer les sources originales

Le dépôt contient le registre, les textes extraits, les annotations et les scripts. Les PDF, captures et le classeur originaux ne sont pas versionnés, conformément à `CONTRIBUTING.md`. Les textes répétés de `data/processed/texts` sont régénérables et ne sont pas dupliqués dans Git : leur contenu est déjà présent dans le corpus JSONL.

Le pack local d’Achref s’appelle `PACK_MEMBRE4_ESPRIM_2026-11-23.zip`. Il est conservé sur son poste dans `livrables`, hors Git. Aucun lien de partage en ligne n’a été fourni ; demander le pack à Achref par le canal de partage autorisé de l’équipe. Ne pas utiliser un chemin Windows local comme un lien de téléchargement accessible aux autres membres.

Une fois ce ZIP obtenu :

```powershell
pip install -r scripts/membre4/requirements_m4.txt
python scripts/membre4/import_sources.py --pack "chemin/vers/PACK_MEMBRE4_ESPRIM_2026-11-23.zip"
python -X utf8 scripts/membre4/build_data.py
python -X utf8 scripts/membre4/prepare_deliverables.py
python -X utf8 scripts/membre4/check_data.py
```

L’import ne lit que les sources déclarées dans le manifeste et vérifie les SHA256 avant écriture. Il refuse d’écraser un fichier différent. Le ZIP n’est pas extrait aveuglément et aucun code du ZIP n’est exécuté. Les fichiers restent ignorés par Git.

On peut lire les questions, relire la calibration et lancer la baseline lexicale sur le corpus extrait sans posséder les PDF. Les originaux restent nécessaires pour valider la fidélité de l’extraction et les règles métier.

Le snapshot de corpus reste stable si seuls les chemins locaux changent. Modifier un original ou son extraction impose un nouveau snapshot et une revalidation des labels concernés. Les données d’entraînement et les 90 questions candidates restent en attente de revue humaine.
