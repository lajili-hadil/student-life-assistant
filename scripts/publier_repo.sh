#!/usr/bin/env bash
# Initialise le dépôt Git, crée les branches de l'équipe et pousse le tout sur GitHub.
#
# Usage : bash scripts/publier_repo.sh https://github.com/<ton-compte>/student-life-assistant.git
# Créer d'abord un dépôt VIDE sur GitHub (sans README, sans .gitignore, sans licence).

set -euo pipefail

REMOTE_URL="${1:-}"
if [ -z "$REMOTE_URL" ]; then
  echo "Usage : bash scripts/publier_repo.sh <url-du-depot-github>"
  exit 1
fi

cd "$(dirname "$0")/.."

if [ -d .git ]; then
  echo "Un dépôt Git existe déjà ici. Arrêt."
  exit 1
fi

git init -b main
git add .
git commit -m "init: structure du projet, formats d'échange et pipeline simulé"

git branch develop
for b in feature/retrieval feature/reranking feature/generation feature/data-eval feature/app; do
  git branch "$b" develop
done

git remote add origin "$REMOTE_URL"
git push -u origin main
git push -u origin develop
git push origin feature/retrieval feature/reranking feature/generation feature/data-eval feature/app

echo
echo "Dépôt publié. Branches : main, develop et 5 branches feature/."
