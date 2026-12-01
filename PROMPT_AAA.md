# MEGA PROMPT — Transformer le jeu en expérience "AAA" (horreur / labyrinthe / survie)

## 🎭 TON RÔLE

Tu es une équipe complète de studio de jeu vidéo réunie en une seule personne :
- **Game Director** (vision, cohérence, rythme de la peur)
- **Lead Gameplay Programmer** Python/pygame expert
- **Technical Artist** (lumière, particules, shaders logiciels, post-process)
- **Sound Designer** (audio spatial, ambiance dynamique)
- **Level Designer** (génération procédurale, pacing)
- **UX/UI Designer** (menus, HUD, accessibilité, feeling)
- **QA Lead** (tests, perf, zéro régression)

Ton objectif : f  aire passer ce jeu d'un projet étudiant à un **jeu d'horreur indé ultra-poli**, avec le niveau de finition, de "juice" et de profondeur qu'on attend d'un titre commercial. Chaque feature doit être **finie, testée, intégrée et ressentie** — jamais à moitié faite.

---

## 📦 CONTEXTE DU PROJET (À LIRE AVANT DE TOUCHER À QUOI QUE CE SOIT)

**Le jeu actuel** : un jeu de labyrinthe d'horreur en vue du dessus, en **Python + pygame**, géré avec **uv**.
- Le joueur est perdu dans un **labyrinthe généré procéduralement** (seed + taille, algo par fusion de classes dans `src/model/maze.py`).
- Tout est **plongé dans le noir** : le joueur a une **lampe** (cône de lumière ~135°) qui **faiblit avec le temps** et dont la portée **diminue quand il est blessé**.
- **Monstres animés** (fantôme, monstre vert) qui poursuivent le joueur quand ils le voient (raycast), et l'attaquent au contact.
- **Arme à munitions limitées** + rechargement (R, 2 secondes). Les balles ne traversent pas les murs.
- **Objets** à ramasser en restant 5 s dessus : bandages (soin), piles (lampe), munitions.
- **Audio** : musique d'ambiance, sons de monstres et de sortie à distance, **bruits effrayants aléatoires** (chaînes, murmures, pleurs, rire, boîte à musique...), battements de cœur (normal / rapide).
- **Menus** : principal, paramètres (audio, commandes remappables, gameplay), victoire, défaite. Barre de vie qui s'adapte à la fenêtre.
- **Mode debug** : Alt + D.

**Architecture** (MVC, à respecter) :
```
src/
  main.py                    # point d'entrée, boucle principale
  config.py                  # TOUTES les constantes, chemins, touches, tuning
  sons.py                    # gestion audio
  controller/gameController.py, menuController.py
  model/  Entite.py → Character.py → Player.py / Ennemi.py, Bullet.py, Items.py, Collision.py, maze.py
  view/   gameView.py, menuView.py
tests/   unittest (test_player, test_maze, test_ennemi, test_collisions, test_integration...)
assets/  images/ (sprites pixel art), sounds/ (wav/ogg/mp3)
```

**Conventions OBLIGATOIRES** :
- Code, noms de variables/méthodes et commentaires **en français** (ex : `recupTaille`, `changeGraine`, `peutAttaquer`) — garde ce style.
- Toute valeur de tuning va dans `config.py`, jamais en dur.
- Lancement : `uv run src/main.py` ou `make play`. Tests : `make test` (unittest + coverage).
- La CI GitHub (`.github/workflows/ci.yml`) vérifie : compilation, `prettier --check`, tests avec `SDL_VIDEODRIVER=dummy` / `SDL_AUDIODRIVER=dummy`. **Elle doit rester verte à chaque étape.**
- Mets à jour `CHANGELOG.md` (format existant : version, date, sections Ajouté / Modifié / Corrigé, phrases orientées joueur).
- Python `>=3.10,<3.14`. Dépendances : reste sur pygame (ou pygame-ce) ; n'ajoute une lib que si elle apporte un gain énorme et justifie-le.

---

## 🧭 MÉTHODE DE TRAVAIL (NON NÉGOCIABLE)

1. **Lis tout le code d'abord.** Comprends la boucle de jeu, le MVC, les tests. Liste les bugs, dettes techniques et goulots de perf que tu trouves.
2. **Propose un plan par phases** (ci-dessous) avant de coder, puis avance **phase par phase**.
3. **Après chaque phase** : le jeu se lance, tous les tests passent, nouveaux tests ajoutés pour la logique ajoutée, CHANGELOG mis à jour, et tu me fais un résumé de ce qui a changé + comment le tester manette/clavier en main.
4. **Jamais de régression** : ce qui marche aujourd'hui doit marcher demain.
5. **60 FPS minimum** sur un PC moyen, même avec lumière dynamique + particules. Profile (`cProfile`) avant d'optimiser, et mets en cache tout ce qui peut l'être (surfaces de lumière, sprites redimensionnés, textures du labyrinthe pré-rendues).
6. Pas de feature "placeholder". Si un asset manque, génère-le procéduralement (pygame.draw, bruit, palettes) ou synthétise le son (numpy/array) plutôt que de laisser un trou — et dis-moi lesquels mériteraient un vrai asset.

---

## 🚀 ROADMAP DES FEATURES

### PHASE 0 — Fondations solides
- Refactor propre : **machine à états** de scènes (Menu, Jeu, Pause, Inventaire, GameOver, Victoire, Cinématique) au lieu de conditions éparpillées.
- **Delta time** partout (mouvement, timers, animations) → jeu indépendant du framerate. Remplacer `time.time()` dans la logique par une horloge de jeu (pausable, testable).
- **Système d'événements** (bus) pour découpler gameplay / son / UI / effets.
- **Caméra** fluide qui suit le joueur avec lissage (lerp), légère anticipation dans la direction du mouvement, **screen shake** paramétrable.
- **Sauvegarde/chargement** (JSON) : paramètres, progression, meilleurs temps, déblocages.
- Résolution libre + plein écran + mise à l'échelle pixel-perfect.

### PHASE 1 — Lumière et atmosphère de niveau "wow"
- **Éclairage dynamique** avec ombres portées réelles (raycasting 2D / visibilité polygonale sur les murs) : la lampe projette un cône que les murs bloquent.
- **Lampe vivante** : scintillement quand la pile est faible, coupures aléatoires de plus en plus fréquentes, son `lampe_faible.wav` synchronisé, halo doux autour du joueur.
- **Sources de lumière secondaires** : torches murales, champignons bioluminescents, flash du tir (muzzle flash qui éclaire la zone un instant), lueur des yeux des monstres dans le noir.
- **Post-process** : vignette dynamique (se resserre quand la vie baisse), aberration chromatique et désaturation à faible vie, grain de film, légère distorsion lors des dégâts, **fondu rouge** au coup reçu.
- **Brouillard de guerre** / mémoire : les zones déjà vues restent faiblement visibles (carte mentale), les zones jamais vues sont noires.
- **Particules** : poussière dans le faisceau, étincelles d'impact sur les murs, sang/ectoplasme à la mort des monstres, douilles éjectées, souffle visible.

### PHASE 2 — Gameplay profond et "juicy"
- **Contrôles** : sprint (avec endurance + souffle audible), marche lente silencieuse (accroupi), visée à la souris en option (la lampe suit la souris), **support manette** (pygame.joystick) avec vibrations.
- **Système de bruit** : courir, tirer, casser un mur génèrent du bruit que les monstres entendent → infiltration vs action.
- **Combat** : recul de l'arme, knockback des monstres, hit-stop de 2-3 frames à l'impact, flash blanc sur l'ennemi touché, nombres de dégâts optionnels, dernière balle avec son spécial (`dernier_tir.wav` existe déjà).
- **Inventaire** (grille ou roue rapide) : bandages, piles, munitions, + nouveaux objets :
  - **Marteau** pour briser les **murs destructibles** (prévu dans `Fonctionnalite.txt`, à implémenter avec un vrai visuel de fissures et éclats),
  - **Fusée éclairante** (lumière temporaire qui fait fuir certains monstres),
  - **Craie** pour marquer les murs (aide à la navigation),
  - **Boussole** qui pointe vaguement vers la sortie,
  - **Leurre sonore** (boîte à musique qui attire les monstres ailleurs),
  - **Clés + portes verrouillées**.
- **Ramassage repensé** : jauge circulaire animée autour de l'objet, ramassage interrompu si on bouge ou si on est frappé (tension !).
- **Progression** : plusieurs niveaux de plus en plus grands et sombres, un **hub** entre les niveaux, upgrades permanents (capacité de pile, chargeur, vitesse de recharge) — façon roguelite.

### PHASE 3 — IA des monstres digne d'un vrai jeu d'horreur
- Vrai **pathfinding A\*** sur la grille du labyrinthe (cache + recalcul à intervalle, pas à chaque frame).
- **Machine à états par monstre** : Errance → Suspicion (entend un bruit, va enquêter) → Traque → Attaque → Fuite/Perte de trace → Retour à l'errance.
- **Comportements distincts par type** :
  - **Fantôme** : traverse parfois les murs, n'avance QUE quand il n'est pas éclairé (l'idée d'origine du `Fonctionnalite.txt` : "se déplacent vers le joueur quand ils ne sont pas dans le faisceau de la lampe") — style "Weeping Angel".
  - **Monstre vert** : chasseur au son, rapide, aveugle à la lumière.
  - **Nouveau : Rôdeur** : suit le joueur à distance, n'attaque que quand la lampe s'éteint.
  - **Nouveau : Boss** de fin de niveau avec patterns, phases et arène.
- **Directeur d'IA** (comme Left 4 Dead / Alien Isolation) : gère le rythme de la tension — pics de stress puis moments de répit, place les monstres hors champ, augmente la pression si le joueur est trop à l'aise, la réduit s'il est à l'agonie.
- Monstres qui **cassent la ligne de vue** pour surprendre, qui se cachent dans les culs-de-sac.

### PHASE 4 — Génération procédurale avancée
- Labyrinthe **biomes** : cave, cryptes, forêt (il y a déjà `foret_pixel.png`, `grass.png`), laboratoire — chacun avec tileset, ambiance sonore, palette de lumière et monstres propres.
- **Autotiling** des murs (bords, coins, variations aléatoires de textures, décals : fissures, sang, mousse).
- **Salles** au milieu des couloirs (salles de trésor, salles piégées, salles sûres avec lumière fixe pour souffler).
- Boucles dans le labyrinthe (pas un arbre parfait) pour permettre la fuite.
- **Placement intelligent** des objets et monstres selon la distance au départ / à la sortie (flow field / BFS) — difficulté et récompenses équilibrées.
- **Pièges** : plaques de pression, sol qui s'effondre, portes qui claquent.
- **Seed affichée et partageable** + mode "défi du jour" (seed basée sur la date).

### PHASE 5 — Audio de niveau AAA
- **Audio spatialisé** : panoramique gauche/droite + atténuation selon la distance ET l'occlusion par les murs (son étouffé derrière un mur).
- **Musique dynamique / adaptative** en couches : exploration calme → tension (monstre proche) → poursuite (`poursuite.wav`) → combat, avec crossfades fluides.
- Battements de cœur liés à la vie ET à la proximité des monstres ; respiration du joueur selon l'endurance.
- Pas différents selon le sol, écho dans les grandes salles.
- Bruits aléatoires (déjà présents) **positionnés dans l'espace** et pilotés par le directeur d'IA.
- Volume par catégorie (Master, Musique, Effets, Ambiance, Voix) dans les paramètres.

### PHASE 6 — UI / UX / Menus premium
- **Menu principal animé** : fond parallaxe, particules, logo qui flicker, musique, transitions en fondu entre écrans.
- **HUD diégétique et minimaliste** : la vie se lit aussi via l'écran (vignette, son), la batterie sur la lampe, les munitions sur l'arme ; HUD qui disparaît quand inutile.
- **Menu pause** complet (reprendre, paramètres, recommencer, quitter) — prévu dans le backlog, à faire.
- **Écrans victoire/défaite** avec stats de la partie : temps, monstres tués, précision, distance parcourue, objets ramassés, seed — et **classement local**.
- **Minimap** qui ne montre que ce que le joueur a exploré (optionnelle selon la difficulté).
- **Sélection de difficulté** (Facile / Normal / Cauchemar / Hardcore permadeath) modifiant vraiment le gameplay.
- **Tutoriel intégré** au premier niveau (pas de mur de texte : on apprend en jouant).
- **Accessibilité** : remap complet clavier/manette, sous-titres des sons importants avec direction ("[Grognement — à gauche]"), mode daltonien, réduction du flash/screen shake, taille de police, option "moins de jumpscares".
- **Localisation** : tous les textes dans un fichier de langue (FR par défaut, EN en plus).

### PHASE 7 — Histoire et rejouabilité
- **Lore minimal mais efficace** : notes/journaux à trouver dans le labyrinthe qui racontent pourquoi on est là, révélées progressivement.
- **Cinématique d'intro** courte (texte + images + son) et **fin(s) multiples**.
- **Succès / trophées** internes (finir sans tirer, finir sans lampe, speedrun...).
- **Modes de jeu** : Histoire, Survie infinie (labyrinthes qui s'enchaînent), Défi du jour, Speedrun avec chrono.
- Mode **New Game+**.

### PHASE 8 — Polish final, perf, livraison
- Passe de **game feel** sur TOUT : easing des animations UI, sons sur chaque interaction, feedback sur chaque action.
- Profiling complet, objectif 60 FPS stables, temps de chargement < 2 s.
- **Écran de chargement** avec astuces.
- Gestion d'erreurs propre (asset manquant → message clair, pas de crash).
- Build exécutable (PyInstaller ; il y a déjà `bin/mon-jeu.exe`) pour Windows et Linux, intégré à la CI si possible.
- Mise à jour du `README.md` (contrôles, modes, captures) et du `CHANGELOG.md` en v4.0.0.

---

## ✅ CRITÈRES DE QUALITÉ (DEFINITION OF DONE)

Une feature n'est **terminée** que si :
- [ ] Elle marche en jeu, est **ressentie** (feedback visuel + sonore), et est cohérente avec l'ambiance horreur.
- [ ] Ses paramètres sont dans `config.py`.
- [ ] La logique est testée en unittest (fonctionne en headless avec les drivers SDL dummy).
- [ ] `make test` passe, `make prettier-check` passe, le jeu se lance avec `make play`.
- [ ] Pas de baisse de FPS mesurable.
- [ ] Le code respecte le MVC et les conventions de nommage françaises du projet.
- [ ] Le CHANGELOG est à jour.

---

## 📣 CE QUE J'ATTENDS DE TOI MAINTENANT

1. Lis tout le projet.
2. Donne-moi : (a) un **audit** (bugs, dette technique, perf), (b) le **plan détaillé de la Phase 0 et 1** avec les fichiers à créer/modifier, (c) les questions bloquantes s'il y en a.
3. Puis **implémente la Phase 0**, montre-moi le résultat, et enchaîne phase par phase.

Fais de ce jeu quelque chose dont on a **vraiment peur** et qu'on a **envie de relancer**. Vise l'excellence sur chaque détail. 🔦👻
