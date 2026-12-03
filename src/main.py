import pygame, sys

import config
import sons
from controller.gameController import GameController
from controller.menuController import MenuController
from controller.reseauController import SceneJeuReseau, SceneMultijoueur, SceneSalonClient, SceneSalonHote, Session
from controller.scenesHistoire import SceneJournal, ScenePreparation, SceneRecit, recitVictoire
from controller.scenesJeu import ECRANS_MENU, SceneJeu, SceneMenu, ScenePause, lignesFinPartie
from model.campagne import Campagne
from model.Player import Player
from moteur import evenements
from moteur.evenements import BusEvenements
from moteur.horloge import Horloge
from moteur.sauvegarde import Sauvegarde
from moteur.scenes import GestionnaireScenes
from view.gameView import GameView
from view.menuView import MenuView
from view.histoireView import HistoireView
from view.salonView import SalonView



pygame.init()

# Sauvegarde : paramètres, progression, meilleurs temps
sauvegarde = Sauvegarde()
sauvegarde.charger()
sauvegarde.appliquerParametres()

# Initialisation de la musique et des sons
pygame.mixer.init()

pygame.mixer.music.load(config.musique_fond_path)
pygame.mixer.music.set_volume(config.volumeFond)
pygame.mixer.music.play(-1)

sonClic = pygame.mixer.Sound(config.son_clic_path)
sonClic.set_volume(config.volumeClic)
sons.charger()


def creerFenetre() -> pygame.Surface:
    if config.pleinEcran:
        return pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
    return pygame.display.set_mode(config.tailleFenetre, pygame.RESIZABLE)


# Initialisation de la fenêtre
screen = creerFenetre()
pygame.display.set_caption("Interface de Jeu ACL ")
clock = pygame.time.Clock()

# Moteur : bus d'événements, horloge de jeu, machine à états des scènes
bus = BusEvenements()
horloge = Horloge()
scenes = GestionnaireScenes()

# Appels des classes dans les autres fichiers
menuView = MenuView(screen, sonClic)
gameView = GameView(screen, [], tailleRenduCase=config.tailleCaseRendu)
menuController = MenuController(menuView, sonClic)
menuController.changerDifficulte(sauvegarde.recupDifficulte())
gameController = GameController(gameView, bus, horloge)

# Histoire : classe choisie, chapitres débloqués, pages du journal et runes trouvées
campagne = Campagne()
campagne.importer(sauvegarde.recupCampagne())
gameController.definirCampagne(campagne)


def sauverCampagne():
    sauvegarde.changerCampagne(campagne.exporter())
    sauvegarde.ecrire()


def surDecouverte(ensemble, numero):
    if isinstance(numero, int) and numero not in ensemble:
        ensemble.add(numero)
        sauverCampagne()


bus.abonner(evenements.FRAGMENT_TROUVE, lambda numero=None, **_: surDecouverte(campagne.fragments, numero))
bus.abonner(evenements.RUNE_TROUVEE, lambda numero=None, **_: surDecouverte(campagne.runes, numero))

# Réactions aux événements du jeu
sons.abonner(bus)
gameView.abonner(bus)


def finDePartie(statistiques, victoire):
    record = sauvegarde.meilleurTemps(gameController.recupDifficulte())
    nouveauRecord = False
    if victoire:
        nouveauRecord = sauvegarde.enregistrerTemps(gameController.recupDifficulte(), statistiques["temps"])
        sauvegarde.ecrire()
    menuController.changerLignesFin(lignesFinPartie(statistiques, record, nouveauRecord))
    if victoire and campagne.estHistoire() and gameController.recupChapitre() == campagne.chapitre:
        # Chapitre réussi : le suivant est débloqué, et on raconte la suite
        chapitreFini = campagne.chapitre
        termine = campagne.victoire()
        campagne.recit = None if session.estActive() else recitVictoire(campagne, chapitreFini, termine)
        sauverCampagne()


bus.abonner(evenements.VICTOIRE, lambda statistiques: finDePartie(statistiques, True))
bus.abonner(evenements.DEFAITE, lambda statistiques: finDePartie(statistiques, False))


def surChangementScene(ancienne, nouvelle):
    # Les réglages sont sauvegardés en quittant leur écran, la difficulté au lancement d'une partie
    if ancienne in ("preparation", "salonHote", "salonClient"):
        sauverCampagne()
    if ancienne in ("audio", "commande", "salonClient", "multijoueur"):
        sauvegarde.memoriserParametres()
        sauvegarde.ecrire()
    if nouvelle == "jeu" and ancienne != "pause":
        sauvegarde.changeDifficulte(menuController.recupererDifficulte())
        sauvegarde.ecrire()


scenes.observer(surChangementScene)
# Multijoueur : une session réseau partagée par ses écrans
session = Session(bus, gameController, menuController, campagne)
salonView = SalonView(menuView, sonClic)
histoireView = HistoireView(menuView, sonClic)


def redirectionFin(nom):
    # En réseau, « Rejouer » relance la partie avec les mêmes joueurs (et « Menu » ferme la session)
    nom = session.redirection(nom)
    if nom == "jeu" and campagne.recit:
        return "recit"  # seul, on raconte la suite de l'histoire avant le chapitre suivant
    return nom


for nom in ECRANS_MENU:
    scenes.enregistrer(SceneMenu(nom, menuController, redirectionFin if nom in ("finVictoire", "finDefaite") else None))
portraits = {classe: Player(pygame.Vector2(), classe).recupererImage() for classe in config.ordreClasses}
scenes.enregistrer(ScenePreparation(campagne, histoireView, menuController, portraits))
scenes.enregistrer(SceneRecit(campagne, histoireView))
scenes.enregistrer(SceneJournal(campagne, histoireView))
scenes.enregistrer(SceneJeu(gameController, menuController, horloge, campagne))
scenes.enregistrer(ScenePause(gameController, menuController))
scenes.enregistrer(SceneMultijoueur(session, salonView))
scenes.enregistrer(SceneSalonHote(session, salonView))
scenes.enregistrer(SceneSalonClient(session, salonView))
scenes.enregistrer(SceneJeuReseau(session, salonView, horloge))
scenes.changer("menu")


def changerFenetre(nouvelEcran):
    global screen
    screen = nouvelEcran
    menuView.changerScreen(screen)
    gameView.changerScreen(screen)


# Boucle principale
while scenes.estEnCours():
    dt = clock.tick(config.imageParSeconde) / 1000.0  # Temps réel écoulé depuis la dernière frame en secondes

    # Gestion des événements
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            scenes.changer("quitter")
            break
        # Redimensionnement de la fenêtre
        if event.type == pygame.VIDEORESIZE and not config.pleinEcran:
            config.tailleFenetre = (max(config.tailleFenetreMin, event.w), max(config.tailleFenetreMin, event.h))
            changerFenetre(pygame.display.set_mode(config.tailleFenetre, pygame.RESIZABLE))
            continue
        # Plein écran (dans tous les écrans)
        if event.type == pygame.KEYDOWN and event.key == config.toucheBasculerPleinEcran:
            config.pleinEcran = not config.pleinEcran
            changerFenetre(creerFenetre())
            continue

        scenes.gererEvenement(event)

    # Gestion Update
    scenes.mettreAJour(dt)

    # Gestion affichage
    if scenes.estEnCours():
        scenes.dessiner()
        opacite = scenes.opaciteFondu()
        if opacite > 0:
            voile = pygame.Surface(screen.get_size(), pygame.SRCALPHA)
            voile.fill((0, 0, 0, opacite))
            screen.blit(voile, (0, 0))
        pygame.display.flip()

session.fermer()
sauvegarde.memoriserParametres()
sauvegarde.ecrire()
pygame.quit()
sys.exit()
