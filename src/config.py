import math
import os
import sys

import pygame

debug = False
combinaisonToucheDebug = [pygame.K_LALT, pygame.K_d]
toucheValiderDebug = 0

# region CHEMIN
if getattr(sys, "frozen", False):
    # Jeu empaqueté en exécutable (PyInstaller) : les images et les sons sont décompressés dans sys._MEIPASS
    assets_path = os.path.join(sys._MEIPASS, "assets")
else:
    assets_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets")
# Pack de textures : "pack" (le style Lanterne, généré par outils/generer_textures.py) ou "" pour les images d'origine
packTextures = "pack"
images_path = os.path.join(assets_path, "images")
if packTextures and os.path.isdir(os.path.join(images_path, packTextures)):
    images_path = os.path.join(images_path, packTextures)
maze_path = os.path.join(images_path, "maze")

# Textures du labyrinthe
floor_path = os.path.join(maze_path, "floor.png")
brown_wall_path = os.path.join(maze_path, "brown-wall.png")
grey_wall_path = os.path.join(maze_path, "grey-wall.png")
grass_grey_block_path = os.path.join(maze_path, "grass-grey-block.png")
glass_block_path = os.path.join(maze_path, "glass-block.png")
#images des Items
items_path = os.path.join(images_path, "items")
bandage_img_path = os.path.join(items_path, "bandage_game_sprite.png")
torche_img_path = os.path.join(items_path, "torche_game_sprite.png")
munition_img_path = os.path.join(items_path, "munition_game_sprite.png")


boutons_path = os.path.join(images_path, "Bouton")
sounds_path = os.path.join(assets_path, "sounds")
# endregion

# region BARRE DE VIE
barre_vie_path = os.path.join(images_path, "Barre_de_vie")
barre_vie_images = os.path.join(barre_vie_path, "Barre_de_vie_creuse.png")
barreVieLargeurRel = 0.28
barreVieMargeRel = (0.02, 0.03)
# endregion

# region SAUVEGARDE
def __dossierSauvegarde() -> str:
    # Windows : %APPDATA%, Linux : $XDG_DATA_HOME ou ~/.local/share
    racine = os.environ.get("APPDATA") or os.environ.get("XDG_DATA_HOME") or os.path.join(
        os.path.expanduser("~"), ".local", "share")
    return os.path.join(racine, "ACL-Labyrinthe")


cheminSauvegarde = os.path.join(__dossierSauvegarde(), "sauvegarde.json")
# endregion

# region IMAGES
fantome_img1_path = os.path.join(images_path, "monsters", "fantome", "monstre f 1.png")
fantome_img2_path = os.path.join(images_path, "monsters", "fantome", "monstre f 2.png")
fantome_img3_path = os.path.join(images_path, "monsters", "fantome", "monstre f 3.png")

monstre_vert_img1_path = os.path.join(images_path, "monsters", "monstre vert", "monstre vert 1.png")
monstre_vert_img2_path = os.path.join(images_path, "monsters", "monstre vert", "monstre vert 2.png")
monstre_vert_img3_path = os.path.join(images_path, "monsters", "monstre vert", "monstre vert 3.png")

ennemi_img_path = os.path.join(images_path, "character", "test_img.png")
ennemi_imgMort_path = os.path.join(images_path, "character", "test_img_mort.png")
# Images du personnage — direction bas
player_bas_path = os.path.join(images_path, "Playercharacter", "persodevant.png")
player_bas_marche1_path = os.path.join(images_path, "Playercharacter", "persodevantavance1.png")
player_bas_marche2_path = os.path.join(images_path, "Playercharacter", "persodevantavance2.png")

player_droite_path = os.path.join(images_path, "Playercharacter", "persodroite.png")
player_droite_marche1_path = os.path.join(images_path, "Playercharacter", "persodroiteavance1.png")
player_droite_marche2_path = os.path.join(images_path, "Playercharacter", "persodroiteavance2.png")

bulette_img_path = os.path.join(images_path, "bulette.png")
player_img_path = os.path.join(images_path, "character", "test_img.png")
fond_menu_path = os.path.join(boutons_path, "foret_pixel.png")
bouton_jouer_path = os.path.join(boutons_path, "JOUER_1.png")
bouton_quitter_path = os.path.join(boutons_path, "QUITTER_1.png")
bouton_parametre_path = os.path.join(boutons_path, "PARAMETRE_1.png")
bouton_audio_path = os.path.join(boutons_path, "AUDIO_2.png")
bouton_commande_path = os.path.join(boutons_path, "COMMANDE_2.png")
bouton_gameplay_path = os.path.join(boutons_path, "GAMEPLAY_2.png")
bouton_rejouer_path = os.path.join(boutons_path, "REJOUER.png")
bouton_menu_path = os.path.join(boutons_path, "MENU.png")
bouton_plus_path = os.path.join(boutons_path, "PLUS_petit.png")
bouton_moins_path = os.path.join(boutons_path, "MOINS_petit.png")
bouton_defaite_path = os.path.join(boutons_path, "DEFAITE.png")
bouton_victoire_path = os.path.join(boutons_path, "VICTOIRE.png")
bouton_retour_path = os.path.join(boutons_path, "retour.png")
# endregion

# region SONS
musique_fond_path = os.path.join(sounds_path, "ambiance.ogg")
sons_jeu_path = os.path.join(sounds_path, "jeu")
son_clic_path = os.path.join(sounds_path, "clic_2.wav")
# Pack de sons : "pack" (synthétisé par outils/generer_sons.py) ou "" pour les sons d'origine
packSons = "pack"
if packSons and os.path.isdir(os.path.join(sounds_path, packSons, "jeu")):
    musique_fond_path = os.path.join(sounds_path, packSons, "ambiance.wav")
    sons_jeu_path = os.path.join(sounds_path, packSons, "jeu")
    son_clic_path = os.path.join(sounds_path, packSons, "clic.wav")
# Famille de bruit de tir de chaque arme (les autres font le bruit du revolver)
famillesTir = {"leger": ("mitraillette", "minigun", "pistoletDouble", "clouteuse", "carabine", "eclat"),
               "lourd": ("fusilPompe", "fusilChasse", "lanceGrenades", "lanceRoquettes", "fusilFragmentation", "canonConfettis", "trouNoir", "fusilRebond", "fusilVampire"),
               "energie": ("arcElectrique", "foudroyeur", "railgun", "pistoletGlace", "pistoletSoin", "essaim"),
               "souffle": ("fronde", "sarbacane", "boomerang")}

volumeFond = 0.5
volumeClic = 1
distanceSon = 3  # distance (en cases) à laquelle on entend les monstres et la sortie
volumeBruits = 0.35  # volume des bruits d'ambiance par rapport aux sons du jeu
tempsEntreBruits = 8  # temps moyen (en secondes) entre deux bruits effrayants
# endregion

# region TOUCHES
# Déplacement en ZQSD, lampe aux flèches (codes pygame selon la disposition du clavier : Z = touche "z")
touches = {
    "Haut": pygame.K_z,
    "Bas": pygame.K_s,
    "Gauche": pygame.K_q,
    "Droite": pygame.K_d,
    "Tirer": pygame.K_e,
    "Recharger": pygame.K_r,
    "Courir": pygame.K_LSHIFT,
    "Discretion": pygame.K_LCTRL,
    "Flash": pygame.K_f,
    "Fusee": pygame.K_g,
    "Leurre": pygame.K_c,
    "Pouvoir": pygame.K_a,
    "Arme suivante": pygame.K_TAB,
    "Signaler": pygame.K_v,
    "Carte": pygame.K_m,
    "Roulade": pygame.K_SPACE,
    "Ultime": pygame.K_x,
    "Lampe haut": pygame.K_UP,
    "Lampe bas": pygame.K_DOWN,
    "Lampe gauche": pygame.K_LEFT,
    "Lampe droite": pygame.K_RIGHT,
}
nomsActions = {"Discretion": "Discrétion", "Fusee": "Fusée", "Arme suivante": "Arme", "Signaler": "Signal"}  # noms affichés (accents)
nombreTouchesParColonne = 6  # (22 touches : 4 colonnes)  # écran Commandes : les touches sont réparties en colonnes
vitesseRotationLampe = 900  # vitesse à laquelle la lampe tourne vers la direction visée (degrés par seconde)
# endregion


# region CONSTANTE
# region FENÊTRE
screenSize = (1080, 720)  # taille de référence du rendu
tailleFenetre = screenSize  # taille de la fenêtre (hors plein écran), mémorisée dans la sauvegarde
tailleFenetreMin = 320
pleinEcran = False
toucheBasculerPleinEcran = pygame.K_F11
imageParSeconde = 60
dtMax = 0.05  # temps de jeu maximal simulé en une image (évite de traverser les murs après un gel)
dureeFonduScene = 0.25  # fondu au noir entre deux écrans (secondes)
opaciteVoilePause = 170  # assombrissement de la partie derrière le menu pause
taillePixelTexture = 32  # taille des textures du labyrinthe : les cases en sont un multiple (pixel-perfect)

# endregion


# region CAMERA
lissageCamera = 8  # plus c'est grand, plus la caméra rattrape vite le joueur
anticipationCamera = 0.35  # avance de la caméra (en cases) dans le sens du mouvement
amplitudeSecousse = 0.15  # décalage maximal (en cases) d'une secousse
attenuationSecousse = 1.5  # vitesse de retour au calme (trauma par seconde)
intensiteSecousse = 1.0  # réglage joueur (0 : aucune secousse), mémorisé dans la sauvegarde
secousseDegats = 0.6
secousseTir = 0.15
opaciteFonduRouge = 150  # voile rouge quand le joueur est blessé
dureeFonduRouge = 0.4
# endregion

# region PLAYER
vitesseJoueur = 2
vieJoueur = 100
# Hitboxes : environ 65 % de la largeur et 55 % de la hauteur visibles des monstres (les tirs touchent ce qu'on voit),
# un peu moins pour le joueur (confort dans les couloirs)
tailleCollisionJoueur = (0.16, 0.18)
tailleCollisionFin = (0.2, 0.2)
largeurLampe = math.pi * 3 / 4
dureeImageJoueur = 0.15  # durée d'une image de l'animation de marche (secondes)
# endregion

# region Fantom
vitesseFantome = 1
vieFantome = 100
tailleCollisionFantome = (0.18, 0.21)
degatFantome = 30
tempsEntreDeuxAttaqueFantome = 1
distanceVueFantome = 4  # ils ne bougent que hors de la lumière de la lampe
# endregion

# region Monstre vert
vitesseMonstreVert = 0.75
vieMonstreVert = 200
tailleCollisionMonstreVert = (0.18, 0.19)
degatMonstreVert = 40
tempsEntreDeuxAttaqueMonstreVert = 2
distanceVueMonstreVert = 3
# endregion

dureeImageEnnemi = 0.2  # durée d'une image de l'animation des monstres (secondes)

# endregion

# region BULLET
vitesseBullet = 5
barrilet_capacity = 6
nombreMaxBalles = 18
temps_de_recharge = 2  # en secondes
bullet_damage = 25
tailleCollisionBullet = (0.05, 0.05)
# endregion


# region ITEMS

tempsRamassageItem = 5  # en seconde
soinBandage = 30
tailleCollisionItem = (0.3, 0.3)

nombreBandageDifficulte = [1, 3, 3]
nombrePileDifficulte = [1, 2, 2]
nombreMunitionDifficulte = [2, 3, 2]

opaciteMax = 244
tempsReductionOpacite = 10
montantReductionOpacite = 10
montantAugmentationOpacite = 100

nombreBallesAjouterItem = 6


# region RENDU
tailleCaseRendu = (300, 300)
tailleCharacter = (64, 64)
tailleBullet = (100, 100)
zoomBullet = 3  # agrandissement de l'image des balles

# region OMBRE

amplitudeOcsilations = 5
vitesseOcsilation = 3
# endregion
# endregion

# region MAZE
tailleLabyrintheDifficulte = [(11, 11), (13, 13), (17, 17)]
nomsDifficulte = ["Facile", "Normal", "Cauchemar"]
nombreObstacle = 0
nombreApparitionEnemiDifficulte = [3, 5, 10]

# Case
caseVide = 0
caseMur = -1
caseDebut = -2
caseFin = -3
caseObstacle = -4
caseApparitionEnnemi = -5
# endregion

# region ATMOSPHERE (phase 1 : lumière, décor, effets)
# Affichage : taille d'une case à l'écran pour une fenêtre de référence (multiple de 32 : pixel-perfect)
tailleCaseAffichage = 192
zoomPersonnage = 1.9  # taille des personnages et monstres par rapport aux objets

# Lampe
porteeLampeMax = 3.4  # en cases, à pleine vie
exposantLampe = 0.75  # décroissance de la lumière de la lampe (petit : porte loin)
porteeLampeMin = 0.8
nombreRayonsLampe = 150
penetrationLumiereMur = 0.22  # la lumière éclaire le bord des murs (en cases)
couleurLampe = (255, 240, 205)
rayonHaloJoueur = 1.1  # petite lueur autour du joueur (en cases)
couleurHaloJoueur = (95, 85, 75)
seuilLampeFaible = 0.4  # en dessous (charge entre 0 et 1), la lampe scintille et se coupe
frequenceCoupuresMax = 1.2  # coupures par seconde quand la pile est vide
dureeCoupureMin = 0.06
dureeCoupureMax = 0.35
intensiteLampeCoupee = 0.04
amplitudeScintillement = 0.45

# Lumière
echelleLumiere = 0.5  # résolution de la carte de lumière (floute naturellement les ombres)
couleurAmbiante = (5, 5, 9)
couleurMemoire = (26, 26, 38)  # zones déjà explorées, hors de la lumière
couleurSortie = (60, 255, 120)
couleurSortieScellee = (255, 40, 30)
couleurCle = (255, 200, 80)
rayonLumiereSortie = 1.6
couleurTorche = (255, 150, 60)
rayonLumiereTorche = 2.4
couleurChampignon = (40, 170, 200)
rayonLumiereChampignon = 0.75
nombreTorchesDifficulte = [5, 8, 11]
nombreChampignonsDifficulte = [4, 6, 9]
nombreTachesDifficulte = [10, 18, 30]
couleurFlashTir = (255, 200, 120)
rayonFlashTir = 2.4
dureeFlashTir = 0.07
couleurBalle = (255, 170, 80)
rayonLumiereBalle = 0.45
distanceYeux = 5  # distance (en cases) à laquelle on voit briller les yeux des monstres dans le noir
couleurYeuxFantome = (255, 160, 40)  # citrouille éclairée de l'intérieur
couleurYeuxMonstreVert = (190, 240, 255)
# Position des yeux dans l'image du monstre (fractions de la largeur et de la hauteur)
yeuxFantome = [(0.40, 0.38), (0.67, 0.38)]
yeuxMonstreVert = [(0.26, 0.19)]

# Post-traitement
opaciteVignette = 170
opaciteVignetteBlesse = 255
seuilDesaturation = 0.5  # en dessous de cette proportion de vie, l'image perd ses couleurs
desaturationMax = 0.85
dureeAberration = 0.35  # aberration chromatique après un coup (secondes)
decalageAberration = 6  # en pixels
seuilAberrationVie = 0.25  # aberration permanente (légère) en dessous de cette vie
seuilPulsationVie = 0.35  # en dessous, les bords de l'écran battent en rouge
opaciteGrain = 14

# Combat
dureeArretImpact = 0.045  # micro-pause quand une balle touche (secondes)
forceRecul = 2.2  # vitesse donnée au monstre touché (cases par seconde)
amortissementRecul = 9
dureeFlashEnnemi = 0.12

# Particules
maxParticules = 600
poussieresParSeconde = 18
# endregion

# region MENUS
echelleLumiereMenu = 0.25
couleurAmbianteMenu = (14, 14, 22)
nombreBrumesMenu = 7
# endregion


# region GAMEPLAY ETENDU (nouvelles mécaniques)
# Déplacement
multiplicateurCourse = 1.65
multiplicateurDiscretion = 0.5
enduranceMax = 100
consommationCourse = 28  # endurance par seconde de course
recuperationEndurance = 18  # endurance par seconde au repos
delaiRecuperationEndurance = 0.8  # temps avant que l'endurance remonte (secondes)
enduranceMinCourse = 25  # à bout de souffle, il faut récupérer jusque-là avant de recourir

# Bruit : rayon (en cases) auquel les monstres qui écoutent entendent chaque action
bruitMarche = 2.5
bruitCourse = 6
bruitTir = 9
bruitFlash = 5
bruitLeurre = 8
bruitCri = 60  # le cri du Hurleur porte dans tout le labyrinthe
intervalleBruitPas = 0.4
dureeBruit = 0.5  # temps pendant lequel un bruit reste « audible »

# Flash : surcharge de la lampe
porteeFlash = 4.5
coutFlash = 0.22  # part de la pile consommée
rechargeFlash = 9  # secondes entre deux flashs
dureeEtourdissement = 2.6
degatsFlashFantome = 60
dureeFlashEcran = 0.35

# Objets lancés
vitesseLancer = 6
frottementLancer = 3.2
dureeFusee = 15
rayonLumiereFusee = 2.7
couleurFusee = (255, 70, 50)
dureeLeurre = 10
intervalleBruitLeurre = 1.0
fuseesDepart = 1
leurresDepart = 1
nombreFuseeDifficulte = [3, 2, 2]
nombreLeurreDifficulte = [2, 2, 1]

# Clé et sortie scellée
tempsRamassageParType = {"cle": 0.25, "fragment": 0.4, "rune": 0.4, "arme": 0.6}
dureeMessage = 3.5

# Monstres : composition par difficulté (les araignées viennent par nids de plusieurs)
compositionMonstresDifficulte = [
    {"Fantome": 2, "MonstreVert": 1, "Araignee": 1, "Hurleur": 1, "Rodeur": 0, "Mimique": 1, "Fouisseur": 0, "FeuFollet": 1},
    {"Fantome": 2, "MonstreVert": 2, "Araignee": 2, "Hurleur": 1, "Rodeur": 1, "Mimique": 2, "Fouisseur": 1, "FeuFollet": 1},
    {"Fantome": 3, "MonstreVert": 2, "Araignee": 3, "Hurleur": 2, "Rodeur": 1, "Mimique": 3, "Fouisseur": 2, "FeuFollet": 2},
]
araigneesParNid = 3
distanceApparitionMin = 5  # en cases de marche depuis le départ
nombreBouclesDifficulte = [3, 4, 7]  # murs ouverts pour créer des boucles (fuir est possible)
vitesseErrance = 0.5  # fraction de la vitesse quand un monstre erre
ouieMonstreVert = 1.5  # multiplicateur des rayons de bruit (0 : sourd)
ouieRodeur = 1.0
ouieAraignee = 0.7

# Rôdeur : il suit dans le noir et n'attaque que quand la lampe s'éteint
vieRodeur = 90
vitesseRodeur = 1.7
vitesseChargeRodeur = 3.4
degatRodeur = 35
tempsEntreDeuxAttaqueRodeur = 1.2
distanceGardeRodeur = (3, 5)  # il reste à cette distance (en cases de marche) tant que la lampe brille
dureePeurRodeur = 1.6
tailleCollisionRodeur = (0.22, 0.19)
couleurYeuxRodeur = (255, 20, 20)
yeuxRodeur = [(0.42, 0.27), (0.56, 0.27)]

# Hurleur : il crie quand on l'éclaire et ameute tout le labyrinthe
vieHurleur = 120
vitesseHurleur = 0.4
degatHurleur = 20
tempsEntreDeuxAttaqueHurleur = 1.5
distanceVueHurleur = 6
dureePreparationCri = 0.9
rechargeCri = 9
tailleCollisionHurleur = (0.18, 0.21)
couleurYeuxHurleur = (255, 230, 120)
yeuxHurleur = [(0.34, 0.28), (0.66, 0.28)]

# Araignées : rapides et fragiles, elles fuient les fusées
vieAraignee = 25
vitesseAraignee = 2.5
degatAraignee = 8
tempsEntreDeuxAttaqueAraignee = 0.6
distanceVueAraignee = 5
tailleCollisionAraignee = (0.21, 0.11)
couleurYeuxAraignee = (255, 40, 60)
yeuxAraignee = [(0.46, 0.4), (0.54, 0.4)]

# Mimique : un objet à ramasser... qui a des dents
vieMimique = 70
vitesseMimique = 1.4
vitesseFrenesieMimique = 2.7  # juste après s'être dévoilée
dureeFrenesieMimique = 3.5
degatMimique = 25
tempsEntreDeuxAttaqueMimique = 1.0
distanceVueMimique = 6
distanceReveilMimique = 0.75  # en cases : elle se jette sur qui s'approche
delaiRedeguisementMimique = 12  # sans proie en vue pendant ce temps, elle redevient un objet
tailleCollisionMimique = (0.16, 0.14)
couleurYeuxMimique = (255, 220, 60)
yeuxMimique = [(0.36, 0.42), (0.64, 0.42)]

# Fouisseur : il nage sous terre (à travers les murs) et surgit sous vos pieds
vieFouisseur = 110
vitesseFouisseur = 1.5  # sous terre
vitesseSurfaceFouisseur = 1.1
degatFouisseur = 30
tempsEntreDeuxAttaqueFouisseur = 1.3
distanceSurgissement = 0.9  # en cases
dureeSurgissement = 0.9  # le sol se fissure : il reste ce temps pour s'écarter
dureeSurfaceFouisseur = 4.0  # puis il replonge
ouieFouisseur = 1.2
tailleCollisionFouisseur = (0.24, 0.18)
couleurYeuxFouisseur = (255, 120, 30)
yeuxFouisseur = [(0.38, 0.3), (0.62, 0.3)]
couleurTerre = (70, 52, 36)

# Feu follet : une lueur bleue qui flotte à travers les murs et vole la lumière de la lampe
vieFeuFollet = 1
vitesseFeuFollet = 0.75
vitesseFuiteFeuFollet = 1.6
distanceAttirance = 4.5  # il vient vers les lampes allumées à cette distance
volFeuFollet = 0.3  # part de la pile volée à chaque contact
dureeFuiteFeuFollet = 5
couleurFeuFollet = (90, 170, 255)
rayonLumiereFeuFollet = 1.5
tailleCollisionFeuFollet = (0.1, 0.12)

# Phénomènes : événements étranges qui frappent tout le labyrinthe de temps en temps
delaiPremierPhenomene = [70, 55, 40]  # secondes avant le premier, par difficulté
intervallePhenomene = [(60, 90), (45, 75), (35, 60)]
dureesPhenomenes = {"panne": 6, "luneDeSang": 15, "vertige": 8, "brume": 16, "seisme": 2.5, "horde": 3, "aubaine": 3}
poidsPhenomenes = {"panne": 3, "luneDeSang": 3, "vertige": 2, "brume": 3, "seisme": 3, "horde": 2, "aubaine": 2}
titresPhenomenes = {"panne": "PANNE GÉNÉRALE", "luneDeSang": "LUNE DE SANG", "vertige": "VERTIGE", "brume": "BRUME",
                    "seisme": "SÉISME", "horde": "ÉCLOSION", "aubaine": "AUBAINE"}
messagesPhenomenes = {
    "panne": "Toutes les lampes s'éteignent d'un coup...",
    "luneDeSang": "La lumière vire au rouge. Les monstres deviennent fous.",
    "vertige": "Tout tourne... Vos jambes ne vous obéissent plus.",
    "brume": "Une brume épaisse étouffe vos lampes.",
    "seisme": "Le sol tremble ! Des murs s'effondrent.",
    "horde": "Quelque chose vient d'éclore, quelque part...",
    "aubaine": "Des objets sont apparus dans le labyrinthe.",
}
vitesseLuneDeSang = 1.45  # multiplicateur de la vitesse des monstres
porteeBrume = 0.5  # multiplicateur de la portée des lampes
mursSeisme = (2, 4)  # nombre de murs abattus
objetsAubaine = 3
touchePhenomeneDebug = pygame.K_p  # en mode test (Alt + D), déclenche le phénomène suivant
# endregion

# region GRANDE MISE A JOUR (classes, armes, histoire, écosystème, mystères)
# Classes de personnage : statistiques, armes de départ et pouvoir spécial (touche Pouvoir)
classes = {
    "survivante": {
        "nom": "La Survivante", "vie": 100, "vitesse": 1.0, "endurance": 100, "armes": ["revolver"],
        "pouvoir": "instinct", "recharge": 20, "duree": 8, "couleur": (230, 210, 160),
        "description": ["Équilibrée, elle a déjà survécu une fois.", "Pouvoir : Instinct - voit les yeux de tous les",
                        "monstres de l'écran, même dans le noir."],
    },
    "boxeur": {
        "nom": "Le Boxeur", "vie": 160, "vitesse": 0.9, "endurance": 90, "armes": ["poings"],
        "pouvoir": "uppercut", "recharge": 12, "duree": 0, "couleur": (230, 90, 70),
        "description": ["Encaisse tout, frappe fort. Ses poings valent", "un fusil. Pouvoir : Uppercut - assomme et",
                        "projette tout ce qui l'entoure."],
    },
    "coureur": {
        "nom": "Le Coureur", "vie": 75, "vitesse": 1.2, "endurance": 220, "armes": ["revolver"],
        "pouvoir": "secondSouffle", "recharge": 18, "duree": 5, "couleur": (110, 200, 255),
        "description": ["Marathonien, rapide et endurant, mais fragile.", "Pouvoir : Second souffle - sprint silencieux",
                        "et sans fatigue pendant 5 secondes."],
    },
    "darren": {
        "nom": "Darren", "vie": 100, "vitesse": 1.05, "endurance": 100, "armes": ["revolver"],
        "pouvoir": "charme", "recharge": 22, "duree": 10, "couleur": (255, 130, 200),
        "description": ["Il drague tout ce qui bouge. Même les monstres.", "Pouvoir : Baratin - charme le monstre en face :",
                        "il le suit et se bat pour lui pendant 10 s."],
    },
    "medecin": {
        "nom": "La Médecin", "vie": 90, "vitesse": 1.0, "endurance": 110, "armes": ["taser"],
        "pouvoir": "soin", "recharge": 20, "duree": 0, "couleur": (140, 240, 150),
        "description": ["Réanime deux fois plus vite. Son taser étourdit.", "Pouvoir : Trousse - soigne l'équipe autour",
                        "d'elle et relève instantanément un allié à terre."],
    },
}
classes.update({
    "pyromane": {
        "nom": "Le Pyromane", "vie": 95, "vitesse": 1.0, "endurance": 100, "armes": ["lanceFlammes"],
        "pouvoir": "nova", "recharge": 18, "duree": 0, "couleur": (255, 140, 40),
        "description": ["Il aime un peu trop le feu. Démarre au", "lance-flammes. Pouvoir : Nova - une vague de feu",
                        "embrase tout ce qui l'entoure."],
    },
    "chasseuse": {
        "nom": "La Chasseuse", "vie": 90, "vitesse": 1.05, "endurance": 120, "armes": ["arbalete", "revolver"],
        "pouvoir": "marque", "recharge": 20, "duree": 8, "couleur": (170, 210, 90),
        "description": ["Silencieuse et précise, arbalète en main.", "Pouvoir : Marque du chasseur - ses tirs font",
                        "double dégâts pendant 8 secondes."],
    },
    "ombre": {
        "nom": "L'Ombre", "vie": 80, "vitesse": 1.12, "endurance": 110, "armes": ["revolver"],
        "pouvoir": "disparition", "recharge": 22, "duree": 6, "couleur": (120, 110, 160),
        "description": ["Personne ne sait d'où elle vient.", "Pouvoir : Disparition - invisible pendant 6 s",
                        "(tirer ou frapper la fait réapparaître)."],
    },
    "exorciste": {
        "nom": "L'Exorciste", "vie": 110, "vitesse": 0.95, "endurance": 95, "armes": ["revolver", "pistoletGlace"],
        "pouvoir": "lumiereSacree", "recharge": 24, "duree": 0, "couleur": (250, 240, 190),
        "description": ["Il a déjà chassé des démons. Ceux-là sont pires.", "Pouvoir : Lumière sacrée - aveugle les monstres",
                        "proches, blesse les spectres, soigne l'équipe."],
    },
})
ordreClasses = ["survivante", "boxeur", "coureur", "darren", "medecin", "pyromane", "chasseuse", "ombre", "exorciste"]
porteeNova = 2.6
degatsNova = 35
dureeBrulureNova = 5
multiplicateurMarque = 2.0
porteeLumiereSacree = 3.5
dureeAveuglementSacre = 3.0
degatsSacresSpectres = 60  # fantômes, feux follets et l'Étranger y sont sensibles
soinLumiereSacree = 15
porteeUppercut = 1.4
degatsUppercut = 70
dureeEtourdissementUppercut = 2.2
forceUppercut = 7
multiplicateurSecondSouffle = 1.6
porteeCharme = 4.5
soinTrousse = 45
porteeTrousse = 2.6
porteeInstinct = 14
repliquesDarren = [
    "T'as de beaux yeux, tu sais. Les huit.",
    "Tu viens souvent dans ce labyrinthe ?",
    "C'est ton sourire ou c'est tes crocs ?",
    "Ton père est voleur ? Il a volé les étoiles... pour tes yeux globuleux.",
    "On se serait pas déjà croisés dans un cauchemar ?",
    "J'adore ton odeur de cave humide.",
    "Je peux avoir ton numéro ? Ou ton grognement ?",
    "Toi, t'es pas un monstre. T'es un canon.",
]

# Armes : dégâts par projectile, cadence (secondes entre deux tirs), capacité du chargeur, réserve,
# rechargement, nombre de projectiles et dispersion (degrés), portée (cases), vitesse, bruit, effets
armes = {
    "poings": {"nom": "Poings", "degats": 30, "cadence": 0.38, "capacite": 0, "reserve": 0, "recharge": 0,
               "projectiles": 0, "dispersion": 0, "portee": 0.8, "vitesse": 0, "bruit": 2, "corpsACorps": True,
               "couleur": (240, 200, 170), "auto": False},
    "revolver": {"nom": "Revolver", "degats": 25, "cadence": 0, "capacite": 6, "reserve": 18, "recharge": 2,
                 "projectiles": 1, "dispersion": 0, "portee": 12, "vitesse": 5, "bruit": 9, "couleur": (255, 170, 80),
                 "auto": False, "munitions": 6},
    "fusilPompe": {"nom": "Fusil à pompe", "degats": 16, "cadence": 0.7, "capacite": 2, "reserve": 10, "recharge": 2.4,
                   "projectiles": 6, "dispersion": 28, "portee": 3.5, "vitesse": 6, "bruit": 13, "couleur": (255, 200, 120),
                   "auto": False, "recul": 3.5, "munitions": 4},
    "mitraillette": {"nom": "Mitraillette", "degats": 9, "cadence": 0.08, "capacite": 30, "reserve": 60, "recharge": 2.5,
                     "projectiles": 1, "dispersion": 7, "portee": 9, "vitesse": 7, "bruit": 10, "couleur": (255, 220, 120),
                     "auto": True, "munitions": 30},
    "arbalete": {"nom": "Arbalète", "degats": 80, "cadence": 0.3, "capacite": 1, "reserve": 8, "recharge": 1.4,
                 "projectiles": 1, "dispersion": 0, "portee": 14, "vitesse": 8, "bruit": 1.5, "couleur": (200, 230, 255),
                 "auto": False, "percant": True, "munitions": 4},
    "taser": {"nom": "Taser", "degats": 6, "cadence": 0.4, "capacite": 3, "reserve": 9, "recharge": 2.2,
              "projectiles": 1, "dispersion": 0, "portee": 3.5, "vitesse": 6, "bruit": 3, "couleur": (120, 200, 255),
              "auto": False, "effet": "etourdir", "dureeEffet": 2.5, "munitions": 3},
    "lanceFlammes": {"nom": "Lance-flammes", "degats": 5, "cadence": 0.05, "capacite": 60, "reserve": 60, "recharge": 3,
                     "projectiles": 1, "dispersion": 14, "portee": 2.3, "vitesse": 4.5, "bruit": 6, "couleur": (255, 120, 30),
                     "auto": True, "effet": "bruler", "dureeEffet": 3, "percant": True, "munitions": 30},
}
# Arsenal étendu. Effets possibles : explosion (rayon en cases), rebonds, chercheur (degrés/s), vampire (part des
# dégâts rendue en vie), chaine (sauts), aspiration (force), repousser (force), fragmentation (éclats), boomerang,
# soignant (soin d'un allié touché). Rareté : 0 commune, 1 rare, 2 épique, 3 légendaire.
def _arme(nom, degats, cadence, capacite, reserve, recharge, portee, vitesse, bruit, couleur, rarete, **effets):
    infos = {"nom": nom, "degats": degats, "cadence": cadence, "capacite": capacite, "reserve": reserve,
             "recharge": recharge, "projectiles": 1, "dispersion": 0, "portee": portee, "vitesse": vitesse,
             "bruit": bruit, "couleur": couleur, "auto": False, "munitions": capacite, "rarete": rarete}
    infos.update(effets)
    return infos


armes.update({
    # Communes
    "pistoletDouble": _arme("Pistolets jumeaux", 16, 0.18, 12, 36, 2.2, 9, 5.5, 8, (255, 190, 110), 0, projectiles=2, dispersion=8),
    "fusilChasse": _arme("Fusil de chasse", 55, 0.6, 2, 12, 2.0, 11, 7, 12, (255, 210, 150), 0),
    "carabine": _arme("Carabine", 34, 0.25, 8, 24, 2.0, 14, 8, 9, (240, 220, 170), 0),
    "fronde": _arme("Fronde", 15, 0.45, 1, 40, 0.4, 7, 5, 1, (190, 170, 140), 0, repousser=4),
    "clouteuse": _arme("Clouteuse", 8, 0.12, 25, 50, 2.4, 7, 7, 7, (200, 200, 210), 0, auto=True, rebonds=1, dispersion=5),
    # Rares
    "pistoletGlace": _arme("Pistolet à glace", 12, 0.3, 6, 18, 2.0, 8, 5, 4, (150, 230, 255), 1, effet="etourdir", dureeEffet=1.4),
    "lanceGrenades": _arme("Lance-grenades", 60, 0.8, 1, 6, 1.6, 5, 3.5, 14, (140, 200, 90), 1, explosion=1.3),
    "fusilRebond": _arme("Fusil à ricochets", 22, 0.35, 6, 18, 2.2, 14, 6.5, 9, (255, 240, 120), 1, rebonds=3),
    "arcElectrique": _arme("Arc électrique", 18, 0.5, 5, 15, 2.0, 7, 9, 6, (170, 160, 255), 1, chaine=3),
    "sarbacane": _arme("Sarbacane empoisonnée", 6, 0.6, 1, 15, 0.8, 8, 6, 0.5, (130, 230, 90), 1, effet="bruler", dureeEffet=6),
    "boomerang": _arme("Boomerang", 30, 0.5, 1, 0, 0, 7, 6, 3, (230, 150, 70), 1, boomerang=True, percant=True),
    "pistoletSoin": _arme("Pistolet soigneur", 6, 0.35, 8, 24, 2.0, 9, 6, 3, (120, 255, 160), 1, soignant=20),
    # Épiques
    "fusilVampire": _arme("Fusil vampire", 30, 0.4, 6, 18, 2.2, 11, 7, 8, (200, 40, 80), 2, vampire=0.35),
    "lanceRoquettes": _arme("Lance-roquettes", 110, 1.2, 1, 4, 2.4, 12, 5, 18, (255, 110, 60), 2, explosion=1.7),
    "minigun": _arme("Minigun", 8, 0.04, 120, 120, 4.0, 9, 8, 14, (255, 230, 150), 2, auto=True, dispersion=10),
    "railgun": _arme("Canon électromagnétique", 160, 1.2, 1, 5, 1.8, 20, 18, 11, (120, 220, 255), 2, percant=True),
    "fusilFragmentation": _arme("Fusil à fragmentation", 40, 0.7, 4, 12, 2.4, 8, 6, 12, (255, 170, 90), 2, fragmentation=8),
    "essaim": _arme("Essaim de lucioles", 16, 0.6, 3, 12, 2.0, 12, 3.5, 4, (240, 255, 140), 2, projectiles=3, dispersion=40, chercheur=260),
    # Légendaires
    "trouNoir": _arme("Générateur de trou noir", 150, 1.5, 1, 2, 3.0, 6, 1.8, 6, (170, 90, 255), 3, explosion=2.2, aspiration=7),
    "foudroyeur": _arme("Foudroyeur", 45, 0.35, 10, 20, 2.6, 9, 12, 10, (200, 220, 255), 3, chaine=6, auto=True),
    "canonConfettis": _arme("Canon à confettis", 25, 0.9, 3, 9, 2.5, 6, 5, 20, (255, 120, 220), 3, fragmentation=12, repousser=6),
    # Éclat des armes à fragmentation (jamais trouvé tel quel)
    "eclat": _arme("Éclat", 14, 0, 0, 0, 0, 2.2, 7, 0, (255, 200, 120), 0),
})
ordreArmes = ["poings", "revolver", "taser", "fusilPompe", "mitraillette", "arbalete", "lanceFlammes",
              "pistoletDouble", "fusilChasse", "carabine", "fronde", "clouteuse", "pistoletGlace", "lanceGrenades",
              "fusilRebond", "arcElectrique", "sarbacane", "boomerang", "pistoletSoin", "fusilVampire", "lanceRoquettes",
              "minigun", "railgun", "fusilFragmentation", "essaim", "trouNoir", "foudroyeur", "canonConfettis"]
for _nom in ("revolver", "taser", "fusilPompe", "mitraillette", "arbalete", "lanceFlammes"):
    armes[_nom].setdefault("rarete", 0 if _nom in ("revolver", "taser") else 1)
armesNonTrouvables = ("poings", "eclat")
nomsRaretes = ["commune", "rare", "épique", "LÉGENDAIRE"]
couleursRaretes = [(200, 200, 200), (90, 160, 255), (190, 90, 255), (255, 190, 40)]
poidsRaretes = [62, 27, 9, 2]  # chances relatives de trouver une arme de chaque rareté
porteeChaine = 2.4
attenuationChaine = 0.65
dureeAspiration = 0.6
degatsBrulure = 8  # par seconde
degatsPoingsBoxeur = 42
armesTrouvablesDifficulte = [2, 2, 3]
# Équilibrage par difficulté (Facile, Normal, Difficile) : vie et dégâts des monstres
vieMonstresDifficulte = [0.8, 1.0, 1.2]
degatsMonstresDifficulte = [0.6, 0.8, 1.0]
vieGardienParJoueurs = [0.7, 1.0, 1.3, 1.6]  # seul, il est plus fragile ; à quatre, bien plus coriace
munitionsEnPlusGardien = 3

# Cartes des parties libres : le labyrinthe, et dix lieux qui n'ont rien à voir, chacun avec sa mécanique
caseGlace, caseLave, caseBoue, caseGaz, caseTeleporteur = 1, 2, 3, 4, 5  # sols spéciaux (on peut marcher dessus)
cartes = {
    "labyrinthe": {"titre": "Le labyrinthe", "description": "Le classique : couloirs, impasses et boucles.",
                   "biome": {"sol": (255, 255, 255), "murs": (255, 255, 255), "ambiance": (5, 5, 9), "torche": (255, 150, 60), "textures": "labyrinthe"}},
    "grotte": {"titre": "La grotte", "description": "Une caverne naturelle. Le plafond s'effondre par endroits : écartez-vous des ombres qui grandissent.",
               "biome": {"sol": (190, 170, 150), "murs": (150, 130, 115), "ambiance": (6, 5, 4), "torche": (255, 170, 90), "obstacle": "rocher", "textures": "grotte"},
               "taille": (25, 19), "monstres": {"Fouisseur": 2, "Araignee": 2, "Rat": 6, "Goule": 1, "MonstreVert": 1}},
    "foret": {"titre": "La forêt morte", "description": "Grande ouverte, pleine d'arbres. Les feuilles mortes craquent : vos pas s'entendent de loin.",
              "biome": {"sol": (130, 170, 100), "murs": (90, 120, 70), "ambiance": (5, 9, 6), "torche": (220, 255, 140), "obstacle": "arbre", "textures": "foret"},
              "taille": (27, 21), "monstres": {"Rodeur": 2, "Fantome": 2, "Rat": 6, "Goule": 1, "FeuFollet": 2}},
    "glacier": {"titre": "Le glacier", "description": "La glace fait glisser : on prend de l'élan, on freine mal.",
                "biome": {"sol": (190, 225, 255), "murs": (170, 200, 240), "ambiance": (6, 9, 16), "torche": (160, 210, 255), "obstacle": "rocherGlace", "textures": "glacier"},
                "taille": (23, 19), "monstres": {"Fantome": 3, "MonstreVert": 2, "Fouisseur": 1, "Hurleur": 1}},
    "volcan": {"titre": "Le volcan", "description": "Des rivières de lave : elles éclairent... et brûlent (sauf en roulant au-dessus).",
               "biome": {"sol": (200, 150, 130), "murs": (120, 80, 70), "ambiance": (14, 5, 3), "torche": (255, 120, 50), "obstacle": "rocher", "textures": "volcan"},
               "taille": (23, 19), "monstres": {"MonstreVert": 2, "Goule": 2, "Hurleur": 1, "Araignee": 2, "FeuFollet": 1}},
    "marais": {"titre": "Le marais", "description": "La boue ralentit tout le monde, la brume ne se lève jamais.",
               "biome": {"sol": (140, 150, 100), "murs": (90, 100, 70), "ambiance": (8, 10, 7), "torche": (200, 230, 140), "obstacle": "arbreMort", "textures": "marais"},
               "taille": (25, 19), "monstres": {"Fantome": 2, "Goule": 2, "Rat": 8, "Araignee": 2, "Mimique": 2}},
    "cimetiere": {"titre": "Le cimetière", "description": "Des tombes à perte de vue. De temps en temps, l'une d'elles s'ouvre.",
                  "biome": {"sol": (150, 160, 150), "murs": (140, 140, 150), "ambiance": (6, 6, 10), "torche": (170, 200, 255), "obstacle": "tombe", "textures": "cimetiere"},
                  "taille": (25, 21), "monstres": {"Fantome": 4, "Goule": 2, "Rat": 4, "Etranger": 1}},
    "ville": {"titre": "La ville en ruines", "description": "Des rues, des immeubles éventrés, des lampadaires qui grésillent encore.",
              "biome": {"sol": (170, 170, 175), "murs": (150, 145, 145), "ambiance": (7, 7, 9), "torche": (255, 220, 150), "obstacle": "debris", "textures": "ville"},
              "taille": (29, 23), "monstres": {"Rodeur": 2, "MonstreVert": 2, "Rat": 8, "Goule": 2, "Mimique": 2, "Hurleur": 1}},
    "colisee": {"titre": "Le colisée", "description": "Pas de clé ici : survivez à trois vagues, et la clé tombera au centre de l'arène.",
                "biome": {"sol": (230, 200, 150), "murs": (200, 170, 130), "ambiance": (10, 8, 5), "torche": (255, 180, 90), "obstacle": "pilier", "textures": "colisee"},
                "taille": (21, 21), "monstres": {}},
    "mine": {"titre": "La mine abandonnée", "description": "Des poches de gaz verdâtre : une balle ou une flamme, et tout explose.",
             "biome": {"sol": (170, 150, 120), "murs": (120, 100, 80), "ambiance": (6, 5, 3), "torche": (255, 190, 100), "obstacle": "rocher", "textures": "mine"},
             "taille": (25, 21), "monstres": {"Fouisseur": 2, "Araignee": 3, "Rat": 6, "MonstreVert": 1, "Mimique": 1}},
    "laboratoire": {"titre": "Le laboratoire", "description": "Des salles reliées par des téléporteurs : marchez sur un disque bleu.",
                    "biome": {"sol": (210, 230, 235), "murs": (170, 190, 200), "ambiance": (5, 8, 10), "torche": (150, 240, 255), "obstacle": "caisse", "textures": "laboratoire"},
                    "taille": (27, 21), "monstres": {"Rodeur": 2, "Mimique": 2, "FeuFollet": 2, "MonstreVert": 2, "Hurleur": 1}},
    "arene": {"titre": "L'arène des duels", "description": "Une arène symétrique, des piliers pour se cacher. Idéale pour le PvP.",
              "biome": {"sol": (200, 180, 200), "murs": (160, 140, 170), "ambiance": (9, 7, 11), "torche": (230, 160, 255), "obstacle": "pilier", "textures": "arene"},
              "taille": (21, 17), "monstres": {"Rat": 4}},
}
ordreCartes = ["labyrinthe", "grotte", "foret", "glacier", "volcan", "marais", "cimetiere", "ville", "colisee", "mine",
               "laboratoire", "arene"]
agrandissementCartesDifficulte = [-2, 0, 2]  # cases en plus (ou en moins) selon la difficulté
# Mécaniques des cartes
frottementGlace = 1.6  # plus c'est bas, plus on glisse
vitesseBoue = 0.55  # multiplicateur de vitesse dans la boue (joueurs et monstres)
degatsLave = 14  # par seconde
intervalleEboulement = (9, 16)  # grotte : secondes entre deux chutes de pierres
delaiEboulement = 1.3  # le temps de voir l'ombre grandir
rayonEboulement = 0.55
degatsEboulement = 30
bruitForet = 1.5
porteeMarais = 0.75  # la brume permanente du marais raccourcit les lampes  # multiplicateur du bruit des pas
intervalleTombe = 35  # cimetière : une tombe s'ouvre
monstresTombesMax = 6
vaguesColisee = [{"Fantome": 2, "Rat": 4}, {"MonstreVert": 2, "Rodeur": 1, "Araignee": 2}, {"Goule": 2, "Hurleur": 1, "Fantome": 2, "Rodeur": 1}]
pauseEntreVagues = 6
rayonExplosionGaz = 1.4
degatsExplosionGaz = 45
rechargeTeleporteur = 1.5
nombreLampadaires = 16
# PvP
modesJeu = ["coop", "chacun", "equipes"]
nomsModes = {"coop": "Coopération", "chacun": "Chacun pour soi", "equipes": "2 contre 2"}
killsVictoirePvp = {"chacun": 5, "equipes": 7}
tempsReapparition = 3.0
protectionReapparition = 1.5  # invulnérable juste après être revenu
intervalleArmesPvp = 15  # une arme apparaît sur la carte
nomsEquipes = ["Les Lanternes", "Les Ombres"]
couleursEquipes = [(110, 170, 255), (255, 110, 100)]
lumieresSols = {caseLave: ((255, 110, 30), 1.4, 0.55), caseTeleporteur: ((90, 180, 255), 1.0, 0.5), caseGaz: ((120, 220, 70), 0.8, 0.12)}

# Directeur : règle le rythme de la partie selon la tension (dégâts subis, monstres aux trousses)
tensionParDegat = 0.9  # tension par point de vie perdu
tensionParPoursuivant = 4.0  # par seconde et par monstre qui traque de près
tensionVieBasse = 3.0  # par seconde quand un joueur est mal en point
decroissanceTension = 3.5  # par seconde quand plus rien ne poursuit
vieBasseDirecteur = 0.35
distancePoursuite = 6  # cases
seuilPicDirecteur = [55, 70, 85]  # tension qui déclenche un répit (Facile, Normal, Difficile)
seuilCalmeDirecteur = 12
dureeRepit = [30, 22, 15]  # pendant le répit : pas de phénomène, pas de naissance de rats, monstres ralentis
vitesseMonstresRepit = 0.8
delaiEnnui = [75, 55, 35]  # calme plat aussi longtemps : quelque chose vient vous chercher
rayonTraque = 14
intervalleAide = 20
aidesMaxDifficulte = [4, 2, 1]  # objets « tombés » au secours des joueurs, par partie

# Série : éliminations enchaînées
delaiSerie = 4.0
soinSerie = 4
soinSerieMax = 16
enduranceSerie = 25  # armes posées dans chaque labyrinthe

# Réanimation et tir allié
tempsReanimation = 3.0
distanceReanimation = 0.9
vieApresReanimation = 0.4  # part de la vie
tempsSaignement = 45  # au-delà, un joueur à terre ne peut plus être relevé
tirAllieParDefaut = False

# Histoire : les chapitres, chacun dans un décor différent
chapitres = [
    {"titre": "Les Caves", "taille": (11, 11),
     "monstres": {"Fantome": 2, "MonstreVert": 1, "Rat": 6, "Goule": 1, "Mimique": 1, "Etranger": 1},
     "biome": {"sol": (255, 255, 255), "murs": (255, 255, 255), "ambiance": (5, 5, 9), "torche": (255, 150, 60)},
     "intro": ["Vous vous réveillez sur un sol froid. Aucun souvenir de la veille.",
               "Une seule chose est sûre : quelqu'un a fermé la porte derrière vous.",
               "Au loin, des griffes grattent la pierre. Ce n'est pas un rat. Pas seulement."],
     "fin": ["La trappe cède. En dessous, une odeur de vase monte des ténèbres.",
             "Sur le mur, gravé à la hâte : « NE SUIS PAS LA LUMIÈRE BLEUE »."]},
    {"titre": "Les Égouts", "taille": (13, 13),
     "monstres": {"Rat": 10, "Araignee": 2, "Fouisseur": 1, "Mimique": 2, "Goule": 1, "MonstreVert": 1, "Etranger": 1},
     "biome": {"sol": (170, 210, 160), "murs": (150, 190, 140), "ambiance": (4, 10, 6), "torche": (180, 255, 120)},
     "intro": ["L'eau croupie vous monte aux chevilles. Quelque chose nage dessous.",
               "Les rats fuient tous dans la même direction. Ils savent quelque chose.",
               "Sur une plaque rouillée : « Niveau 2 - Accès réservé au Gardien »."],
     "fin": ["Un escalier en colimaçon descend vers un froid qui n'est pas naturel.",
             "Des noms sont gravés sur chaque marche. Le vôtre est sur la dernière."]},
    {"titre": "La Crypte", "taille": (15, 15),
     "monstres": {"Fantome": 4, "FeuFollet": 2, "Hurleur": 1, "Rat": 6, "Goule": 2, "Mimique": 1, "Etranger": 1},
     "biome": {"sol": (170, 190, 230), "murs": (160, 175, 220), "ambiance": (4, 6, 14), "torche": (140, 180, 255)},
     "intro": ["Des tombeaux à perte de vue. Certains sont ouverts. De l'intérieur.",
               "Les feux follets dansent entre les dalles, comme s'ils vous attendaient.",
               "Une voix chuchote votre prénom. Elle connaît aussi celui de vos amis."],
     "fin": ["Derrière le dernier tombeau, la chaleur. Le bruit d'un marteau sur une enclume.",
             "Quelqu'un, ou quelque chose, forge encore ici."]},
    {"titre": "La Forge", "taille": (15, 15),
     "monstres": {"Rodeur": 2, "Goule": 2, "MonstreVert": 2, "Araignee": 2, "Fouisseur": 1, "Rat": 6, "Hurleur": 1,
                  "Etranger": 1},
     "biome": {"sol": (255, 190, 160), "murs": (240, 160, 130), "ambiance": (14, 5, 2), "torche": (255, 110, 40)},
     "intro": ["L'air brûle les poumons. Les murs suintent de métal fondu.",
               "Ici, on forgeait les clés du labyrinthe. Et les chaînes de ceux qui s'y perdaient.",
               "Le Gardien n'est plus très loin. Vous l'entendez respirer."],
     "fin": ["Une dernière porte, immense, couverte de symboles.",
             "Elle s'ouvre toute seule. Comme si on vous invitait."]},
    {"titre": "Le Cœur", "taille": (17, 17),
     "monstres": {"Gardien": 1, "Fantome": 2, "Rodeur": 1, "Goule": 2, "Rat": 8, "Araignee": 2, "FeuFollet": 1, "Etranger": 1},
     "biome": {"sol": (220, 170, 255), "murs": (190, 140, 230), "ambiance": (9, 3, 14), "torche": (220, 120, 255)},
     "intro": ["Le cœur du labyrinthe bat. Vous le sentez sous vos pieds.",
               "Le Gardien garde la dernière clé. Il faudra la lui prendre.",
               "« Tant que je vivrai, le labyrinthe vivra », gronde-t-il. Alors il mourra."],
     "fin": ["Le Gardien s'effondre. Les murs se figent, puis s'effritent en silence.",
             "Dehors, l'aube. Vous êtes libres. Pour cette fois.",
             "Mais en partant, vous jurez avoir vu une silhouette vous faire signe..."],
     "finSecrete": ["Les cinq runes s'illuminent dans votre poche. L'Étranger apparaît, sans visage.",
                    "« Vous avez compris. Le labyrinthe n'a pas de gardien : il a des prisonniers. »",
                    "Il retire sa capuche. C'est vous, plus vieux. Bien plus vieux.",
                    "« Chaque fois que vous fuyez, vous recommencez. Cette fois, brisez la boucle. »",
                    "Il brise les runes. Le labyrinthe hurle, puis se tait. Pour toujours.",
                    "FIN VÉRITABLE"]},
]

# Mystères : fragments de journal (un par partie au plus) et runes laissées par l'Étranger
fragments = [
    "Jour 1. La porte s'est refermée seule. J'ai compté mes pas : 340. J'ai compté encore : 341.",
    "Jour 3. Les rats ne m'attaquent pas. Ils me regardent. Ils attendent quelque chose.",
    "Jour 4. La silhouette encapuchonnée était encore là. Quand je l'éclaire, elle disparaît.",
    "Jour 6. J'ai trouvé une pierre gravée là où elle se tenait. Elle est tiède.",
    "Jour 9. Les goules ne m'en veulent pas. Elles ont faim d'autres choses. Laissez-les manger.",
    "Jour 12. Le Gardien n'est pas né ici. Il est arrivé comme nous. Il a juste cessé de chercher la sortie.",
    "Jour 15. Cinq pierres. Une par étage. L'Étranger ne les donne qu'à ceux qui le regardent en face.",
    "Jour 17. Mon reflet dans l'eau des égouts avait une capuche. Je n'en porte pas.",
    "Jour 20. Les murs bougent quand la terre tremble. Le labyrinthe respire.",
    "Jour 23. J'ai retrouvé mon propre journal, plus loin. Mon écriture. Des pages que je n'ai pas écrites.",
    "Jour ??. Celui qui tue le Gardien avec les cinq pierres en poche verra la vérité.",
    "Dernière page. Si tu lis ceci, c'est que tu as déjà été ici. Plus d'une fois.",
]
nombreRunes = 5
nomsRunes = ["Œil", "Clé", "Serpent", "Spirale", "Couronne"]
couleurFragment = (200, 160, 255)
dureeLectureFragment = 9
chanceEtranger = 0.55  # probabilité que l'Étranger hante une partie (s'il reste une rune à trouver ici)

# Écosystème : rats (proies), goules (charognards et prédateurs), Gardien (boss), Étranger (mystère)
vieRat = 10
vitesseRat = 2.2
degatRat = 3
tempsEntreDeuxAttaqueRat = 0.8
couragRat = 3  # les rats n'osent attaquer qu'en groupe d'au moins ce nombre
ratsMax = 18
intervalleNaissanceRats = 15
tailleCollisionRat = (0.14, 0.08)
couleurYeuxRat = (255, 60, 60)
yeuxRat = [(0.62, 0.5)]

vieGoule = 130
vitesseGoule = 1.6
degatGoule = 22
degatGouleMonstres = 30
tempsEntreDeuxAttaqueGoule = 1.0
faimGoule = 70  # secondes sans manger avant qu'elle s'en prenne aux joueurs
soinRepasGoule = 40
dureeCadavre = 60
tailleCollisionGoule = (0.21, 0.16)
couleurYeuxGoule = (160, 255, 120)
yeuxGoule = [(0.4, 0.3), (0.6, 0.3)]

vieGardien = 800
vitesseGardien = 1.0
vitesseChargeGardien = 3.6
degatGardien = 40
tempsEntreDeuxAttaqueGardien = 1.2
dureePreparationCharge = 0.8
porteeOndeGardien = 2.6
rechargeOndeGardien = 7
tailleCollisionGardien = (0.42, 0.42)
couleurYeuxGardien = (255, 40, 255)
yeuxGardien = [(0.4, 0.3), (0.6, 0.3)]

dureeRegardEtranger = 1.0  # temps à l'éclairer pour qu'il laisse sa rune
tailleCollisionEtranger = (0.18, 0.2)
dureeCharme = 10
# endregion

# region RESEAU
portReseau = 50505
derniereAdresse = ""  # dernière adresse d'hôte saisie, mémorisée dans la sauvegarde
pseudo = "Joueur"  # nom affiché aux autres joueurs (modifiable dans l'écran Multijoueur)
longueurMaxPseudo = 14
joueursMax = 4
frequenceEnvoi = 30  # états envoyés par seconde
retardInterpolation = 0.1  # les clients affichent le monde avec ce retard, pour lisser entre deux états reçus
delaiConnexion = 4  # secondes avant d'abandonner une connexion
tailleMaxEnvoisEnAttente = 4_000_000  # octets pas encore partis au-delà desquels on considère l'autre perdu
# Signal d'équipe (touche V) : marque l'endroit visé par la lampe, visible par tous
porteeSignal = 6  # cases
dureeSignal = 4.0
rechargeSignal = 0.8
toleranceSignal = 0.6  # distance au rayon pour désigner un monstre ou un objet
nomsObjetsSignal = {"bandage": "Bandage", "pile": "Pile", "munition": "Munitions", "fusee": "Fusée", "leurre": "Leurre",
                    "cle": "La clé !", "arme": "Arme", "fragment": "Page de journal", "rune": "Rune"}
nomsMonstres = {"Fantome": "Fantôme", "MonstreVert": "Monstre vert", "Rodeur": "Rôdeur", "Hurleur": "Hurleur",
                "Araignee": "Araignée", "Mimique": "Mimique", "Fouisseur": "Fouisseur", "FeuFollet": "Feu follet",
                "Rat": "Rat", "Goule": "Goule", "Gardien": "Gardien", "Etranger": "Étranger"}
# Traces au sol (sang, impacts, brûlures, empreintes) et chiffres de dégâts
tracesMax = 240
dureeTraces = 240  # secondes avant qu'une trace s'efface
fonduTraces = 4.0  # durée du fondu final
pasEnsanglantes = 10  # empreintes laissées après avoir marché dans le sang
longueurPas = 0.2  # en cases
# Couleur du sang de chaque monstre (None : il n'en laisse pas)
couleursSang = {"Fantome": (110, 200, 210), "MonstreVert": (80, 170, 40), "Rodeur": (90, 20, 30), "Hurleur": (150, 20, 20),
                "Araignee": (170, 190, 40), "Mimique": (120, 70, 30), "Fouisseur": (110, 45, 25), "FeuFollet": None,
                "Rat": (140, 15, 15), "Goule": (70, 60, 20), "Gardien": (130, 40, 170), "Etranger": None}
couleurSangJoueur = (150, 10, 10)
chanceBrulure = 0.04  # par image et par flamme
dureeChiffresDegats = 0.9
# Roulade (Espace) : esquive rapide, invulnérable au début du roulé
dureeRoulade = 0.34
dureeInvulnerabiliteRoulade = 0.22
vitesseRoulade = 6.2  # cases par seconde
coutRoulade = 28  # endurance
rechargeRoulade = 0.55
bonusRouladeCoureur = 1.25  # le coureur roule plus loin
dureeRalentiEsquive = 0.45  # esquive au dernier moment (seul) : le temps ralentit
facteurRalentiEsquive = 0.35
dureeOuvertureCarte = 0.18  # le parchemin se déroule
# Visée : la balle part vers la flèche enfoncée, et se cale sur le monstre visé de près
angleAideVisee = 30  # degrés de part et d'autre de la direction visée
# Ultimes (touche Ultime) : une jauge qui se remplit en combattant
ultimeParDegat = 0.3  # par point de dégât infligé
ultimeParElimination = 6
ultimeParSeconde = 0.5
ultimes = {
    "survivante": {"nom": "Révélation", "duree": 12, "description": "Voit tous les monstres et marque la clé et la sortie pour l'équipe"},
    "boxeur": {"nom": "Rage", "duree": 8, "description": "Double dégâts au corps à corps, encaisse deux fois moins"},
    "coureur": {"nom": "Éclair", "duree": 6, "description": "Bien plus rapide, roulades gratuites et presque sans attente"},
    "darren": {"nom": "Charme de masse", "duree": 8, "description": "Charme tous les monstres autour de lui"},
    "medecin": {"nom": "Aura de soin", "duree": 8, "description": "Soigne en continu les alliés proches et relève ceux à terre"},
    "pyromane": {"nom": "Pluie de feu", "duree": 0, "description": "Une série d'explosions sur les monstres autour de lui"},
    "chasseuse": {"nom": "Tir de barrage", "duree": 0, "description": "Seize flèches perçantes dans toutes les directions"},
    "ombre": {"nom": "Assassinat", "duree": 3, "description": "Surgit derrière le monstre le plus proche et le frappe à mort"},
    "exorciste": {"nom": "Sanctuaire", "duree": 10, "description": "Une zone sacrée : les monstres en sont chassés, les alliés y guérissent"},
}
multiplicateurRage, reductionRage = 2.0, 0.5
vitesseEclair = 1.6
porteeCharmeMasse = 5
soinAura, porteeAura = 10, 3.0  # par seconde
explosionsPluie, rayonPluie, degatsPluie = 8, 1.1, 55
flechesBarrage, degatsBarrage = 16, 60
porteeAssassinat, degatsAssassinat = 7, 220
rayonSanctuaire, soinSanctuaire = 3.0, 5  # soin par seconde (les spectres y brûlent)
silenceInquietant = 1.5  # secondes sans nouvelles avant d'afficher l'alerte de connexion
pingsQualite = (0.08, 0.2)  # aller-retour (s) : en dessous du 1er c'est excellent, au-delà du 2e c'est mauvais
intervallePing = 1.0
delaiSilence = 8  # en partie, secondes sans aucune donnée avant de déclarer la connexion perdue
delaiDerniersEnvois = 0.5  # en fermant, temps laissé aux derniers messages pour partir
# Décalage des joueurs au départ et couleur de leur lampe (J1, J2, J3, J4)
decalagesDepart = [(-0.12, -0.1), (0.12, -0.1), (-0.12, 0.12), (0.12, 0.12)]
couleursLampes = [(255, 240, 205), (200, 225, 255), (215, 255, 200), (255, 210, 235)]
couleursJoueurs = [(255, 210, 140), (140, 190, 255), (150, 240, 140), (255, 150, 200)]
# endregion
