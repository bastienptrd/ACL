import os
import sys
import unittest
from unittest.mock import patch

import pygame

# Permet d'importer les modules du dossier src
sys.path.insert(0, os.path.abspath("src"))

import config
from controller.gameController import GameController
from model.chemin import CartesDistances
from model.Ennemi import (DEGUISE, EMERGENCE, FUITE, SOUS_TERRE, TRAQUE, Araignee, ContexteIA, FeuFollet, Fouisseur,
                          Mimique, nomType)
from model.phenomenes import Phenomenes
from model.Player import Player
from moteur import evenements
from moteur.evenements import BusEvenements
from moteur.horloge import Horloge
from view.gameView import GameView

M, V = config.caseMur, config.caseVide


def salle(largeur=9, hauteur=9):
    grille = [[M] * hauteur for _ in range(largeur)]
    for x in range(1, largeur - 1):
        for y in range(1, hauteur - 1):
            grille[x][y] = V
    return grille


def deuxSalles():
    """Deux salles séparées par un mur plein en x = 4"""
    grille = salle()
    for y in range(9):
        grille[4][y] = M
    return grille


class TouchesEnfoncees:
    def __init__(self, *touches):
        self.touches = set(touches)

    def __getitem__(self, touche):
        return touche in self.touches


class AvecAffichage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pygame.init()
        cls.ecran = pygame.display.set_mode(config.screenSize)

    def contexte(self, joueur, grille, eclaire=False, lampeEteinte=False):
        return ContexteIA(joueur, grille, CartesDistances(grille), lambda position: eclaire, lampeEteinte)


class TestMimique(AvecAffichage):

    def setUp(self):
        self.grille = salle()
        self.joueur = Player(pygame.Vector2(2.5, 4.5))
        self.mimique = Mimique(pygame.Vector2(6.5, 4.5))

    def test_deguisee_elle_ne_bouge_pas_et_se_tait(self):
        direction, vitesse = self.mimique.decider(self.contexte(self.joueur, self.grille), 1 / 60)

        self.assertEqual(self.mimique.etat, DEGUISE)
        self.assertEqual(vitesse, 0)
        self.assertTrue(self.mimique.estSilencieux())
        self.assertNotIn(self.mimique.recupererImage(), self.mimique.images)  # elle a l'air d'un objet

    def test_elle_se_jette_sur_qui_s_approche(self):
        self.joueur.setPosition(pygame.Vector2(6.0, 4.5))
        direction, vitesse = self.mimique.decider(self.contexte(self.joueur, self.grille), 1 / 60)

        self.assertEqual(self.mimique.etat, TRAQUE)
        self.assertEqual(vitesse, config.vitesseFrenesieMimique)
        self.assertEqual(self.mimique.consommerSignaux(), ["devoilee"])
        self.assertIn(self.mimique.recupererImage(), self.mimique.images)

    def test_une_balle_ou_un_flash_la_demasque(self):
        self.mimique.subirDegats(config.bullet_damage)
        self.assertEqual(self.mimique.etat, TRAQUE)

        autre = Mimique(pygame.Vector2(5.5, 5.5))
        autre.etourdir(1)
        self.assertEqual(autre.etat, TRAQUE)

    def test_elle_se_redeguise_sans_proie(self):
        grille = deuxSalles()
        mimique = Mimique(pygame.Vector2(6.5, 4.5))
        mimique.devoiler()
        contexte = self.contexte(Player(pygame.Vector2(2.5, 4.5)), grille)
        for _ in range(int((config.delaiRedeguisementMimique + 1) * 10)):
            mimique.decider(contexte, 0.1)

        self.assertEqual(mimique.etat, DEGUISE)


class TestFouisseur(AvecAffichage):

    def setUp(self):
        self.grille = deuxSalles()
        self.joueur = Player(pygame.Vector2(2.5, 4.5))
        self.fouisseur = Fouisseur(pygame.Vector2(6.5, 4.5))

    def test_sous_terre_il_est_invisible_et_intouchable(self):
        self.assertTrue(self.fouisseur.estCache())
        self.assertFalse(self.fouisseur.estTouchable())
        self.assertTrue(self.fouisseur.traverseMurs())
        self.assertFalse(self.fouisseur.attaqueAutorisee(self.contexte(self.joueur, self.grille)))

    def test_il_fonce_droit_a_travers_le_mur(self):
        direction, vitesse = self.fouisseur.decider(self.contexte(self.joueur, self.grille), 1 / 60)

        self.assertAlmostEqual(direction.x, -1)
        self.assertEqual(vitesse, config.vitesseFouisseur)

    def test_il_surgit_puis_replonge(self):
        self.fouisseur.setPosition(pygame.Vector2(2.9, 4.7))
        contexte = self.contexte(self.joueur, self.grille)
        self.fouisseur.decider(contexte, 1 / 60)
        self.assertEqual(self.fouisseur.etat, EMERGENCE)
        self.assertEqual(self.fouisseur.getPosition(), pygame.Vector2(2.5, 4.5))  # au centre de la case
        self.assertEqual(self.fouisseur.consommerSignaux(), ["emerge"])

        self.fouisseur.decider(contexte, config.dureeSurgissement + 0.01)
        self.assertNotIn(self.fouisseur.etat, (SOUS_TERRE, EMERGENCE))
        self.assertTrue(self.fouisseur.estTouchable())
        self.assertTrue(self.fouisseur.attaqueAutorisee(contexte))

        self.fouisseur.decider(contexte, config.dureeSurfaceFouisseur + 0.01)
        self.assertEqual(self.fouisseur.etat, SOUS_TERRE)
        self.assertEqual(self.fouisseur.consommerSignaux(), ["surgi", "plonge"])


class TestFeuFollet(AvecAffichage):

    def setUp(self):
        self.grille = salle()
        self.joueur = Player(pygame.Vector2(2.5, 4.5))
        self.follet = FeuFollet(pygame.Vector2(5.5, 4.5))

    def test_il_brille_et_les_balles_le_traversent(self):
        self.assertIsNotNone(self.follet.lueur())
        self.assertFalse(self.follet.estTouchable())

    def test_attire_par_les_lampes_allumees(self):
        direction, _ = self.follet.decider(self.contexte(self.joueur, self.grille), 1 / 60)
        self.assertEqual(self.follet.etat, TRAQUE)
        self.assertLess(direction.x, 0)

        self.follet.decider(self.contexte(self.joueur, self.grille, lampeEteinte=True), 1 / 60)
        self.assertNotEqual(self.follet.etat, TRAQUE)

    def test_il_vole_la_lumiere_et_s_enfuit(self):
        avant = self.joueur.opacite
        self.assertTrue(self.follet.attaque(self.joueur))

        self.assertEqual(self.joueur.health, self.joueur.healthMax)  # il ne blesse pas
        self.assertAlmostEqual(self.joueur.opacite, avant - config.volFeuFollet * config.opaciteMax)
        self.assertGreater(self.follet.lumiereVolee, 0)
        self.follet.decider(self.contexte(self.joueur, self.grille), 1 / 60)
        self.assertEqual(self.follet.etat, FUITE)


class TestPlanningPhenomenes(unittest.TestCase):

    def test_premier_phenomene_apres_le_delai(self):
        phenomenes = Phenomenes(0, graine=1)
        self.assertIsNone(phenomenes.mettreAJour(config.delaiPremierPhenomene[0] - 1))
        nom = phenomenes.mettreAJour(1.5)

        self.assertIn(nom, config.dureesPhenomenes)
        self.assertEqual(phenomenes.actif(), nom)
        phenomenes.mettreAJour(config.dureesPhenomenes[nom] + 0.1)
        self.assertIsNone(phenomenes.actif())

    def test_jamais_deux_fois_le_meme_de_suite(self):
        phenomenes = Phenomenes(2, graine=4)
        noms = []
        for _ in range(4000):
            nom = phenomenes.mettreAJour(0.1)
            if nom:
                noms.append(nom)
        self.assertGreater(len(noms), 5)
        self.assertTrue(all(a != b for a, b in zip(noms, noms[1:])))

    def test_effets(self):
        phenomenes = Phenomenes()
        phenomenes.declencher("luneDeSang")
        self.assertGreater(phenomenes.facteurVitesseMonstres(), 1)
        phenomenes.declencher("brume")
        self.assertLess(phenomenes.facteurPortee(), 1)
        phenomenes.declencher("vertige")
        self.assertTrue(phenomenes.commandesInversees())


class TestPhenomenesEnJeu(AvecAffichage):

    def setUp(self):
        self.bus = BusEvenements()
        self.vue = GameView(self.ecran, [], tailleRenduCase=config.tailleCaseRendu)
        self.vue.abonner(self.bus)
        self.jeu = GameController(self.vue, self.bus, Horloge())
        self.jeu.initialiserVariable(1, graine=12)
        for ennemi in self.jeu.recupEnnemis():
            ennemi.setPosition(pygame.Vector2(-40, -40))
        self.recus = []
        for nom in (evenements.PHENOMENE, evenements.MUR_EFFONDRE, evenements.MESSAGE):
            self.bus.abonner(nom, lambda nom=nom, **donnees: self.recus.append(nom))

    def test_panne_generale(self):
        self.jeu.declencherPhenomene("panne")
        self.jeu.updateJeu(1 / 60)

        self.assertTrue(self.jeu.recupJoueur().lampe.estCoupee())
        self.assertIn(evenements.PHENOMENE, self.recus)

    def test_seisme_ouvre_des_murs(self):
        grille = self.jeu.recupLabyrinthe().grille
        murs = sum(case == M for colonne in grille for case in colonne)
        self.jeu.declencherPhenomene("seisme")

        ouverts = self.jeu.recupMursOuverts()
        self.assertGreaterEqual(len(ouverts), config.mursSeisme[0])
        self.assertEqual(sum(case == M for colonne in grille for case in colonne), murs - len(ouverts))
        self.assertEqual(self.recus.count(evenements.MUR_EFFONDRE), len(ouverts))
        self.jeu.updateJeu(1 / 60)
        self.jeu.dessiner()

    def test_eclosion_et_aubaine(self):
        monstres, objets = len(self.jeu.recupEnnemis()), len(self.jeu.recupItems())
        self.jeu.declencherPhenomene("horde")
        self.jeu.declencherPhenomene("aubaine")

        nouveaux = self.jeu.recupEnnemis()[monstres:]
        self.assertEqual(len(nouveaux), config.araigneesParNid)
        self.assertTrue(all(isinstance(ennemi, Araignee) for ennemi in nouveaux))
        self.assertEqual(len(self.jeu.recupItems()), objets + config.objetsAubaine)

    def test_vertige_inverse_les_commandes(self):
        joueur = self.jeu.recupJoueur()
        self.jeu.declencherPhenomene("vertige")
        depart = joueur.getPosition()
        with patch("pygame.key.get_pressed", return_value=TouchesEnfoncees(config.touches["Droite"])):
            for _ in range(10):
                self.jeu.updateJeu(1 / 60)
        self.assertLessEqual(joueur.getPosition().x, depart.x)

    def test_chaque_phenomene_se_dessine(self):
        for nom in config.dureesPhenomenes:
            self.jeu.declencherPhenomene(nom)
            self.jeu.updateJeu(1 / 60)
            self.jeu.dessiner()

    def test_le_flash_dissipe_le_feu_follet_et_rend_la_lumiere(self):
        joueur = self.jeu.recupJoueur()
        follet = next(ennemi for ennemi in self.jeu.recupEnnemis() if isinstance(ennemi, FeuFollet))
        follet.setPosition(joueur.getPosition() + pygame.Vector2(0.3, 0))
        follet.attaque(joueur)
        apresVol = joueur.opacite
        self.assertTrue(self.jeu.flash())

        self.assertTrue(follet.estMort())
        self.assertGreater(joueur.opacite, apresVol - config.coutFlash * config.opaciteMax)

    def test_les_nouveaux_monstres_se_dessinent(self):
        joueur = self.jeu.recupJoueur()
        for k, ennemi in enumerate(e for e in self.jeu.recupEnnemis() if nomType(e) in ("Mimique", "Fouisseur", "FeuFollet")):
            ennemi.setPosition(joueur.getPosition() + pygame.Vector2(0.4 + 0.1 * k, 0))
        for _ in range(5):
            self.jeu.updateJeu(1 / 60)
            self.jeu.dessiner()


if __name__ == "__main__":
    unittest.main()
