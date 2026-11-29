import os
import sys
import unittest

import pygame

# Permet d'importer les modules du dossier src
sys.path.insert(0, os.path.abspath("src"))

import config
from model.Entite import Entite


class TestEntite(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        pygame.init()
        pygame.display.set_mode((1, 1))

    @classmethod
    def tearDownClass(cls):
        pygame.quit()

    def setUp(self):
        self.entite = Entite("test", pygame.Vector2(2, 2), config.player_img_path, pygame.Rect(0, 0, 10, 10))

    def test_set_position(self):
        self.entite.setPosition(pygame.Vector2(5, 1))

        self.assertEqual(self.entite.getPosition(), pygame.Vector2(5, 1))

    def test_touche_entite(self):
        autre = Entite("autre", pygame.Vector2(2, 2), config.player_img_path, pygame.Rect(0, 0, 10, 10))

        self.assertTrue(self.entite.toucheEntite(autre))

    def test_ne_touche_pas_entite_eloignee(self):
        autre = Entite("autre", pygame.Vector2(6, 6), config.player_img_path, pygame.Rect(0, 0, 10, 10))

        self.assertFalse(self.entite.toucheEntite(autre))

    def test_recuperer_image(self):
        image = self.entite.recupererImage()

        self.assertIsInstance(image, pygame.Surface)


if __name__ == "__main__":
    unittest.main()