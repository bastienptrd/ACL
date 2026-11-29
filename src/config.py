import math
import os

import pygame

debug = False
combinaisonToucheDebug = [pygame.K_LALT, pygame.K_d]
toucheValiderDebug = 0

# region CHEMIN
assets_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets")
images_path = os.path.join(assets_path, "images")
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

# region EVENEMENTS
EVENT_DEGATS = pygame.USEREVENT + 1  # événement personnalisé "le joueur prend des dégâts"
toucheTestDegats = pygame.K_k  # touche de test
degatsTest = 5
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

volumeFond = 0.5
volumeClic = 1
distanceSon = 3  # distance (en cases) à laquelle on entend les monstres et la sortie
volumeBruits = 0.35  # volume des bruits d'ambiance par rapport aux sons du jeu
tempsEntreBruits = 8  # temps moyen (en secondes) entre deux bruits effrayants
# endregion

# region TOUCHES
touches = {
    "Haut": pygame.K_UP,
    "Bas": pygame.K_DOWN,
    "Gauche": pygame.K_LEFT,
    "Droite": pygame.K_RIGHT,
    "Tirer": pygame.K_e,
    "Recharger": pygame.K_r,
}
# endregion


# region CONSTANTE
# region FENÊTRE
screenSize = (1080, 720)
imageParSeconde = 60

# endregion


# region PLAYER
vitesseJoueur = 2
vieJoueur = 100
tailleCollisionJoueur = (0.13, 0.15)
tailleCollisionFin = (0.2, 0.2)
largeurLampe = math.pi * 3 / 4
nombreRayon = 50
distanceRayonMur = 0.1
# endregion

# region Fantom
vitesseFantome = 1
vieFantome = 100
tailleCollisionFantome = (0.2, 0.17)
degatFantome = 10
tempsEntreDeuxAttaqueFantome = 1
distanceVueFantome = 1
# endregion

# region Monstre vert
vitesseMonstreVert = 0.3
vieMonstreVert = 200
tailleCollisionMonstreVert = (0.2, 0.17)
degatMonstreVert = 20
tempsEntreDeuxAttaqueMonstreVert = 2
distanceVueMonstreVert = 3
# endregion

# endregion

# region BULLET
vitesseBullet = 5
barrilet_capacity = 6
nombreMaxBalles = 18
temps_de_recharge = 2000
bullet_damage = 25
tailleCollisionBullet = (0.05, 0.05)
# endregion


# region ITEMS

tempsRamassageItem = 5  # en seconde
soinBandage = 15
tailleCollisionItem = (0.3, 0.3)
tailleItem = (40, 40)

nombreBandageDifficulte = [1, 3, 3]
nombrePileDifficulte = [1, 2, 2]
nombreMunitionDifficulte = [2, 3, 2]

opaciteMax = 244
tempsReductionOpacite = 10
montantReductionOpacite = 10
montantAugmentationOpacite = 100

nombreBallesAjouterItem = 6

hauteurOmbreItem = 20

# region RENDU
tailleCaseRendu = (300, 300)
tailleCharacter = (64, 64)
tailleBullet = (100, 100)
zoomBullet = 3  # agrandissement de l'image des balles

# region OMBRE
opaciteFond = 255
rayonLumiereJoueur = 40
opaciteCercleLumiereJoueur = 100
vitesseDegradeCerlceLumiere = 0.1

longueurMaxRayon = 2
longueurMinRayon = 0.3
epaisseurLumiereMur = 40

amplitudeOcsilations = 5
vitesseOcsilation = 3
# endregion
# endregion

# region MAZE
tailleLabyrintheDifficulte = [(7, 7), (11, 11), (15, 15)]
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