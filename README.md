## Installation sur Mac (Apple Silicon)

1. **Copier le projet.** Copie le dossier `fm-scout` (clé USB, GitHub privé...) **sans le dossier
   `.venv`**, propre à Windows. Mets-le par exemple dans `~/Documents/fm-scout`.

2. **Python 3.12 ou plus.** Dans le Terminal :

   ```bash
   python3 --version
   ```

   S'il est absent ou plus ancien, installe-le depuis <https://www.python.org/downloads/>, puis
   rouvre le Terminal.

3. **Installer fm-scout :**

   ```bash
   cd ~/Documents/fm-scout
   python3 -m venv .venv
   .venv/bin/python -m pip install -e ".[dev,fmsave,web]"
   .venv/bin/python -m pytest -q
   ```

   La dernière commande doit finir par « passed ».

4. **Installer l'IA :** <https://ollama.com/download>, ouvre l'application une fois, puis :

   ```bash
   ollama pull qwen3:8b
   ollama create fm-scout -f Modelfile.mac
   .venv/bin/python eval_tools.py
   ```

   Environ 5 Go à télécharger. Vise au moins 10/12 sur « Outil + arguments ».

5. **Vérifier ta partie** (sauvegarde d'abord dans FM27) :

   ```bash
   .venv/bin/fm-scout inspect
   ```

   Tu dois voir ton club, la date et ton budget.

## Installation sur Windows

Python 3.12+ et [Ollama](https://ollama.com/download) installés, dans PowerShell :

```powershell
cd C:\chemin\vers\fm-scout
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -e ".[dev,fmsave,web]"
.venv\Scripts\python -m pytest -q
ollama pull qwen3.5:4b
ollama create fm-scout -f Modelfile
.venv\Scripts\python eval_tools.py
.venv\Scripts\fm-scout inspect
```

## Interface web (recommandé)

**Créer l'app une fois** (icône dans le Dock sur Mac, sur le bureau et dans le menu Démarrer sur
Windows), avec l'image de ton choix (PNG, JPG… ; une photo est recadrée et arrondie) :

```bash
.venv/bin/fm-scout --save ajax app --icon ~/Images/mon-icone.png      # Mac
.venv\Scripts\fm-scout --save ajax app --icon C:\chemin\mon-icone.png  # Windows
```

- Mac : l'app est dans `/Applications/FM Scout.app` : lance-la avec Spotlight, ou glisse-la dans le Dock.
  Pour changer d'icône, relance la commande (enlève puis remets l'app dans le Dock si l'ancienne reste).
- Windows : clic droit sur le raccourci > Épingler à la barre des tâches.
- Un clic lance FM Scout sans fenêtre de terminal et ouvre la page ; un second clic rouvre juste la
  page. Pour l'arrêter : bouton « Arrêter FM Scout » en bas à gauche. Journal : `~/.fm-scout/fm-scout.log`.
- Si tu déplaces le dossier du projet, relance la commande.

Sans app : double-clique sur **`FM Scout.bat`** (Windows) ou **`FM Scout.command`** (Mac), ou lance
`fm-scout web`. La page s'ouvre sur <http://127.0.0.1:8765> ; ferme la fenêtre noire pour arrêter.

- **Temps réel** : dès que tu sauvegardes dans FM, la page se recharge toute seule (≈ 10 s de
  lecture). Rien n'est mis en ligne : tout reste sur ta machine.
- **Recommandations** : postes à renforcer, recrues, plan d'achat, budget modifiable dans la page.
- **Effectif** : ton onze sur le terrain d'après le plan d'effectif, écart à la référence, tableau
  triable (forme, stats de la saison, contrat).
- **Fiche joueur** (clic sur n'importe quel nom) : attributs, rôles, postes, profil radar comparé à ton
  titulaire, CA/PA, stats de la saison, carrière, contrat et clauses, blessures, personnalité.
- **Recherche** : tous les joueurs de la save, filtres poste, rôle, âge, prix, salaire, CA/PA.
- **Scout IA** : le chat, dans la page (Ollama doit tourner). Il cherche dans ta save, affiche ses
  joueurs en cartes cliquables ; une nouvelle sauvegarde remet la conversation à zéro.
- **Logos et drapeaux** : ceux de ton pack graphique FM (dossier `graphics`, ex. TCM). **Photos** : il
  faut un facepack installé dans FM ; sans lui, les initiales s'affichent.
- Mac : au premier double-clic, si macOS bloque le fichier, clic droit > Ouvrir.

## Utilisation

**Sauvegarde dans FM27 avant**

| Je veux                          | Commande                                                                            |
| -------------------------------- | ----------------------------------------------------------------------------------- |
| Discuter avec le scout (IA)      | `fm-scout --save ajax`                                                              |
| Poser une seule question (IA)    | `fm-scout --save ajax ask "qui recruter cet été ?"`                                 |
| Postes à renforcer et recrues    | `fm-scout --save ajax recommend`                                                    |
| ... autre budget ou autre saison | `fm-scout --save ajax recommend --budget 40M --season 2`                            |
| Chercher des joueurs             | `fm-scout --save ajax search --pos MDC --max-age 21 --max-fee 5M --role sentinelle` |
| Comparer                         | `fm-scout --save ajax compare "Nom 1" "Nom 2" --role sentinelle`                    |
| Voir mon effectif                | `fm-scout --save ajax needs`                                                        |
| Voir les rôles                   | `fm-scout roles`                                                                    |

- Pendant une discussion, une nouvelle sauvegarde est rechargée avant ta question suivante (la
  conversation repart alors de zéro). Les autres commandes relisent la save à chaque lancement.
- Seuls `ask` et la discussion utilisent l'IA.
- `--save ajax` prend la save la plus récente dont le nom contient « ajax ». Sans `--save`, la plus
  récente de toutes. Un chemin complet marche aussi.
- Saisons de `recommend` : 0 en cours (défaut), 1 prochaine, 2 suivante.
- Budget et marge salariale : la save n'en garde qu'un relevé par mois (celui de fin du mois
  précédent). Si tu les as changés depuis, passe `--budget 12M`.
- `search --max-wage` : par semaine, ou `80K/mois`.

## Comment `recommend` décide

Tout est déterministe (pas d'IA). Les valeurs entre parenthèses sont les réglages par défaut de
`src/fm_scout/data/recommend.yaml`.

### 1. Ton XI, d'après le plan d'effectif

- Saison lue : en cours par défaut (`--season`).
- Chaque place de ta tactique lit sa case du plan : n°1 = titulaire, suivant libre = doublure. Ton
  ordre prime sur les notes. Un joueur n'est titulaire qu'à un seul poste.
- Poste à 3 cases (DC, MDC, MC, MOC, BU) : 1 place = case du milieu, 2 places = droite + gauche,
  3 places = les trois.
- Sans plan lisible : meilleure répartition de l'effectif selon les notes.

### 2. Les unités

| Terme | Unité | Calcul |
| --- | --- | --- |
| **Score** (ex. `64.1`) | 0 à 100 | Moyenne pondérée des attributs (1-20) du rôle, ramenée sur 100 : 1 → 0, 20 → 100. Meilleur rôle du joueur pour ce poste. Repères : 64 ≈ 13/20, 73 ≈ 15/20, 80 ≈ 16/20. |
| **Référence** (ex. `70.5`) | score | Les 20 clubs (`peer_clubs`) dont l'effectif a le niveau le plus proche du tien (CA moyenne de leurs 11 meilleurs joueurs, `peer_level_players`), tous championnats confondus ; dans chacun, meilleur(s) joueur(s) au poste ; médiane de ces clubs. Le niveau à viser. `peer_by: reputation` compare plutôt aux clubs de réputation proche (bien plus exigeant : Chelsea, Dortmund…). |
| **CA / PA** | 0 à 200 | Capacité actuelle / potentiel, cachés par le jeu (`show_hidden = true`). |
| **Potentiel +x** | score | Bonus jeunes = `growth_weight (0.08) × (PA − CA)`, entier jusqu'à 20 ans, dégressif, nul à 26 ans. Pour tes joueurs, compté seulement pour les saisons à venir. |
| **Prix ~x€** | € | Prix demandé si connu, sinon valeur estimée × `fee_margin (1.25)` : la valeur n'est pas un prix de vente. |
| **x€/sem** | € par semaine | Salaire actuel du joueur. |

### 3. Faible ou pas

- **Titulaire** signalé s'il est sous la référence (score + potentiel).
- **Doublure** faible si elle est sous la référence − `backup_tolerance (5)`.
- **Doublure meilleure que le titulaire** d'au moins `swap_margin (3)` points : conseil « à
  inverser dans ton plan », et le poste est jugé avec le meilleur des deux en titulaire.

### 4. Priorité des postes (l'ordre 1, 2, 3…)

Chaque problème ajoute des points ; les postes sont triés du plus au moins de points.

| Problème | Points (`weights`) |
| --- | --- |
| Personne au poste | 40 |
| Pas de doublure | 15 |
| Titulaire sous la référence | 4 par point d'écart |
| Doublure sous référence − 5 | 1 par point d'écart |
| Titulaire de 31 ans ou plus (`aging_age`) | 8 |
| Contrat du titulaire finissant dans les 13 mois | 8 |

Exemple : titulaire 8.7 sous la référence et doublure 3.3 sous la tolérance → 8.7 × 4 + 3.3 × 1 ≈
38 points. Les `priorities (4)` premiers postes ont des recrues ; les autres vont dans « Moins
urgent », ceux à 0 point dans « Rien à signaler ».

### 5. Recrues proposées

Par poste, au plus `candidates (5)`, triées par score + potentiel. Une recrue doit :

- être au moins `min_upgrade (1)` point au-dessus du titulaire (si le titulaire est le problème),
  sinon de la doublure. Un espoir peut être `prospect_tolerance (4)` points en dessous si son
  potentiel compense ;
- avoir une CA d'au plus `ca_tolerance (15)` de moins que le joueur remplacé, sauf espoir de moins de
  26 ans dont la PA atteint ce niveau (évite les notes de rôle flatteuses) ;
- avoir au plus `max_age (28)` ans, ne pas être prêtée, venir d'un club de réputation au plus
  `reputation_margin (300)` au-dessus du tien ;
- coûter moins que le budget, et gagner au plus `wage_factor (1.0)` × ton plus gros salaire, dans ta
  marge salariale.

Lecture d'une ligne :

```
Aleix Garrido, 23 ans, Eibar | ~2.9M€, 8.3K€/sem | meneur_recule 74, +9.9 (titulaire) | CA 133 PA 152, potentiel +0.8
```

`meneur_recule 74` : meilleur rôle et son score. `+9.9 (titulaire)` : gain sur ton titulaire
(`(doublure)` : sur ta doublure).

### 6. Plan d'achat (`=>`)

Au plus une recrue par poste prioritaire : la combinaison au plus grand gain total (score gagné +
potentiel ; une doublure compte moitié, un poste vide vaut 10) sans dépasser le budget ni la marge
salariale.

## Réglages

- `config.toml` : save par défaut, modèle, `money_rate`, `show_hidden`.
  - `money_rate` = montant affiché en jeu / montant lu. 1.167 a été mesuré sur une seule partie :
    vérifie-le avec le salaire d'un de tes joueurs si tu changes de partie.
  - `show_hidden = true` lit la vraie CA/PA, cachée par le jeu. `false` : le potentiel ne compte plus.
- `src/fm_scout/data/recommend.yaml` : poids, âge maximum, marge de prix, importance du potentiel.
- `src/fm_scout/data/roles.yaml` : attributs importants par rôle.
- `src/fm_scout/data/zones.yaml` : profondeur souhaitée pour `needs`.
- Variables d'environnement : `FM_SCOUT_SAVE`, `FM_SCOUT_MODEL`, `FM_SCOUT_LLM_URL`, `FM_SCOUT_CSV`.
