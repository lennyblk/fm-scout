#!/bin/bash
# Double-clic : lance FM Scout et ouvre la page dans le navigateur.
cd "$(dirname "$0")" || exit 1
if [ ! -x .venv/bin/fm-scout ]; then
  echo "FM Scout n'est pas installé : voir le README, section Installation sur Mac."
  read -r -p "Entrée pour fermer"
  exit 1
fi
echo "FM Scout tourne. Ferme cette fenêtre (ou Ctrl+C) pour l'arrêter."
exec .venv/bin/fm-scout web
