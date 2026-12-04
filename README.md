# FM Scout

## Windows

Installer Python 3.12+ (cocher "Add to PATH") et Ollama (https://ollama.com/download).
Copier le dossier sans `.venv`, puis dans PowerShell :

```powershell
cd C:\chemin\vers\fm-scout
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -e ".[dev,fmsave,web]"
ollama pull qwen3.5:4b
ollama create fm-scout -f Modelfile
.venv\Scripts\fm-scout --save ajax app --icon C:\chemin\image.png
```

La dernière commande crée le raccourci sur le bureau et dans le menu Démarrer (clic droit > Épingler à la barre des tâches).
Sans `--icon` : icône par défaut.

Si ça coince : `.venv\Scripts\fm-scout --save ajax web` pour voir l'erreur, ou double-clic sur `FM Scout.bat`.
Journal de l'app : `%USERPROFILE%\.fm-scout\fm-scout.log`.

## Mac

```bash
cd ~/Documents/GitHub/fm-scout
python3 -m venv .venv
.venv/bin/python -m pip install -e ".[dev,fmsave,web]"
ollama pull qwen3:8b
ollama create fm-scout -f Modelfile.mac
.venv/bin/fm-scout --save ajax app --icon ~/chemin/image.png
```

L'app va dans `/Applications`, se lance par Spotlight ou le Dock. Journal : `~/.fm-scout/fm-scout.log`.

## À savoir

- Mac : fenêtre à part, la fermer quitte FM Scout. Windows : fenêtre Edge sans barre d'adresse, arrêter avec le bouton en bas à gauche.
- Se recharge à chaque save.
- Scout IA : Ollama doit tourner.
- Plan d'effectif : seul l'onglet saison en cours compte.
- Budget : la save garde un relevé par mois, le corriger dans la page si besoin.
- Dossier déplacé ou nouvelle icône : relancer la commande `app`.
- Réglages : `src/fm_scout/data/recommend.yaml`, puis relancer FM Scout.
