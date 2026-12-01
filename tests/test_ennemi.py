import os
import sys
import unittest

import pygame

# Permet d'importer les modules du dossier src
sys.path.insert(0, os.path.abspath("src"))

import config
from model.Ennemi import Fantome, MonstreVert
from model.Player import Player


class TestEnnemi(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        pygame.init()
        pygame.display.set_mode((1, 1))

    @classmethod
    def tearDownClass(cls):
        pygame.quit()

    def setUp(self):
        self.fantome = Fantome(pygame.Vector2(1.5, 1.5))
        self.joueur = Player(pygame.Vector2(2, 1.5))

        # couloir horizontal : murs partout sauf en y = 1, de x = 1 a x = 6
        self.grille = [[config.caseMur for _ in range(3)] for _ in range(8)]
        for x in range(1, 7):
            self.grille[x][1] = config.caseVide

    def test_deplacement(self):
        self.fantome.move(pygame.Vector2(1, 0), 1)

        self.assertAlmostEqual(self.fantome.getPosition().x, 1.5 + config.vitesseFantome)

    def test_attaque_inflige_des_degats(self):
        self.fantome.attaque(self.joueur)

        self.assertEqual(self.joueur.health, config.vieJoueur - config.degatFantome)

    def test_pas_de_deuxieme_attaque_tout_de_suite(self):
        self.fantome.attaque(self.joueur)
        deuxieme_attaque = self.fantome.attaque(self.joueur)

        self.assertFalse(deuxieme_attaque)

    def test_attaque_possible_apres_le_temps_de_recharge(self):
        self.fantome.attaque(self.joueur)
        self.fantome.mettreAJour(config.tempsEntreDeuxAttaqueFantome / 2)
        self.assertFalse(self.fantome.peutAttaquer())

        self.fantome.mettreAJour(config.tempsEntreDeuxAttaqueFantome / 2)
        self.assertTrue(self.fantome.attaque(self.joueur))

    def test_recharge_figee_sans_temps_de_jeu(self):
        # pendant la pause, mettreAJour n'est pas appelé : le monstre ne récupère pas
        self.fantome.attaque(self.joueur)
        self.fantome.mettreAJour(0)

        self.assertFalse(self.fantome.peutAttaquer())

    def test_animation_suit_le_temps_de_jeu(self):
        premiere = self.fantome.recupererImage()
        self.fantome.mettreAJour(config.dureeImageEnnemi)

        self.assertIs(self.fantome.recupererImage(), self.fantome.images[1])
        self.assertIs(premiere, self.fantome.images[0])

    def test_voit_le_joueur(self):
        self.assertTrue(self.fantome.voit(self.joueur, self.grille))

    def test_ne_voit_pas_le_joueur_derriere_un_mur(self):
        monstre = MonstreVert(pygame.Vector2(1.5, 1.5))
        self.joueur.setPosition(pygame.Vector2(4.2, 1.5))
        self.grille[3][1] = config.caseMur

        self.assertFalse(monstre.voit(self.joueur, self.grille))

    def test_image_vivant(self):
        image = self.fantome.recupererImage()

        self.assertEqual(image.get_size(), config.tailleCharacter)

    def test_image_mort(self):
        self.fantome.subirDegats(config.vieFantome)

        image = self.fantome.recupererImage()

        self.assertIs(image, self.fantome._Entite__image)


if __name__ == "__main__":
    unittest.main()
    