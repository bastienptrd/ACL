import math
import os
import sys
import unittest

import pygame

# Permet d'importer les modules du dossier src
sys.path.insert(0, os.path.abspath("src"))

import config
from model.Character import Character


class TestCharacter(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        pygame.init()
        pygame.display.set_mode((1, 1))

    @classmethod
    def tearDownClass(cls):
        pygame.quit()

    def setUp(self):
        self.perso = Character("perso", 100, 1, pygame.Vector2(1.5, 1.5), config.player_img_path,
                               pygame.Rect(0, 0, 10, 10), pygame.Vector2(0, 1))

        # grille 5 x 5 avec des murs tout autour : les cases libres vont de 1 a 3
        self.grille = [[config.caseMur for _ in range(5)] for _ in range(5)]
        for x in range(1, 4):
            for y in range(1, 4):
                self.grille[x][y] = config.caseVide

    # tests sur la vie

    def test_subir_degats(self):
        self.perso.subirDegats(30)

        self.assertEqual(self.perso.health, 70)

    def test_est_mort(self):
        self.perso.subirDegats(100)

        self.assertTrue(self.perso.estMort())

    def test_reinitialiser_vie(self):
        self.perso.subirDegats(80)

        self.perso.reinitialiserVie()

        self.assertEqual(self.perso.health, 100)

    # tests sur le lancer de rayon

    def test_jeter_rayon_vers_la_droite(self):
        # le perso est en x = 1.5, le premier mur a droite commence en x = 4
        distance, x, y = self.perso.jeterRayon(self.grille, 0.0)

        self.assertAlmostEqual(distance, 2.5)

    def test_jeter_rayon_vers_le_bas(self):
        # le premier mur en bas commence en y = 4
        distance, x, y = self.perso.jeterRayon(self.grille, math.pi / 2)

        self.assertAlmostEqual(distance, 2.5)

    def test_jeter_rayon_vers_un_point(self):
        # on peut aussi donner un point a viser au lieu d'un angle
        distance, x, y = self.perso.jeterRayon(self.grille, pygame.Vector2(3.5, 1.5))

        self.assertAlmostEqual(distance, 2.5)


if __name__ == "__main__":
    unittest.main()