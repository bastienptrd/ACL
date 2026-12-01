import os
import sys
import unittest
from unittest.mock import patch

import pygame

# Permet d'importer les modules du dossier src
sys.path.insert(0, os.path.abspath("src"))

import config
from view.camera import Camera


class TestCamera(unittest.TestCase):

    def setUp(self):
        self.camera = Camera(pygame.Vector2(0, 0), lissage=8, anticipation=0.5, graine=1)

    def test_placer(self):
        self.camera.placer(pygame.Vector2(3, 4))

        self.assertEqual(self.camera.recupPosition(), pygame.Vector2(3, 4))

    def test_rejoint_la_cible_a_l_arret(self):
        for _ in range(300):
            self.camera.suivre(pygame.Vector2(5, 2), pygame.Vector2(), 1 / 60)

        self.assertAlmostEqual(self.camera.recupPosition().x, 5, places=3)
        self.assertAlmostEqual(self.camera.recupPosition().y, 2, places=3)

    def test_lissage_ne_saute_pas(self):
        self.camera.suivre(pygame.Vector2(10, 0), pygame.Vector2(), 1 / 60)

        self.assertGreater(self.camera.recupPosition().x, 0)
        self.assertLess(self.camera.recupPosition().x, 10)

    def test_anticipe_dans_le_sens_du_mouvement(self):
        for _ in range(300):
            self.camera.suivre(pygame.Vector2(0, 0), pygame.Vector2(1, 0), 1 / 60)

        self.assertAlmostEqual(self.camera.recupPosition().x, 0.5, places=3)

    def test_independant_du_nombre_d_images(self):
        rapide = Camera(pygame.Vector2(0, 0), lissage=8, anticipation=0)
        lente = Camera(pygame.Vector2(0, 0), lissage=8, anticipation=0)
        for _ in range(60):
            rapide.suivre(pygame.Vector2(4, 0), pygame.Vector2(), 1 / 60)
        for _ in range(30):
            lente.suivre(pygame.Vector2(4, 0), pygame.Vector2(), 1 / 30)

        self.assertAlmostEqual(rapide.recupPosition().x, lente.recupPosition().x, places=6)

    def test_secousse_decale_puis_s_arrete(self):
        self.camera.secouer(1)
        self.camera.suivre(pygame.Vector2(), pygame.Vector2(), 1 / 60)
        self.assertNotEqual(self.camera.recupPosition(), self.camera.recupPositionLissee())

        for _ in range(600):
            self.camera.suivre(pygame.Vector2(), pygame.Vector2(), 1 / 60)
        self.assertEqual(self.camera.recupTrauma(), 0)
        self.assertEqual(self.camera.recupPosition(), self.camera.recupPositionLissee())

    def test_secousse_bornee(self):
        self.camera.secouer(5)

        self.assertEqual(self.camera.recupTrauma(), 1)

    def test_secousses_desactivees(self):
        with patch.object(config, "intensiteSecousse", 0):
            self.camera.secouer(1)
            self.camera.suivre(pygame.Vector2(), pygame.Vector2(), 1 / 60)

        self.assertEqual(self.camera.recupPosition(), self.camera.recupPositionLissee())


if __name__ == "__main__":
    unittest.main()
