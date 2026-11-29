import pygame, sys

import config
import sons
from view.gameView import GameView
from view.menuView import MenuView
from controller.gameController import GameController
from controller.menuController import MenuController

pygame.init()

# Initialisation de la musique et des sons
pygame.mixer.init()

pygame.mixer.music.load(config.musique_fond_path)
pygame.mixer.music.set_volume(config.volumeFond)
pygame.mixer.music.play(-1)

sonClic = pygame.mixer.Sound(config.son_clic_path)
sonClic.set_volume(config.volumeClic)
sons.charger()

# Initialisation de la fenêtre
screen = pygame.display.set_mode(config.screenSize, pygame.RESIZABLE)
pygame.display.set_caption("Interface de Jeu ACL ")
clock = pygame.time.Clock()
# Gestion du mode plein écran
pleinEcran = False
tailleFenetre = config.screenSize

# Appels des classes dans les autres fichiers
menuView = MenuView(screen, sonClic)
gameView = GameView(screen, [], tailleRenduCase=config.tailleCaseRendu)
menuController = MenuController(menuView, sonClic)
gameController = GameController(gameView)

# Boucle principale
etat = "menu"
running = True
while running:
    dt = clock.tick(config.imageParSeconde) / 1000.0  # Temps écoulé depuis la dernière frame en secondes

    # Gestion des événements
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False

        # Redimensionnement de la fenêtre du menu
        if event.type == pygame.VIDEORESIZE and etat != "jeu":
            screen = pygame.display.set_mode(
                (event.w, event.h),
                pygame.RESIZABLE
            )
            menuView.changerScreen(screen)

        if etat == "jeu":
            etat = gameController.gererEvenement(event)
        else:
            ancienEtat = etat
            etat = menuController.gererEvenement(event, etat)
            # On crée la partie tout de suite : les événements suivants de cette image vont au jeu
            # (sauf si on reprend depuis le menu pause : la partie en cours est conservée)
            if etat == "jeu" and ancienEtat != "pause":
                gameController.initialiserVariable(menuController.recupererDifficulte())

    # Gestion Update
    if etat == "jeu":
        gameController.updateJeu(dt)
    elif etat == "quitter":
        running = False

    # Gestion affichage
    if etat == "jeu":
        gameController.dessiner()
    else:
        menuController.dessiner(etat)
kneklvnejgk
    pygame.display.flip()

pygame.quit()
sys.exit()
