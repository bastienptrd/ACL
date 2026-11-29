import os
import sys
import unittest

import pygame

# Permet d'importer les modules du dossier src
sys.path.insert(0, os.path.abspath("src"))

import config
from model.Bullet import Bullet
from model.Collision import Collisions
from model.Ennemi import Fantome
from model.Items import Items, TypeItem
from model.maze import Maze
from model.Player import Player


# Tests d'integration : plusieurs classes qui travaillent ensemble,
# comme dans gameController.py (sans affichage ni son)

class TestIntegration(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        pygame.init()
        pygame.display.set_mode((1, 1))

    @classmethod
    def tearDownClass(cls):
        pygame.quit()

    def setUp(self):
        self.joueur = Player(pygame.Vector2(1.5, 1.5))

    def test_joueur_ramasse_un_bandage_et_recupere_de_la_vie(self):
        self.joueur.health = 50
        bandage = Items(TypeItem.BANDAGE, pygame.Vector2(1.5, 1.5))

        if bandage.mettreAJour(config.tempsRamassageItem, bandage.toucheEntite(self.joueur)):
            self.joueur.appliquerItem(bandage)

        self.assertEqual(self.joueur.health, 50 + config.soinBandage)

    def test_balle_touche_un_ennemi_et_inflige_des_degats(self):
        fantome = Fantome(pygame.Vector2(2.5, 1.5))
        balle = Bullet(self.joueur.getPosition(), pygame.Vector2(1, 0))

        balle.deplacer(0.2)
        if balle.toucheEnnemi(fantome):
            fantome.subirDegats(balle.damage)

        self.assertEqual(fantome.health, config.vieFantome - config.bullet_damage)

    def test_joueur_ne_traverse_pas_le_mur(self):
        labyrinthe = Maze(11, 11, graine=42)
        labyrinthe.creerLabyrinthe()
        collisions = Collisions()
        collisions.murs_depuis_grille(labyrinthe.grille, config.tailleCaseRendu)
        ancienne_position = self.joueur.getPosition()

        # a gauche de la case de depart il y a toujours le mur du bord
        self.joueur.move("left", 0.5)
        if collisions.touche_un_mur(self.joueur.collisionRect):
            self.joueur.setPosition(ancienne_position)

        self.assertEqual(self.joueur.getPosition(), ancienne_position)

    def test_joueur_recupere_des_munitions_et_recharge(self):
        self.joueur.munition_barillet = 0
        self.joueur.munition_total = 0
        munitions = Items(TypeItem.MUNITION, pygame.Vector2(1.5, 1.5))

        if munitions.mettreAJour(config.tempsRamassageItem, munitions.toucheEntite(self.joueur)):
            self.joueur.appliquerItem(munitions)
        self.joueur.recharger()

        self.assertEqual(self.joueur.munition_barillet, config.nombreBallesAjouterItem)


if __name__ == "__main__":
    unittest.main()