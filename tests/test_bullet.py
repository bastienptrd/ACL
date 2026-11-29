import os
import sys
import unittest

import pygame

# Permet d'importer les modules du dossier src
sys.path.insert(0, os.path.abspath("src"))

import config
from model.Bullet import Bullet
from model.Ennemi import Fantome


class TestBullet(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        pygame.init()
        pygame.display.set_mode((1, 1))

    @classmethod
    def tearDownClass(cls):
        pygame.quit()

    def setUp(self):
        self.balle = Bullet(pygame.Vector2(2, 2), pygame.Vector2(1, 0))

    def test_deplacer(self):
        self.balle.deplacer(1)

        self.assertAlmostEqual(self.balle.getPosition().x, 2 + config.vitesseBullet)

    def test_touche_ennemi(self):
        ennemi = Fantome(pygame.Vector2(2, 2))

        self.assertTrue(self.balle.toucheEnnemi(ennemi))


if __name__ == "__main__":
    unittest.main()