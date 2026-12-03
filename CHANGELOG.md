# Changelog

Toutes les évolutions du jeu, de la plus récente à la plus ancienne.

## v5.3.0 - 2026-12-02

### Ajouté

- Un ultime par classe (touche X), qui se charge en combattant (dégâts infligés, éliminations, et un peu avec le temps) :
  - Survivante, Révélation : voit tous les monstres et marque la clé et la sortie pour toute l'équipe.
  - Boxeur, Rage : double dégâts au corps à corps, encaisse deux fois moins.
  - Coureur, Éclair : bien plus rapide, roulades gratuites et presque sans attente.
  - Darren, Charme de masse : tous les monstres autour de lui passent de son côté.
  - Médecin, Aura de soin : soigne en continu les alliés proches et relève ceux à terre.
  - Pyromane, Pluie de feu : huit explosions sur les monstres alentour.
  - Chasseuse, Tir de barrage : seize flèches perçantes dans toutes les directions.
  - Ombre, Assassinat : surgit derrière le monstre le plus proche, le frappe, et redisparaît.
  - Exorciste, Sanctuaire : une zone sacrée dont les monstres sont chassés et où les alliés guérissent.

### Changé

- Viser est bien plus facile, toujours avec les flèches : la balle part tout de suite dans la direction de la flèche enfoncée (sans attendre que la lampe ait fini de tourner), et elle se cale sur le monstre visé s'il est à moins de 30° de cette direction. La lampe tourne aussi plus vite.

### Corrigé

- Le lieu affiché en haut à gauche est maintenant le bon dans les parties libres (il indiquait toujours « Le labyrinthe »).

## v5.2.0 - 2026-12-02

### Changé

- Tous les sons sont refaits, plus propres : attaques douces et fins en fondu (plus aucun clic), bruits filtrés au lieu de grésillements, une légère réverbération qui donne de l'espace, et des volumes harmonisés. Les cris des monstres, les bruits d'ambiance, les objets, les pouvoirs et la musique (une nappe grave, du vent et des cloches lointaines, qui boucle sans couture) sont tous nouveaux.
- Chaque famille d'armes a son bruit de tir : armes légères, armes lourdes, armes à énergie, armes silencieuses.
- Tout le HUD est refait, dans le style du pack : en haut à gauche le lieu et l'objectif ; en bas à gauche la vie (graduée, avec la traînée des dégâts récents et un clignotement quand elle est basse), le souffle et la pile de la lampe ; au centre une barre d'actions (flash, fusées, leurres, roulade, pouvoir, clé) avec les touches et les recharges ; à droite l'arme en main, sa rareté, ses munitions et le rechargement. Messages, barre du Gardien et tableau des scores ont le même cadre.
- Le jeu démarre plus vite : les sons ne sont plus calculés au lancement.

## v5.1.0 - 2026-12-02

### Changé

- Toutes les textures du jeu sont refaites, dans un même style pixel art (le pack « Lanterne ») : le personnage (un explorateur encapuchonné, lanterne à la main, teinté selon sa classe), le fantôme, le monstre vert, la tombe, les objets, la balle, la barre de vie, tous les boutons (des plaques de bois cerclées de fer) et le décor du menu (la porte du labyrinthe sous la pleine lune). Tous les monstres ont désormais un contour sombre, comme le reste du pack.

### Ajouté

- Chaque lieu a ses propres sols et murs : dalles et pierres taillées (labyrinthe), roche (grotte), terre et haies (forêt), glace et blocs gelés (glacier), basalte veiné de lave (volcan), racines (marais), pavés et pierres tombales (cimetière), briques (ville), sable et marbre (colisée, arène), étais de bois (mine), carrelage et panneaux de métal (laboratoire). 72 textures en tout.
- Les textures sont générées par `outils/generer_textures.py` (on peut retoucher le style et relancer) ; `packTextures = ""` dans la configuration remet les images d'origine.

## v5.0.0 - 2026-12-02

### Ajouté

- Le PvP : « Chacun pour soi » et « 2 contre 2 » (choisis par l'hôte avec M dans le salon). Premier à 5 éliminations (7 en équipe), réapparition au bout de 3 secondes loin des adversaires, protégé un court instant. Pas de monstres, beaucoup d'armes, et une nouvelle arme tombe toutes les 15 secondes. Tableau des scores en haut de l'écran.
- Les pseudos en multijoueur : tapez le vôtre sur l'écran Multijoueur. Il s'affiche au-dessus de votre personnage et dans les messages (« Leo a relevé Alexis ! »).
- 21 nouvelles armes, de la commune à la légendaire (les plus folles sont les plus rares, et elles brillent au sol de la couleur de leur rareté) : pistolets jumeaux, fusil de chasse, carabine, fronde, clouteuse à ricochets, pistolet à glace, lance-grenades, fusil à ricochets, arc électrique qui saute de monstre en monstre, sarbacane empoisonnée, boomerang qui revient dans la main, pistolet soigneur (soigne les coéquipiers touchés), fusil vampire, lance-roquettes, minigun, canon électromagnétique, fusil à fragmentation, essaim de lucioles à tête chercheuse, générateur de trou noir, foudroyeur, canon à confettis.
- 11 nouvelles cartes pour les parties libres (haut / bas dans l'écran de préparation), chacune avec sa mécanique : la grotte (éboulements : écartez-vous des ombres qui grandissent), la forêt morte (les pas s'entendent de loin), le glacier (on glisse sur la glace), le volcan (la lave brûle, sauf en roulant par-dessus), le marais (la boue ralentit, la brume ne se lève jamais), le cimetière (des tombes s'ouvrent), la ville en ruines (lampadaires et immeubles éventrés), le colisée (trois vagues de monstres avant que la clé tombe), la mine (le gaz explose au moindre tir), le laboratoire (des salles reliées par des téléporteurs) et l'arène des duels, faite pour le PvP.
- 4 nouvelles classes : le Pyromane (Nova : une vague de feu), la Chasseuse (Marque : double dégâts pendant 8 s), l'Ombre (Disparition : invisible aux monstres pendant 6 s, jusqu'à ce qu'elle attaque) et l'Exorciste (Lumière sacrée : aveugle les monstres, brûle les spectres, soigne l'équipe).

### Équilibrage

- Les hitboxes suivent enfin les dessins : les tirs touchent ce qu'on voit (le feu follet n'est plus touchable à côté de lui, le Gardien et les araignées ne sont plus plus petits que leur image).

## v4.2.0 - 2026-12-02

Un grand équilibrage : le jeu doit rester tendu sans devenir injuste, à toutes les difficultés.

### Ajouté

- Le labyrinthe « respire » : il observe la tension de la partie. Submergés (beaucoup de dégâts, des monstres aux trousses), les joueurs ont droit à un répit : plus de phénomène, plus de naissance de rats, des monstres un peu plus lents. Trop calme depuis trop longtemps ? Un hurlement lointain... quelque chose vous a flairé.
- Ne plus avoir de munitions, ou être presque mort sans rien à ramasser, n'est plus une impasse : un objet « tombe » non loin (4 fois par partie en facile, 2 en normal, 1 en difficile).
- La série d'adrénaline : enchaîner les éliminations soigne un peu et redonne de l'endurance (« Adrénaline ! », « Série x3 ! »).

### Équilibrage

- La difficulté change enfin les monstres : en facile ils ont moins de vie et frappent bien moins fort, en difficile ils sont plus coriaces.
- Le Gardien s'adapte au nombre de joueurs (bien plus fragile seul, bien plus coriace à quatre), et son chapitre contient plus de munitions.
- Bandage : soigne 30 au lieu de 15.
- Boxeur : coups de poing à 42 au lieu de 55 (il restait de loin la classe la plus forte).
- Darren : son baratin se recharge en 22 s au lieu de 16.
- Survivante : l'Instinct dure 8 s au lieu de 6, et se recharge en 20 s au lieu de 25.
- Roulade : coûte 28 d'endurance au lieu de 22, et l'invulnérabilité est un peu plus courte.

## v4.1.0 - 2026-12-02

Le combat et l'exploration gagnent en sensations, et le jeu à plusieurs devient plus facile à coordonner.

### Ajouté

- La roulade (Espace) : une esquive rapide qui coûte de l'endurance. Au début du roulé, les coups passent à travers ; esquiver au dernier moment ralentit le temps quand on joue seul. Le Coureur roule plus loin.
- Le labyrinthe garde des traces : le sang des monstres (chacun sa couleur : vert, jaune, bleu fantôme...), les impacts de balles, le sol brûlé par le lance-flammes. Marcher dans le sang laisse des empreintes.
- Les dégâts infligés s'affichent au-dessus des monstres.
- La carte (maintenir M) : un parchemin où seuls les couloirs déjà vus apparaissent, avec l'équipe, la clé et la sortie si on les a repérées. Le jeu continue pendant qu'on la lit.
- Le signal d'équipe (V) : marque l'endroit visé par la lampe, avec un son et une flèche au bord de l'écran. Visé sur un monstre ou un objet, il le nomme (« Goule ! », « Arbalète »)... sauf la Mimique, qui se fait passer pour un objet.
- En multijoueur, un indicateur de connexion en haut à droite (ping, et une alerte quand l'autre ordinateur ne répond plus).

## v4.0.1 - 2026-12-02

### Corrigé

- En multijoueur, le jeu de l'hôte ne se fige plus quand le wifi rame (partage de connexion du téléphone par exemple) : les envois partent en arrière-plan et les états du monde en retard sont remplacés par le plus récent au lieu de s'empiler.
- Une connexion coupée (wifi perdu, jeu bloqué) est maintenant détectée au bout de 8 secondes : retour au salon avec un message clair, au lieu d'une partie figée sans fin.

## v4.0.0 - 2026-12-01

La plus grosse mise à jour du jeu : une histoire en cinq chapitres, des classes, des armes, un labyrinthe qui vit et des mystères à percer au fil des parties.

### Ajouté

- Un écran de préparation, avant chaque partie, pour choisir sa classe et le chapitre (ou une partie libre).
- Cinq classes, chacune avec sa couleur, ses statistiques, son arme de départ et un pouvoir (touche A) :
  - La Survivante, équilibrée, avec l'Instinct qui révèle les yeux de tous les monstres.
  - Le Boxeur, qui encaisse tout et se bat aux poings, avec un Uppercut qui assomme et projette tout autour de lui.
  - Le Coureur, rapide et très endurant mais fragile, avec un Second souffle : un sprint silencieux et sans fatigue.
  - Darren, qui drague tout ce qui bouge : son Baratin charme un monstre qui se bat pour lui pendant 10 secondes, avec une réplique à chaque fois.
  - La Médecin, qui relève ses alliés deux fois plus vite, avec une Trousse qui soigne l'équipe et relève instantanément un allié à terre.
- Sept armes : poings, revolver, taser qui étourdit, fusil à pompe, mitraillette automatique, arbalète silencieuse qui transperce et lance-flammes qui brûle. On les trouve dans le labyrinthe et on en change avec Tab.
- Une histoire en cinq chapitres (Caves, Égouts, Crypte, Forge, Cœur), chacun avec ses couleurs, ses torches, ses monstres et son récit. Réussir un chapitre débloque le suivant.
- Le Gardien, boss du dernier chapitre : il charge, frappe le sol, appelle ses araignées et garde la clé jusqu'à sa mort.
- Le labyrinthe vit : les rats fuient seuls mais attaquent en bande et se reproduisent, les goules mangent les cadavres et chassent les autres monstres sans s'en prendre aux joueurs (sauf si on les attaque ou qu'elles meurent de faim), et les araignées dévorent les rats.
- Des mystères à percer en plusieurs parties : des pages de journal cachées (une par partie) et une silhouette encapuchonnée qui laisse une rune quand on l'éclaire assez longtemps. Toutes les runes réunies changent la fin de l'histoire.
- Un Journal, dans le menu principal, avec les pages et les runes trouvées.
- En multijoueur, un joueur à terre peut être relevé par un allié qui reste près de lui, avant de se vider de son sang.
- En multijoueur, chacun choisit sa classe dans le salon, l'hôte choisit le chapitre et peut activer le tir allié : les balles et les coups blessent aussi les coéquipiers.

### Modifié

- Les munitions ramassées remplissent toutes les armes que l'on porte.
- Les objets spéciaux (armes, pages, runes) se ramassent presque instantanément.
- Le jeu est plus fluide quand il y a beaucoup de monstres.
- Les joueurs doivent avoir la version 4.0.0 pour jouer ensemble.

## v3.5.0 - 2026-12-01

Le labyrinthe devient imprévisible : trois nouveaux monstres et des phénomènes étranges qui bouleversent la partie.

### Ajouté

- La Mimique se fait passer pour un objet à ramasser et se jette sur qui s'en approche. Un tir ou un flash la démasque, et elle reprend sa forme d'objet si elle perd sa proie.
- Le Fouisseur nage sous terre, à travers les murs. On voit seulement la terre remuer : quand le sol se fissure, il faut s'écarter avant qu'il surgisse. Il ne craint les balles qu'une fois sorti, puis il replonge.
- Le Feu follet est une lueur bleue qu'on aperçoit de loin. Il flotte à travers les murs, attiré par les lampes allumées, et vole une partie de leur pile. Les balles le traversent : seul un flash le dissipe, et rend la lumière volée.
- De temps en temps, un phénomène frappe tout le labyrinthe, annoncé en haut de l'écran avec le temps qui reste :
  - Panne générale : toutes les lampes s'éteignent quelques secondes.
  - Lune de sang : tout devient rouge et les monstres sont plus rapides.
  - Vertige : l'image tangue et les commandes de déplacement sont inversées.
  - Brume : la portée des lampes est réduite de moitié.
  - Séisme : l'écran tremble et des murs s'effondrent, ouvrant de nouveaux passages.
  - Éclosion : un nid d'araignées éclot non loin.
  - Aubaine : des objets utiles apparaissent dans les environs.
- Les nouveaux monstres et les phénomènes ont leurs propres sons.
- En mode test, la touche P déclenche le phénomène suivant.

### Modifié

- En multijoueur, les phénomènes, les murs effondrés et les araignées écloses sont les mêmes pour tous les joueurs. Les joueurs doivent avoir la version 3.5.0 pour jouer ensemble.

## v3.4.0 - 2026-12-01

On ne survit plus seul : le labyrinthe se joue à plusieurs, en réseau local.

### Ajouté

- Un mode multijoueur en coopération, jusqu'à 4 joueurs sur le même réseau (Wi-Fi ou partage de connexion d'un téléphone).
- Dans le menu Multijoueur, l'hôte affiche l'adresse à donner aux autres, voit qui est connecté, puis lance la partie.
- Pour rejoindre, il suffit de taper l'adresse de l'hôte. Elle est mémorisée pour la fois suivante.
- Chaque joueur a sa lampe d'une couleur différente et son numéro au-dessus de la tête. Une flèche au bord de l'écran montre les coéquipiers éloignés.
- Les monstres s'en prennent au joueur le plus proche, et la lampe de chacun fige les fantômes.
- La clé est commune à toute l'équipe : dès qu'un joueur la trouve, la sortie s'ouvre pour tous.
- Un joueur à terre ne bouge plus, et la partie n'est perdue que quand toute l'équipe est tombée.
- Après une victoire ou une défaite, « Rejouer » relance une partie avec les mêmes joueurs.
- Un joueur qui n'a pas la même version du jeu que l'hôte est prévenu au lieu de rejoindre une partie incompatible.
- Le jeu est disponible en exécutable pour Windows et Linux, fabriqué automatiquement : plus besoin d'installer Python pour jouer.

### Modifié

- En multijoueur, le menu Échap ne met pas le jeu en pause : le monde continue.
- Seuls les coups et les tirs de son propre personnage secouent l'écran et le brouillent.
- On n'entend que ses propres clics à vide et rechargements, pas ceux des autres joueurs.

## v3.3.0 - 2026-11-30

Le labyrinthe se peuple : de nouveaux monstres aux comportements très différents, des pouvoirs pour leur survivre, et une clé à trouver avant de pouvoir fuir.

### Ajouté

- La sortie est scellée : il faut d'abord trouver la clé, cachée loin du départ et de la sortie. Le puits de sortie est rouge tant qu'il est scellé, puis vert.
- Le Rôdeur suit le personnage dans le noir, recule dès qu'on l'éclaire et charge quand la lampe s'éteint.
- Le Hurleur crie quand on l'éclaire, après avoir tremblé un instant, et tout le labyrinthe accourt.
- Les araignées chassent en meute, vite, mais meurent d'une balle et fuient la lumière des fusées.
- Les monstres errent dans le labyrinthe, suivent les couloirs et viennent voir d'où vient un bruit.
- Courir (Maj gauche) et tirer font du bruit, une onde montre jusqu'où on est entendu. Marcher discrètement (Ctrl gauche) est lent mais silencieux.
- La course épuise l'endurance : à bout de souffle, il faut récupérer avant de recourir.
- Le flash (F) surcharge la lampe : il éblouit les monstres en vue, brûle les fantômes et interrompt le cri du Hurleur, au prix d'un peu de pile.
- La fusée éclairante (G) se lance et éclaire en rouge pendant quelques secondes, et les fantômes s'y figent.
- Le leurre (C) est une boîte à musique qui attire les monstres ailleurs.
- Des fusées et des leurres sont à ramasser dans le labyrinthe.
- Un conseil s'affiche la première fois qu'on croise chaque monstre.
- Le labyrinthe a des boucles : on peut semer un monstre au lieu de finir coincé.
- Les nouveaux sons (flash, fusée, cri, clé, sortie scellée, souffle des monstres) sont générés par le jeu.
- L'écran Commandes affiche toutes les nouvelles touches, qui peuvent être changées.

### Modifié

- Les labyrinthes sont plus grands.
- Le monstre vert est plus rapide.

## v3.2.0 - 2026-11-30

Le labyrinthe devient un vrai cauchemar : la lumière est réelle, les ombres aussi, et les fantômes n'avancent que quand on ne les regarde pas.

### Ajouté

- La lampe projette de vraies ombres : les murs arrêtent sa lumière, qui éclaire seulement le bord des murs.
- La lampe vit : elle frémit, scintille quand la pile faiblit et se coupe par moments, de plus en plus souvent.
- Les fantômes se figent dans le faisceau de la lampe et n'avancent que dans le noir, y compris quand la lampe se coupe.
- Les yeux des monstres brillent dans l'obscurité, et clignent de temps en temps.
- Des torches vacillantes, des champignons lumineux et une sortie qui pulse en vert éclairent le labyrinthe.
- Les zones déjà explorées restent faiblement visibles, les autres sont totalement noires.
- Chaque tir illumine les alentours, éjecte une douille et projette des étincelles. Les balles brillent et font des étincelles sur les murs.
- Un monstre touché recule et devient blanc un instant, et le jeu marque un très court arrêt.
- Les monstres tués éclatent et laissent une tache au sol.
- De la poussière flotte dans le faisceau de la lampe.
- Le sol porte des fissures, du sang séché et de la mousse, et les murs ont du relief.
- Quand le personnage est blessé, l'image perd ses couleurs, se dédouble et les bords de l'écran se resserrent et battent en rouge au rythme du cœur.
- Un grain de pellicule recouvre l'image.
- Les munitions sont affichées dans un barillet en bas à gauche, avec la réserve et la progression du rechargement.
- Le ramassage d'un objet s'affiche avec une jauge circulaire.
- Les menus sont plongés dans le noir et la souris les éclaire comme une lampe, avec de la brume et un titre qui grésille.
- Les difficultés ont un nom : Facile, Normal et Cauchemar.

### Modifié

- La caméra est plus éloignée : on voit davantage du labyrinthe.
- La barre de vie passe du vert au rouge quand la vie baisse.

### Corrigé

- La sortie n'a plus l'apparence du personnage.
- Le jeu ne ralentit plus quand le personnage est gravement blessé.
- Le jeu ne saccade plus au moment où le personnage prend un coup ou quand la lampe scintille.

## v3.1.0 - 2026-11-30

Le jeu est plus fluide, plus vivant à l'écran et se souvient de vos réglages.

### Ajouté

- La caméra suit le personnage en douceur et regarde un peu devant lui quand il avance.
- L'écran tremble quand le personnage est blessé, et légèrement à chaque tir.
- Un voile rouge apparaît puis s'efface quand le personnage est blessé.
- Les écrans s'enchaînent avec un court fondu au noir.
- Le menu pause s'affiche par-dessus la partie, qui reste visible en arrière-plan.
- Les écrans de victoire et de défaite affichent le temps de la partie, le record, les monstres tués, la précision des tirs, les objets ramassés et la graine du labyrinthe.
- Le meilleur temps de chaque difficulté est enregistré.
- Les volumes, les touches, la difficulté choisie, la taille de la fenêtre et le plein écran sont conservés d'une partie à l'autre.
- La touche F11 bascule en plein écran, depuis n'importe quel écran.

### Modifié

- Le personnage se déplace avec Z, Q, S et D.
- La lampe se dirige avec les flèches, sans la souris : deux flèches ensemble la pointent en diagonale, elle tourne en douceur et garde sa direction quand on relâche.
- Les touches de la lampe se changent dans les paramètres, comme les autres. Les touches changées dans une version précédente du jeu reviennent aux nouvelles touches par défaut.
- Le jeu va aussi vite quel que soit le nombre d'images par seconde : déplacements, animations, rechargement et attaques des monstres dépendent du temps écoulé.
- La pause fige vraiment la partie : le rechargement, les attaques des monstres et les sons s'arrêtent et reprennent là où ils en étaient.
- Le rechargement ne recommence plus si on appuie de nouveau sur R, et ne se lance plus quand le barillet est plein.
- Les textures du labyrinthe restent nettes quelle que soit la taille de la fenêtre.
- Le jeu est beaucoup plus fluide, surtout dans les grands labyrinthes.

### Corrigé

- La victoire est détectée dès que le personnage atteint la sortie, même sans toucher au clavier ni à la souris.
- Le personnage n'avance plus plus vite en diagonale.
- Les monstres ne restent plus bloqués quand ils longent un mur en diagonale.
- Une même balle ne peut plus toucher un monstre déjà mort.
- L'écran ne clignote plus en rouge vif quand le personnage est blessé.
- Le jeu ne plante plus quand il n'y a pas de carte son ou qu'un fichier son manque.

## v3.0.0 - 2026-11-24

Le jeu devient un vrai défi : il faut survivre aux monstres, dans le noir, avec des ressources limitées.

### Ajouté

- Des monstres animés, fantômes et monstres verts, apparaissent dans le labyrinthe.
- Les monstres poursuivent le personnage quand ils le voient de près et le blessent à son contact.
- Les projectiles blessent les monstres, qui meurent après plusieurs tirs.
- Les munitions sont limitées : il faut recharger avec la touche R, ce qui prend deux secondes.
- Le labyrinthe est plongé dans le noir et le personnage s'éclaire avec une lampe.
- La lampe faiblit avec le temps, et sa portée diminue quand le personnage est blessé.
- Des objets sont à ramasser en restant dessus cinq secondes : les bandages soignent, les piles rechargent la lampe et les munitions remplissent la réserve.
- Le volume de la musique et des sons se règle dans les paramètres.
- Les touches du jeu peuvent être changées dans les paramètres.
- Un mode de test, activé avec Alt + D, aide à vérifier le fonctionnement du jeu.

### Modifié

- La barre de vie a un nouveau visuel et s'adapte à la taille de la fenêtre.
- Le jeu est plus fluide.

### Corrigé

- Les projectiles ne traversent plus les murs.

### Limites connues

- Le nombre de munitions restantes n'est pas affiché à l'écran.
- Les objets n'ont pas encore d'image définitive.
- Le bouton Gameplay des paramètres ne fait encore rien.
- Il faut relancer le jeu pour commencer une nouvelle partie.

## v2.0.0 - 2026-11-05

Le jeu devient jouable : on explore un labyrinthe différent à chaque partie pour atteindre la sortie.

### Ajouté

- Un nouveau labyrinthe est créé à chaque partie, avec un départ et une arrivée.
- Le personnage ne peut plus traverser les murs.
- Atteindre l'arrivée termine la partie et affiche un écran de fin.
- Le personnage peut se déplacer dans 8 directions, en diagonale comprise.
- Le personnage est animé quand il marche.
- La caméra suit le personnage.
- Le personnage peut tirer des projectiles avec la touche E, dans la direction où il regarde.
- Une barre de vie est affichée à l'écran. Quand elle tombe à zéro, la partie se termine.
- La touche K retire de la vie pour tester cette barre, en attendant l'arrivée des ennemis.

### Limites connues

- Il n'y a pas encore d'ennemis : les projectiles ne touchent rien et traversent les murs.

## v1.2.0 - 2026-10-24

Le personnage arrive dans le jeu.

### Ajouté

- Le personnage apparaît dans le jeu et se déplace avec les flèches du clavier.
- Le jeu se lance plus simplement, avec une seule commande.

### Corrigé

- Le jeu trouve ses images et ses sons sur n'importe quel ordinateur.

### Limites connues

- Le labyrinthe est toujours le même et le personnage peut traverser les murs.

## v1.0.0 - 2026-10-22

Première version avec une fenêtre de jeu.

### Ajouté

- Un menu d'accueil pour jouer, ouvrir les paramètres ou quitter.
- Un écran de paramètres.
- Une musique d'ambiance et un son au clic sur les boutons.
- Un labyrinthe affiché à l'écran.
- La touche Échap pour revenir au menu.
- Une fenêtre redimensionnable.

### Limites connues

- Le personnage n'est pas encore présent dans le jeu.

## v0.0.0 - 2026-09-21

Préparation du projet, sans jeu à lancer pour l'instant.

### Ajouté

- La liste des fonctionnalités prévues pour le jeu.
- L'organisation du projet et de ses dossiers.
