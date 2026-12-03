# ACL

Ensemble des backlogs et autres détails dans le projet (dossier `Sprint/`).

# EXECUTION

Le projet utilise [uv](https://docs.astral.sh/uv/) pour gérer Python et les dépendances (`pygame`).

## 1. Installer uv (une seule fois)

Linux / macOS :

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

Windows (PowerShell) :

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

Fermer puis rouvrir le terminal, et vérifier l'installation avec `uv --version`.

## 2. Lancer le jeu

Depuis la racine du projet :

```bash
uv run src/main.py
```

Au premier lancement, uv crée automatiquement l'environnement virtuel `.venv` et installe les dépendances. Il n'y a rien d'autre à faire (pas besoin de `pip install` ni d'activer le venv).

Il est aussi possible d'utiliser le Makefile :

```bash
make play
```

## Jouer sans rien installer

À chaque push, GitHub fabrique le jeu en exécutable pour Windows et Linux (fichier `.github/workflows/executables.yml`) :

1. Ouvrir l'onglet **Actions** du dépôt sur GitHub, puis la dernière exécution de **Executables**.
2. En bas de la page, télécharger **ACL-Labyrinthe-Windows** (ou **-Linux**), puis décompresser.
3. Lancer `ACL-Labyrinthe.exe`. Python n'est pas nécessaire.

Windows peut afficher « Windows a protégé votre ordinateur » (l'exécutable n'est pas signé) : cliquer sur **Informations complémentaires**, puis **Exécuter quand même**.

# COMMANDES

Toutes les touches se changent dans **Paramètres → Commandes**.

| Action                             | Touche par défaut |
| ---------------------------------- | ----------------- |
| Se déplacer                        | Z Q S D           |
| Orienter la lampe                  | Flèches           |
| Courir (bruyant, fatigue)          | Maj gauche        |
| Marcher discrètement (silence)     | Ctrl gauche       |
| Tirer / Recharger                  | E / R             |
| Flash (surcharge de la lampe)      | F                 |
| Lancer une fusée éclairante        | G                 |
| Lancer un leurre (boîte à musique) | C                 |
| Pouvoir de la classe               | A                 |
| Changer d'arme                     | Tab               |
| Roulade d'esquive                  | Espace            |
| Ultime (quand la jauge est pleine) | X                 |
| Signaler un endroit à l'équipe     | V                 |
| Carte (maintenir)                  | M                 |

Multijoueur : le pseudo se tape sur l'écran Multijoueur ; dans le salon, l'hôte choisit le mode avec M (coopération, chacun pour soi, 2 contre 2) et la carte avec haut / bas.
| Pause | Échap |
| Plein écran | F11 |

Le but : trouver la clé, puis atteindre la sortie (le puits qui passe du rouge au vert).

# HISTOIRE, CLASSES ET ARMES

**Jouer** ouvre l'écran de préparation : on choisit sa classe (gauche / droite) et le chapitre (haut / bas), ou une partie libre.

| Classe        | Points forts                   | Pouvoir (touche A)                                          |
| ------------- | ------------------------------ | ----------------------------------------------------------- |
| La Survivante | Équilibrée                     | Instinct : voit les yeux de tous les monstres               |
| Le Boxeur     | Beaucoup de vie, gros poings   | Uppercut : assomme et projette tout autour                  |
| Le Coureur    | Rapide, très endurant, fragile | Second souffle : sprint silencieux sans fatigue             |
| Darren        | Le charmeur                    | Baratin : un monstre charmé se bat pour lui                 |
| La Médecin    | Relève deux fois plus vite     | Trousse : soigne l'équipe et relève un allié instantanément |

L'histoire compte 5 chapitres (Caves, Égouts, Crypte, Forge, Cœur), chacun avec son décor et ses monstres. Le dernier se termine par un combat contre le Gardien. Réussir un chapitre débloque le suivant.

Les armes se trouvent dans le labyrinthe : revolver, taser (étourdit), fusil à pompe, mitraillette (automatique), arbalète (silencieuse, transperce) et lance-flammes (brûle). Les munitions ramassées remplissent toutes les armes.

Le labyrinthe vit : les rats fuient seuls mais mordent en bande, les goules mangent les cadavres et chassent les autres monstres, les araignées dévorent les rats.

Certains mystères demandent plusieurs parties : des pages de journal à retrouver et une silhouette qui laisse une rune quand on l'éclaire. Le **Journal** du menu principal garde tout ce qui a été découvert.

# MULTIJOUEUR

Jusqu'à 4 joueurs en coopération, sur le même réseau : même Wi-Fi, ou partage de connexion d'un téléphone. Les échanges restent sur le réseau local et ne consomment pas de données mobiles.

1. Tout le monde a **la même version du jeu** (le même exécutable, ou le même commit).
2. L'hôte choisit la difficulté, puis **Multijoueur → Héberger une partie**. Son adresse s'affiche en grand (par exemple `192.168.43.12`).
3. Les autres joueurs : **Multijoueur → Rejoindre une partie**, tapent cette adresse puis Entrée.
4. Chacun choisit sa classe dans le salon (gauche / droite). L'hôte choisit aussi le chapitre (haut / bas) et peut activer le **tir allié** (T).
5. Quand tout le monde est dans la liste, l'hôte clique sur **Lancer la partie**.

En jeu : chaque lampe a sa couleur et chaque joueur son numéro. Une flèche au bord de l'écran indique un coéquipier éloigné. La clé est commune à toute l'équipe. Un joueur à terre se relève si un allié reste près de lui quelques secondes, avant qu'il ne se vide de son sang (45 s). La partie est perdue quand tout le monde est à terre. Échap ouvre un menu, mais le monde continue.

Si « Rejoindre » n'aboutit pas :

- **Pare-feu Windows de l'hôte** (cause la plus fréquente) : accepter l'accès réseau de Python ou du jeu quand Windows le demande, y compris sur les réseaux **publics** (un partage de connexion est souvent classé public). Sinon, passer le réseau en **privé** dans les paramètres Wi-Fi.
- **Linux** avec `ufw` : `sudo ufw allow 50505/tcp`.
- Vérifier que les deux ordinateurs sont bien connectés au même réseau.

## Installer make (optionnel)

`make` est un programme système : il ne s'installe pas avec `uv` ni `pip`.

Linux (Debian / Ubuntu) :

```bash
sudo apt install make
```

macOS :

```bash
xcode-select --install
```

Windows (PowerShell) :

```powershell
winget install ezwinports.make
```

Fermer puis rouvrir le terminal, et vérifier l'installation avec `make --version`.

## Formater avec Prettier

[Prettier](https://prettier.io/) formate les fichiers Markdown, JSON, YAML, HTML, CSS, JS, etc. Il ne gère pas le Python.

### 1. Installer Node.js (une seule fois)

Prettier a besoin de Node.js, qui fournit les commandes `node`, `npm` et `npx`.

Windows (PowerShell) :

```powershell
winget install OpenJS.NodeJS.LTS
```

Linux (Debian / Ubuntu) :

```bash
sudo apt install nodejs npm
```

macOS :

```bash
brew install node
```

Sinon, télécharger la version LTS sur [nodejs.org](https://nodejs.org). Fermer puis rouvrir le terminal, et vérifier l'installation avec `node -v` et `npx -v`.

Sous Windows, si PowerShell indique que l'exécution de scripts est désactivée, lancer une fois :

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

### 2. Lancer Prettier

Depuis la racine du projet :

```bash
npx prettier --write .
```

`npx` télécharge Prettier automatiquement au premier lancement. Pour seulement vérifier le formatage sans modifier les fichiers :

```bash
npx prettier --check .
```

## Ajouter une dépendance

```bash
uv add <nom_du_paquet>
```

La dépendance est ajoutée au `pyproject.toml` et sera installée pour tout le monde au prochain `uv run`.

## Problèmes fréquents

- **Environnement cassé** : supprimer le dossier `.venv` (`rm -rf .venv`) puis relancer `uv run src/main.py`, il sera recréé.
- **PyCharm** : sélectionner `.venv` comme interpréteur dans _Settings → Project → Python Interpreter_.
- **`npx` : le terme n'est pas reconnu** : Node.js n'est pas installé ou le terminal n'a pas été rouvert après son installation.
- **`make` : le terme n'est pas reconnu** : `make` n'est pas installé ou le terminal n'a pas été rouvert après son installation.
