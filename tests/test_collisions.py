import os
import sys
import unittest

import pygame

# Permet d'importer les modules du dossier src
sys.path.insert(0, os.path.abspath("src"))

import config
from model.Collision import Collisions


class TestCollisions(unittest.TestCase):

    def setUp(self):
        # un seul mur : un carre de 10 x 10 pixels place en (20, 20)
        self.collisions = Collisions([pygame.Rect(20, 20, 10, 10)])

    def test_murs_depuis_grille(self):
        grille = [[config.caseMur, config.caseVide],
                  [config.caseVide, config.caseObstacle]]

        self.collisions.murs_depuis_grille(grille, (10, 10))

        self.assertEqual(len(self.collisions.murs), 2)

    def test_touche_un_mur(self):
        self.assertTrue(self.collisions.touche_un_mur(pygame.Rect(25, 25, 4, 4)))

    def test_ne_touche_pas_de_mur(self):
        self.assertFalse(self.collisions.touche_un_mur(pygame.Rect(0, 0, 4, 4)))

    def test_bullet_touche_mur(self):
        self.assertTrue(self.collisions.bullet_touche_mur(pygame.Rect(22, 22, 2, 2)))

    def test_bullet_ne_touche_pas_mur(self):
        self.assertFalse(self.collisions.bullet_touche_mur(pygame.Rect(50, 50, 2, 2)))

    def test_deplacer_vers_la_droite_contre_un_mur(self):
        joueur = pygame.Rect(10, 22, 5, 5)

        self.collisions.deplacer(joueur, 10, 0)

        self.assertEqual(joueur.right, 20)

    def test_deplacer_vers_la_gauche_contre_un_mur(self):
        joueur = pygame.Rect(32, 22, 5, 5)

        self.collisions.deplacer(joueur, -10, 0)

        self.assertEqual(joueur.left, 30)

    def test_deplacer_vers_le_bas_contre_un_mur(self):
        joueur = pygame.Rect(22, 10, 5, 5)

        self.collisions.deplacer(joueur, 0, 10)

        self.assertEqual(joueur.bottom, 20)

    def test_deplacer_vers_le_haut_contre_un_mur(self):
        joueur = pygame.Rect(22, 32, 5, 5)

        self.collisions.deplacer(joueur, 0, -10)

        self.assertEqual(joueur.top, 30)


if __name__ == "__main__":
    unittest.main()