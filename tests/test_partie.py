import os
import sys
import unittest
from unittest.mock import patch

import pygame

# Permet d'importer les modules du dossier src
sys.path.insert(0, os.path.abspath("src"))

import config
from controller.gameController import GameController, tournerVers
from controller.menuController import MenuController
from controller.scenesJeu import SceneJeu, SceneMenu, ScenePause, formaterTemps, lignesFinPartie
from moteur import evenements
from moteur.evenements import BusEvenements
from moteur.horloge import Horloge
from moteur.scenes import GestionnaireScenes
from view.gameView import GameView
from view.menuView import MenuView


class TouchesEnfoncees:
    """Remplace pygame.key.get_pressed : seules les touches données sont enfoncées"""

    def __init__(self, *touches):
        self.touches = set(touches)

    def __getitem__(self, touche):
        return touche in self.touches


# Tests d'intégration : une vraie partie (affichage factice), pilotée par le contrôleur et les scènes

class TestPartie(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        pygame.init()
        cls.ecran = pygame.display.set_mode(config.screenSize)

    @classmethod
    def tearDownClass(cls):
        pygame.quit()

    def setUp(self):
        self.bus = BusEvenements()
        self.horloge = Horloge()
        self.vue = GameView(self.ecran, [], tailleRenduCase=config.tailleCaseRendu)
        self.vue.abonner(self.bus)
        self.jeu = GameController(self.vue, self.bus, self.horloge)
        self.jeu.initialiserVariable(0, graine=42)
        self.recus = []

    def ecouter(self, nom):
        self.bus.abonner(nom, lambda **donnees: self.recus.append((nom, donnees)))

    def test_une_image_de_jeu_sans_erreur(self):
        self.assertEqual(self.jeu.updateJeu(1 / 60), "jeu")
        self.jeu.dessiner()

    def test_victoire_detectee_sans_evenement_clavier(self):
        # avant : la sortie n'était testée que quand un événement pygame arrivait
        self.ecouter(evenements.VICTOIRE)
        self.jeu.recupJoueur().aCle = True
        self.jeu.recupJoueur().setPosition(self.jeu.recupFin().getPosition())

        self.assertEqual(self.jeu.updateJeu(1 / 60), "finVictoire")
        self.assertEqual(self.recus[0][0], evenements.VICTOIRE)
        self.assertEqual(self.recus[0][1]["statistiques"]["graine"], 42)

    def test_defaite(self):
        self.ecouter(evenements.DEFAITE)
        self.jeu.recupJoueur().subirDegats(config.vieJoueur)

        self.assertEqual(self.jeu.updateJeu(1 / 60), "finDefaite")
        self.assertEqual(len(self.recus), 1)

    def test_tir_publie_un_evenement_et_cree_une_balle(self):
        self.ecouter(evenements.TIR)
        self.jeu.gererEvenement(pygame.event.Event(pygame.KEYDOWN, key=config.touches["Tirer"]))

        self.assertEqual(len(self.recus), 1)
        self.assertEqual(self.jeu.recupJoueur().munition_barillet, config.barrilet_capacity - 1)
        self.assertEqual(self.jeu.recupStatistiques()["tirs"], 1)

    def test_tir_secoue_la_camera(self):
        self.jeu.gererEvenement(pygame.event.Event(pygame.KEYDOWN, key=config.touches["Tirer"]))

        self.assertGreater(self.vue.recupCamera().recupTrauma(), 0)

    def test_dernier_tir_puis_vide(self):
        self.ecouter(evenements.DERNIER_TIR)
        self.ecouter(evenements.TIR_VIDE)
        for _ in range(config.barrilet_capacity + 1):
            self.jeu.gererEvenement(pygame.event.Event(pygame.KEYDOWN, key=config.touches["Tirer"]))

        self.assertEqual([nom for nom, _ in self.recus], [evenements.DERNIER_TIR, evenements.TIR_VIDE])

    def test_recharge_avance_avec_le_temps_de_jeu(self):
        self.ecouter(evenements.RECHARGE_FIN)
        joueur = self.jeu.recupJoueur()
        joueur.munition_barillet = 0
        self.jeu.gererEvenement(pygame.event.Event(pygame.KEYDOWN, key=config.touches["Recharger"]))

        for _ in range(int(config.temps_de_recharge * 60) + 2):
            self.jeu.updateJeu(1 / 60)

        self.assertEqual(joueur.munition_barillet, config.barrilet_capacity)
        self.assertEqual(len(self.recus), 1)

    def test_diagonale_meme_vitesse_que_tout_droit(self):
        # labyrinthe sans mur pour mesurer librement
        self.jeu._GameController__collision.murs = []
        joueur = self.jeu.recupJoueur()
        depart = joueur.getPosition()
        with patch("pygame.key.get_pressed", return_value=TouchesEnfoncees(config.touches["Droite"], config.touches["Bas"])):
            self.jeu.updateJeu(0.01)

        self.assertAlmostEqual(joueur.getPosition().distance_to(depart), config.vitesseJoueur * 0.01, places=6)

    def test_lampe_visee_avec_les_fleches(self):
        joueur = self.jeu.recupJoueur()
        with patch("pygame.key.get_pressed", return_value=TouchesEnfoncees(config.touches["Lampe gauche"])):
            for _ in range(60):
                self.jeu.updateJeu(1 / 60)

        self.assertAlmostEqual(joueur.directionVue.x, -1, places=5)
        self.assertAlmostEqual(joueur.directionVue.y, 0, places=5)

    def test_lampe_en_diagonale(self):
        joueur = self.jeu.recupJoueur()
        with patch("pygame.key.get_pressed", return_value=TouchesEnfoncees(config.touches["Lampe haut"], config.touches["Lampe droite"])):
            for _ in range(60):
                self.jeu.updateJeu(1 / 60)

        self.assertAlmostEqual(joueur.directionVue.angle_to(pygame.Vector2(1, -1)), 0, places=3)

    def test_lampe_garde_sa_direction_sans_fleche(self):
        joueur = self.jeu.recupJoueur()
        joueur.directionVue = pygame.Vector2(1, 0)
        self.jeu.updateJeu(1 / 60)

        self.assertEqual(joueur.directionVue, pygame.Vector2(1, 0))

    def test_les_fleches_ne_deplacent_pas_le_joueur(self):
        joueur = self.jeu.recupJoueur()
        depart = joueur.getPosition()
        with patch("pygame.key.get_pressed", return_value=TouchesEnfoncees(pygame.K_UP, pygame.K_DOWN, pygame.K_LEFT, pygame.K_RIGHT)):
            self.jeu.updateJeu(0.1)

        self.assertEqual(joueur.getPosition(), depart)

    def placerFantomeDevant(self, distance=1.5):
        """Couloir sans mur, un fantôme à droite du joueur, tous les autres monstres écartés"""
        from model.Ennemi import Fantome
        grille = self.jeu.recupLabyrinthe().grille
        for x in range(len(grille)):
            for y in range(len(grille[0])):
                grille[x][y] = config.caseVide
        self.jeu._GameController__collision.murs = []
        joueur = self.jeu.recupJoueur()
        joueur.setPosition(pygame.Vector2(4.5, 4.5))
        for ennemi in self.jeu.recupEnnemis():
            ennemi.setPosition(pygame.Vector2(-40, -40))
        fantome = Fantome(pygame.Vector2(4.5 + distance, 4.5))
        self.jeu.recupEnnemis().append(fantome)
        return joueur, fantome

    def test_fantome_fige_dans_la_lumiere(self):
        joueur, fantome = self.placerFantomeDevant()
        joueur.directionVue = pygame.Vector2(1, 0)
        depart = fantome.getPosition()
        for _ in range(30):
            self.jeu.updateJeu(1 / 60)

        self.assertEqual(fantome.getPosition(), depart)

    def test_fantome_avance_dans_le_noir(self):
        joueur, fantome = self.placerFantomeDevant()
        joueur.directionVue = pygame.Vector2(-1, 0)  # on lui tourne le dos
        depart = fantome.getPosition()
        for _ in range(30):
            self.jeu.updateJeu(1 / 60)

        self.assertLess(fantome.getPosition().x, depart.x)

    def test_fantome_avance_quand_la_lampe_s_eteint(self):
        joueur, fantome = self.placerFantomeDevant()
        joueur.directionVue = pygame.Vector2(1, 0)
        joueur.opacite = 0  # pile vide
        depart = fantome.getPosition()
        for _ in range(30):
            self.jeu.updateJeu(1 / 60)

        self.assertLess(fantome.getPosition().x, depart.x)

    def test_balle_repousse_le_monstre_et_fige_le_jeu(self):
        joueur, fantome = self.placerFantomeDevant(1.0)
        joueur.directionVue = pygame.Vector2(1, 0)
        self.jeu.gererEvenement(pygame.event.Event(pygame.KEYDOWN, key=config.touches["Tirer"]))
        for _ in range(20):
            if fantome.health < config.vieFantome:
                break
            self.jeu.updateJeu(1 / 60)
        self.assertLess(fantome.health, config.vieFantome)
        self.assertGreater(fantome.recul.x, 0)

        # arrêt sur impact : le monde ne bouge plus pendant une fraction de seconde
        position = fantome.getPosition()
        self.jeu.updateJeu(config.dureeArretImpact / 3)
        self.assertEqual(fantome.getPosition(), position)

    def test_la_lampe_decouvre_la_carte(self):
        memoire = self.jeu.recupMemoire()
        avant = memoire.proportionVue()
        joueur = self.jeu.recupJoueur()
        for angle in range(0, 360, 45):
            joueur.directionVue = pygame.Vector2(1, 0).rotate(angle)
            self.jeu.updateJeu(1 / 60)

        self.assertGreater(memoire.proportionVue(), 0)
        self.assertGreaterEqual(memoire.proportionVue(), avant)

    def test_rendu_complet_blesse_en_debug(self):
        joueur = self.jeu.recupJoueur()
        joueur.health = 10
        self.jeu.gererEvenement(pygame.event.Event(pygame.KEYDOWN, key=config.touches["Tirer"]))
        self.jeu.updateJeu(1 / 60)
        self.jeu.dessiner()
        config.debug = True
        try:
            self.jeu.dessiner()
        finally:
            config.debug = False

    def test_camera_suit_le_joueur(self):
        self.jeu._GameController__collision.murs = []
        joueur = self.jeu.recupJoueur()
        with patch("pygame.key.get_pressed", return_value=TouchesEnfoncees(config.touches["Droite"])):
            for _ in range(30):
                self.jeu.updateJeu(1 / 60)
        ecart = self.vue.recupCamera().recupPositionLissee() - joueur.getPosition()

        self.assertLess(ecart.length(), 0.5)


class TestScenesDuJeu(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        pygame.init()
        cls.ecran = pygame.display.set_mode(config.screenSize)

    @classmethod
    def tearDownClass(cls):
        pygame.quit()

    def setUp(self):
        self.horloge = Horloge()
        menu = MenuController(MenuView(self.ecran, None), None)
        self.jeu = GameController(GameView(self.ecran, [], tailleRenduCase=config.tailleCaseRendu),
                                  BusEvenements(), self.horloge)
        self.scenes = GestionnaireScenes()
        for nom in ("menu", "finVictoire"):
            self.scenes.enregistrer(SceneMenu(nom, menu))
        self.scenes.enregistrer(SceneJeu(self.jeu, menu, self.horloge))
        self.scenes.enregistrer(ScenePause(self.jeu, menu))
        self.scenes.changer("menu")

    def test_lancer_une_partie(self):
        self.scenes.changer("jeu")
        self.scenes.mettreAJour(1 / 60)
        self.scenes.dessiner()

        self.assertIsNotNone(self.jeu.recupJoueur())
        self.assertAlmostEqual(self.horloge.maintenant(), 1 / 60)

    def test_pause_fige_la_partie_et_la_conserve(self):
        self.scenes.changer("jeu")
        joueur = self.jeu.recupJoueur()
        self.scenes.mettreAJour(1 / 60)
        self.scenes.gererEvenement(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE))
        self.assertEqual(self.scenes.nomCourant(), "pause")

        self.scenes.mettreAJour(1)
        self.scenes.dessiner()
        self.assertAlmostEqual(self.horloge.maintenant(), 1 / 60)

        self.scenes.gererEvenement(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE))
        self.assertEqual(self.scenes.nomCourant(), "jeu")
        self.assertIs(self.jeu.recupJoueur(), joueur)

    def test_rejouer_cree_une_nouvelle_partie(self):
        self.scenes.changer("jeu")
        joueur = self.jeu.recupJoueur()
        self.scenes.changer("finVictoire")
        self.scenes.changer("jeu")

        self.assertIsNot(self.jeu.recupJoueur(), joueur)


class TestTournerVers(unittest.TestCase):

    def test_rotation_limitee(self):
        direction = tournerVers(pygame.Vector2(1, 0), pygame.Vector2(0, 1), 30)

        self.assertAlmostEqual(pygame.Vector2(1, 0).angle_to(direction), 30, places=4)

    def test_atteint_la_cible(self):
        self.assertEqual(tournerVers(pygame.Vector2(1, 0), pygame.Vector2(0, 1), 120), pygame.Vector2(0, 1))

    def test_tourne_du_cote_le_plus_court(self):
        # de la gauche vers le haut : 90° dans le sens horaire à l'écran, pas 270° dans l'autre
        direction = tournerVers(pygame.Vector2(-1, 0), pygame.Vector2(0, -1), 10)

        self.assertLess(direction.y, 0)


class TestTouchesParDefaut(unittest.TestCase):

    def test_deplacement_zqsd_et_lampe_aux_fleches(self):
        self.assertEqual([config.touches[a] for a in ("Haut", "Gauche", "Bas", "Droite")],
                         [pygame.K_z, pygame.K_q, pygame.K_s, pygame.K_d])
        self.assertEqual([config.touches[a] for a in ("Lampe haut", "Lampe gauche", "Lampe bas", "Lampe droite")],
                         [pygame.K_UP, pygame.K_LEFT, pygame.K_DOWN, pygame.K_RIGHT])

    def test_aucune_touche_en_double(self):
        self.assertEqual(len(set(config.touches.values())), len(config.touches))


class TestTexteFinDePartie(unittest.TestCase):

    def test_formater_temps(self):
        self.assertEqual(formaterTemps(125.37), "2:05.4")
        self.assertEqual(formaterTemps(0), "0:00.0")

    def test_lignes_avec_record(self):
        lignes = lignesFinPartie({"temps": 70, "tirs": 4, "touches": 3, "monstresTues": 1, "objets": 2, "graine": 7},
                                 record=65, nouveauRecord=False)

        self.assertIn("Record : 1:05.0", lignes[0])
        self.assertIn("75 %", lignes[1])
        self.assertIn("7", lignes[2])

    def test_nouveau_record_sans_tir(self):
        lignes = lignesFinPartie({"temps": 30}, record=None, nouveauRecord=True)

        self.assertIn("Nouveau record", lignes[0])
        self.assertIn("0 %", lignes[1])


if __name__ == "__main__":
    unittest.main()
