import os
import sys
import unittest

import pygame

# Permet d'importer les modules du dossier src
sys.path.insert(0, os.path.abspath("src"))

import config
from model.Items import Items, TypeItem


class TestItems(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        pygame.init()
        pygame.display.set_mode((1, 1))

    @classmethod
    def tearDownClass(cls):
        pygame.quit()

    def setUp(self):
        self.bandage = Items(TypeItem.BANDAGE, pygame.Vector2(1.5, 1.5))

    def test_creation_des_trois_types(self):
        for type_item in [TypeItem.BANDAGE, TypeItem.PILE, TypeItem.MUNITION]:
            with self.subTest(type_item=type_item):
                item = Items(type_item, pygame.Vector2(1.5, 1.5))

                self.assertEqual(item.typeItem, type_item)

    def test_ramasse_apres_le_temps_de_ramassage(self):
        ramasse = self.bandage.mettreAJour(config.tempsRamassageItem, True)

        self.assertTrue(ramasse)

    def test_pas_ramasse_si_joueur_pas_dessus(self):
        ramasse = self.bandage.mettreAJour(config.tempsRamassageItem, False)

        self.assertFalse(ramasse)

    def test_progression_a_la_moitie(self):
        self.bandage.mettreAJour(config.tempsRamassageItem / 2, True)

        self.assertAlmostEqual(self.bandage.progression(), 0.5)


if __name__ == "__main__":
    unittest.main()