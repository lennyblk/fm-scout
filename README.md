# FM Scout

<p align="center">
  <img src="docs/preview.gif" width="720" alt="Aperçu de FM Scout">
</p>

## Windows

Installer Python 3.12+ (cocher "Add to PATH").
Copier le dossier sans `.venv`, puis dans PowerShell :

```powershell
cd C:\chemin\vers\fm-scout
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -e ".[dev,fmsave,web]"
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
.venv/bin/fm-scout --save ajax app --icon ~/chemin/image.png
```

L'app va dans `/Applications`, se lance par Spotlight ou le Dock. Journal : `~/.fm-scout/fm-scout.log`.

## À savoir

- Mac : fenêtre à part, la fermer quitte FM Scout. Windows : fenêtre Edge sans barre d'adresse, arrêter avec le bouton en bas à gauche.
- Se recharge à chaque save.
- Contrats : recopier l'offre vue dans le jeu, l'app dit si elle vaut le coup.
- Plan d'effectif : seul l'onglet saison en cours compte.
- Budget : la save garde un relevé par mois, le corriger dans la page si besoin.
- Dossier déplacé ou nouvelle icône : relancer la commande `app`.
- Réglages : `src/fm_scout/data/recommend.yaml`, puis relancer FM Scout.
