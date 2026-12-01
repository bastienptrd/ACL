import os
import sys
import unittest
from unittest.mock import patch

import pygame

# Permet d'importer les modules du dossier src
sys.path.insert(0, os.path.abspath("src"))

import config
from controller.gameController import GameController
from controller.scenesHistoire import ScenePreparation, SceneRecit, recitIntro, recitVictoire
from model.Bullet import Bullet
from model.campagne import LIBRE, Campagne
from model.chemin import CartesDistances
from model.Ennemi import Araignee, ContexteIA, Etranger, Fantome, Gardien, Goule, MonstreVert, Rat
from model.Items import Items, TypeItem
from model.Player import Player
from moteur import evenements
from moteur.evenements import BusEvenements
from moteur.horloge import Horloge
from view.gameView import GameView
from view.histoireView import HistoireView
from view.menuView import MenuView

V = config.caseVide


class TouchesEnfoncees:
    def __init__(self, *touches):
        self.touches = set(touches)

    def __getitem__(self, touche):
        return touche in self.touches


class AvecJeu(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pygame.init()
        cls.ecran = pygame.display.set_mode(config.screenSize)

    def creer(self, nombreJoueurs=1, classes=None, chapitre=None, tirAllie=False, difficulte=1):
        self.bus = BusEvenements()
        self.vue = GameView(self.ecran, [], tailleRenduCase=config.tailleCaseRendu)
        self.vue.abonner(self.bus)
        self.jeu = GameController(self.vue, self.bus, Horloge())
        self.jeu.initialiserVariable(difficulte, graine=5, nombreJoueurs=nombreJoueurs,
                                     mode="hote" if nombreJoueurs > 1 else "solo", classes=classes, chapitre=chapitre,
                                     tirAllie=tirAllie)
        self.recus = []
        return self.jeu

    def ecouter(self, *noms):
        for nom in noms:
            self.bus.abonner(nom, lambda nom=nom, **donnees: self.recus.append((nom, donnees)))

    def noms(self):
        return [nom for nom, _ in self.recus]

    def salleVide(self):
        """Tout le labyrinthe devient une grande salle, sans monstre"""
        grille = self.jeu.recupLabyrinthe().grille
        for x in range(1, len(grille) - 1):
            for y in range(1, len(grille[0]) - 1):
                grille[x][y] = V
        self.jeu._GameController__collision.murs = []
        self.jeu._GameController__cartes = CartesDistances(grille)
        self.jeu.recupEnnemis().clear()
        for index, joueur in enumerate(self.jeu.recupJoueurs()):
            joueur.setPosition(pygame.Vector2(4.5 + index * 0.4, 4.5))
            joueur.directionVue = pygame.Vector2(1, 0)

    def ajouter(self, classe, decalage):
        joueur = self.jeu.recupJoueur()
        monstre = classe(joueur.getPosition() + pygame.Vector2(decalage))
        self.jeu.recupEnnemis().append(monstre)
        return monstre

    def appuyer(self, action):
        self.jeu.gererEvenement(pygame.event.Event(pygame.KEYDOWN, key=config.touches[action]))

    def images(self, nombre, *touches):
        with patch("pygame.key.get_pressed", return_value=TouchesEnfoncees(*touches)):
            for _ in range(nombre):
                self.jeu.updateJeu(1 / 60)


class TestClasses(AvecJeu):

    def test_statistiques_des_classes(self):
        boxeur, coureur = Player(pygame.Vector2(), "boxeur"), Player(pygame.Vector2(), "coureur")
        self.assertEqual(boxeur.healthMax, config.classes["boxeur"]["vie"])
        self.assertEqual(boxeur.armeActuelle, "poings")
        self.assertGreater(coureur.speed, boxeur.speed)
        self.assertEqual(coureur.enduranceMax, config.classes["coureur"]["endurance"])
        self.assertEqual(Player(pygame.Vector2()).classe, "survivante")

    def test_uppercut_assomme_et_blesse(self):
        self.creer(classes=["boxeur"])
        self.salleVide()
        monstre = self.ajouter(MonstreVert, (0.8, 0))
        self.appuyer("Pouvoir")

        self.assertTrue(monstre.estEtourdi())
        self.assertLess(monstre.health, monstre.healthMax)
        self.appuyer("Pouvoir")
        self.assertGreater(self.jeu.recupJoueur().rechargePouvoir, 0)  # rechargement : rien de plus

    def test_darren_charme_un_monstre_qui_se_bat_pour_lui(self):
        self.creer(classes=["darren"])
        self.salleVide()
        self.ecouter(evenements.BULLE, evenements.MONSTRE_CHARME)
        charme = self.ajouter(MonstreVert, (1.5, 0))
        self.appuyer("Pouvoir")

        self.assertTrue(charme.estCharme())
        self.assertIn(evenements.BULLE, self.noms())
        victime = self.ajouter(Fantome, (1.5, 0.05))
        self.images(30)
        self.assertLess(victime.health, victime.healthMax)
        self.assertEqual(self.jeu.recupJoueur().health, self.jeu.recupJoueur().healthMax)  # il ne mord pas Darren

    def test_le_gardien_resiste_au_charme(self):
        self.assertFalse(Gardien(pygame.Vector2(3, 3)).charmer(None, 5))

    def test_second_souffle_du_coureur(self):
        self.creer(classes=["coureur"])
        self.salleVide()
        joueur = self.jeu.recupJoueur()
        depart = joueur.getPosition().x
        self.images(20, config.touches["Droite"])
        normal = joueur.getPosition().x - depart
        self.appuyer("Pouvoir")
        depart = joueur.getPosition().x
        self.images(20, config.touches["Droite"])

        self.assertAlmostEqual((joueur.getPosition().x - depart) / normal, config.multiplicateurSecondSouffle, places=1)
        self.assertEqual(self.jeu.recupBruits(), [])

    def test_trousse_de_la_medecin(self):
        self.creer(nombreJoueurs=2, classes=["medecin", "boxeur"])
        self.salleVide()
        medecin, allie = self.jeu.recupJoueurs()
        allie.health = 0
        medecin.health = 50
        self.appuyer("Pouvoir")

        self.assertGreater(allie.health, 0)
        self.assertGreater(medecin.health, 50)


class TestArmes(AvecJeu):

    def test_fusil_a_pompe_tire_une_gerbe(self):
        self.creer()
        joueur = self.jeu.recupJoueur()
        joueur.ajouterArme("fusilPompe")
        joueur.armeActuelle = "fusilPompe"
        self.appuyer("Tirer")

        self.assertEqual(len(self.jeu.recupBalles()), config.armes["fusilPompe"]["projectiles"])
        self.assertEqual(joueur.munition_barillet, config.armes["fusilPompe"]["capacite"] - 1)

    def test_mitraillette_automatique(self):
        self.creer()
        self.salleVide()
        joueur = self.jeu.recupJoueur()
        joueur.ajouterArme("mitraillette")
        joueur.armeActuelle = "mitraillette"
        self.images(30, config.touches["Tirer"])

        tirs = config.armes["mitraillette"]["capacite"] - joueur.munition_barillet
        self.assertGreaterEqual(tirs, 5)

    def test_arbalete_transperce(self):
        self.creer()
        self.salleVide()
        premier, second = self.ajouter(MonstreVert, (1, 0)), self.ajouter(MonstreVert, (2, 0))
        balle = Bullet(self.jeu.recupJoueur().getPosition(), pygame.Vector2(1, 0), "arbalete", self.jeu.recupJoueur())
        self.jeu.recupBalles().append(balle)
        self.images(40)

        self.assertLess(premier.health, premier.healthMax)
        self.assertLess(second.health, second.healthMax)

    def test_taser_etourdit_et_flammes_brulent(self):
        self.creer()
        self.salleVide()
        cible = self.ajouter(MonstreVert, (0.6, 0))
        joueur = self.jeu.recupJoueur()
        self.jeu.recupBalles().append(Bullet(joueur.getPosition(), pygame.Vector2(1, 0), "taser", joueur))
        self.images(10)
        self.assertTrue(cible.estEtourdi())

        brule = self.ajouter(Goule, (0.6, 0.0))
        self.jeu.recupBalles().append(Bullet(joueur.getPosition(), pygame.Vector2(1, 0), "lanceFlammes", joueur))
        self.images(10)
        vie = brule.health
        self.images(60)
        self.assertLess(brule.health, vie)  # elle brûle encore

    def test_coup_de_poing(self):
        self.creer(classes=["boxeur"])
        self.salleVide()
        monstre = self.ajouter(MonstreVert, (0.45, 0))
        self.appuyer("Tirer")

        self.assertEqual(monstre.health, monstre.healthMax - config.degatsPoingsBoxeur)

    def test_changer_d_arme_et_ramasser(self):
        self.creer()
        joueur = self.jeu.recupJoueur()
        joueur.appliquerItem(Items(TypeItem.ARME, pygame.Vector2(), "arbalete"))
        self.assertEqual(joueur.armeActuelle, "arbalete")
        self.appuyer("Arme suivante")
        self.assertEqual(joueur.armeActuelle, "revolver")
        joueur.armes["arbalete"][1] = 0
        joueur.appliquerItem(Items(TypeItem.MUNITION, pygame.Vector2()))
        self.assertEqual(joueur.armes["arbalete"][1], config.armes["arbalete"]["munitions"])


class TestReanimationEtTirAllie(AvecJeu):

    def test_relever_un_allie(self):
        self.creer(nombreJoueurs=2)
        self.salleVide()
        self.ecouter(evenements.JOUEUR_REANIME)
        joueurs = self.jeu.recupJoueurs()
        joueurs[1].health = 0
        self.images(int(config.tempsReanimation * 60) + 5)

        self.assertFalse(joueurs[1].estMort())
        self.assertIn(evenements.JOUEUR_REANIME, self.noms())

    def test_trop_tard_pour_relever(self):
        self.creer(nombreJoueurs=2)
        self.salleVide()
        joueurs = self.jeu.recupJoueurs()
        joueurs[1].health = 0
        joueurs[1].tempsATerre = config.tempsSaignement
        self.images(int(config.tempsReanimation * 60) + 5)

        self.assertTrue(joueurs[1].estMort())

    def test_tir_allie(self):
        for tirAllie in (False, True):
            self.creer(nombreJoueurs=2, tirAllie=tirAllie)
            self.salleVide()
            tireur, cible = self.jeu.recupJoueurs()
            cible.setPosition(tireur.getPosition() + pygame.Vector2(1.5, 0))
            self.appuyer("Tirer")
            self.images(40)
            self.assertEqual(cible.health < cible.healthMax, tirAllie)


class TestEcosysteme(AvecJeu):

    def contexte(self, joueur, monstres, cadavres=()):
        grille = [[config.caseMur] * 9] + [[config.caseMur] + [V] * 7 + [config.caseMur] for _ in range(7)] + [[config.caseMur] * 9]
        return ContexteIA(joueur, grille, CartesDistances(grille), lambda p: False, False, (), (), monstres, cadavres)

    def test_la_goule_ignore_les_joueurs_sauf_provoquee(self):
        joueur = Player(pygame.Vector2(2.5, 2.5))
        goule = Goule(pygame.Vector2(2.6, 2.5))
        contexte = self.contexte(joueur, [goule])
        self.assertFalse(goule.attaqueAutorisee(contexte))
        goule.subirDegats(5)
        self.assertTrue(goule.attaqueAutorisee(contexte))

    def test_la_goule_va_vers_les_cadavres(self):
        goule = Goule(pygame.Vector2(2.5, 2.5))
        goule.faim = 30
        goule.decider(self.contexte(Player(pygame.Vector2(7.5, 7.5)), [goule], [pygame.Vector2(5.5, 2.5)]), 1 / 60)
        self.assertEqual(goule.etat, "chasse")

    def test_un_rat_seul_fuit(self):
        joueur = Player(pygame.Vector2(3.5, 3.5))
        rat = Rat(pygame.Vector2(4.5, 3.5))
        direction, _ = rat.decider(self.contexte(joueur, [rat]), 1 / 60)
        self.assertGreater(direction.x, 0)

    def test_les_monstres_se_mangent_entre_eux(self):
        self.creer()
        self.salleVide()
        self.ecouter(evenements.COMBAT_MONSTRES)
        araignee = self.ajouter(Araignee, (3, 0))
        rat = self.ajouter(Rat, (3.05, 0))
        self.images(90)

        self.assertTrue(rat.estMort())
        self.assertIn(evenements.COMBAT_MONSTRES, self.noms())
        self.assertTrue(self.jeu.recupCadavres())

    def test_les_rats_se_reproduisent(self):
        self.creer()
        self.salleVide()
        self.ajouter(Rat, (4, 2))
        self.ajouter(Rat, (4, 2.1))
        self.images(int(config.intervalleNaissanceRats * 60) + 2)
        self.assertEqual(sum(isinstance(e, Rat) for e in self.jeu.recupEnnemis()), 3)


class TestHistoireEtMysteres(AvecJeu):

    def test_chapitre_du_gardien(self):
        self.creer(chapitre=4)
        self.assertFalse(any(item.typeItem == TypeItem.CLE for item in self.jeu.recupItems()))
        gardien = next(e for e in self.jeu.recupEnnemis() if isinstance(e, Gardien))
        gardien.subirDegats(gardien.healthMax * 0.5)
        self.assertEqual(gardien.consommerSignaux(), ["invocation"])
        self.jeu._GameController__blesser(self.jeu.recupJoueur(), gardien, gardien.health)
        self.assertTrue(any(item.typeItem == TypeItem.CLE for item in self.jeu.recupItems()))

    def test_l_etranger_laisse_une_rune(self):
        self.creer()
        self.salleVide()
        self.ecouter(evenements.RUNE_TROUVEE)
        etranger = self.ajouter(Etranger, (1.5, 0))
        etranger.rune = 2
        self.images(int(config.dureeRegardEtranger * 60) + 10)

        self.assertTrue(etranger.estMort())
        rune = next(item for item in self.jeu.recupItems() if item.typeItem == TypeItem.RUNE)
        self.jeu.recupJoueur().setPosition(rune.getPosition())
        self.images(60)
        self.assertIn(evenements.RUNE_TROUVEE, self.noms())

    def test_campagne(self):
        campagne = Campagne()
        self.assertEqual(campagne.choixPossibles(), [0, LIBRE])
        self.assertFalse(campagne.victoire())
        self.assertEqual((campagne.chapitre, campagne.chapitreMax), (1, 1))
        campagne.chapitre = campagne.chapitreMax = len(config.chapitres) - 1
        campagne.runes = set(range(config.nombreRunes))
        self.assertTrue(campagne.victoire())
        self.assertTrue(campagne.finSecreteVue)
        copie = Campagne()
        copie.importer(campagne.exporter())
        self.assertEqual(copie.exporter(), campagne.exporter())
        copie.importer({"chapitre": 99, "classe": "dragon", "runes": [1, "x", 42]})
        self.assertEqual((copie.chapitre, copie.runes), (0, {1}))

    def test_un_fragment_manquant_par_partie(self):
        campagne = Campagne()
        campagne.fragments = {0, 1}
        jeu = self.creer()
        jeu.definirCampagne(campagne)
        jeu.initialiserVariable(1, graine=9)
        fragments = [item.variante for item in jeu.recupItems() if item.typeItem == TypeItem.FRAGMENT]
        self.assertEqual(fragments, [2])

    def test_chaque_chapitre_se_joue_et_se_dessine(self):
        for chapitre in range(len(config.chapitres)):
            jeu = self.creer(chapitre=chapitre)
            for _ in range(5):
                jeu.updateJeu(1 / 60)
            jeu.dessiner()

    def test_ecrans_de_l_histoire(self):
        menu = MenuView(self.ecran, None)
        vue = HistoireView(menu, None)
        campagne = Campagne()
        preparation = ScenePreparation(campagne, vue, type("M", (), {"recupererDifficulte": lambda self: 1})())
        self.assertEqual(preparation.gererEvenement(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RIGHT, unicode="")), "preparation")
        self.assertEqual(campagne.classe, config.ordreClasses[1])
        preparation.dessiner()
        self.assertEqual(preparation.gererEvenement(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN, unicode="")), "recit")
        recit = SceneRecit(campagne, vue)
        recit.entrer("preparation")
        recit.dessiner()
        campagne.victoire()
        self.assertEqual(recitVictoire(campagne, 0, False)["suivante"], "jeu")
        self.assertIn("Chapitre 1", recitIntro(Campagne())["titre"])
        vue.dessinerJournal(campagne)


if __name__ == "__main__":
    unittest.main()
