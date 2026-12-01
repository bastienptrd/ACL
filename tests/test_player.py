
import math
import os
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import pygame

# Permet d'importer les modules du dossier src
sys.path.insert(0, os.path.abspath("src"))

import config
from model.Player import Player
from model.Items import TypeItem


class TestPlayer(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        pygame.init()
        pygame.display.set_mode((1, 1))

    @classmethod
    def tearDownClass(cls):
        pygame.quit()

    def setUp(self):
        self.joueur = Player(pygame.Vector2(2, 2))

    # tests sur deplacements

    def test_deplacement_droite(self):
        position_initiale = self.joueur.getPosition()
        self.joueur.move("right", 1)

        self.assertAlmostEqual(
            self.joueur.getPosition().x,
            position_initiale.x + self.joueur.speed
        )

    def test_deplacement_gauche(self):
        position_initiale = self.joueur.getPosition()
        self.joueur.move("left", 1)

        self.assertAlmostEqual(
            self.joueur.getPosition().x,
            position_initiale.x - self.joueur.speed
        )

    def test_deplacement_haut(self):
        position_initiale = self.joueur.getPosition()
        self.joueur.move("up", 1)

        self.assertAlmostEqual(
            self.joueur.getPosition().y,
            position_initiale.y - self.joueur.speed
        )

    def test_deplacement_bas(self):
        position_initiale = self.joueur.getPosition()
        self.joueur.move("down", 1)

        self.assertAlmostEqual(
            self.joueur.getPosition().y,
            position_initiale.y + self.joueur.speed
        )

    def test_direction_invalide(self):
        position_initiale = self.joueur.getPosition()
        self.joueur.move("diagonale", 1)

        self.assertEqual(self.joueur.getPosition(), position_initiale)

    def test_arreter(self):
        self.joueur.move("right", 1)
        self.joueur.arreter()

        self.assertFalse(self.joueur._Player__enMouvement)

    # tests sur opacité

    def test_diminution_opacite(self):
        self.joueur.mettreAJourOpacite(10)

        self.assertEqual(self.joueur.opacite, 234)

    def test_opacite_ne_diminue_pas_avant_10_secondes(self):
        self.joueur.mettreAJourOpacite(9)

        self.assertEqual(self.joueur.opacite, 244)

    def test_opacite_ne_diminue_qu_apres_10_secondes(self):
        self.joueur.mettreAJourOpacite(9)
        self.joueur.mettreAJourOpacite(1)

        self.assertEqual(self.joueur.opacite, 234)

    def test_opacite_ne_devient_pas_negative(self):
        self.joueur.opacite = 5

        self.joueur.mettreAJourOpacite(10)

        self.assertEqual(self.joueur.opacite, 0)

    def test_augmenter_opacite(self):
        self.joueur.opacite = 100

        self.joueur.augmenterOpacite()

        self.assertEqual(self.joueur.opacite, 200)

    def test_augmenter_opacite_ne_depasse_pas_maximum(self):
        self.joueur.opacite = 200

        self.joueur.augmenterOpacite()

        self.assertEqual(self.joueur.opacite, config.opaciteMax)

    # tests sur items

    def test_appliquer_bandage(self):
        self.joueur.health = 50
        item = SimpleNamespace(typeItem=TypeItem.BANDAGE)

        self.joueur.appliquerItem(item)

        self.assertEqual(self.joueur.health, 50 + config.soinBandage)

    def test_appliquer_bandage_ne_depasse_pas_vie_maximale(self):
        self.joueur.health = 95
        item = SimpleNamespace(typeItem=TypeItem.BANDAGE)

        self.joueur.appliquerItem(item)

        self.assertEqual(self.joueur.health, self.joueur.healthMax)

    def test_appliquer_pile(self):
        self.joueur.opacite = 100
        item = SimpleNamespace(typeItem=TypeItem.PILE)

        self.joueur.appliquerItem(item)

        self.assertEqual(self.joueur.opacite, 200)

    def test_appliquer_munition(self):
        self.joueur.munition_total = 5
        item = SimpleNamespace(typeItem=TypeItem.MUNITION)

        self.joueur.appliquerItem(item)

        self.assertEqual(
            self.joueur.munition_total,
            5 + config.nombreBallesAjouterItem
        )

    def test_appliquer_munition_ne_depasse_pas_maximum(self):
        self.joueur.munition_total = 17
        item = SimpleNamespace(typeItem=TypeItem.MUNITION)

        self.joueur.appliquerItem(item)

        self.assertEqual(
            self.joueur.munition_total,
            config.nombreMaxBalles
        )

    # bullets

    def test_recharger_chargeur(self):
        self.joueur.munition_barillet = 2
        self.joueur.munition_total = 10

        self.joueur.recharger()

        self.assertEqual(self.joueur.munition_barillet, 6)
        self.assertEqual(self.joueur.munition_total, 6)

    def test_recharger_avec_munitions_insuffisantes(self):
        self.joueur.munition_barillet = 2
        self.joueur.munition_total = 3

        self.joueur.recharger()

        self.assertEqual(self.joueur.munition_barillet, 5)
        self.assertEqual(self.joueur.munition_total, 0)

    def test_recharger_chargeur_deja_plein(self):
        self.joueur.munition_barillet = 6
        self.joueur.munition_total = 10

        self.joueur.recharger()

        self.assertEqual(self.joueur.munition_barillet, 6)
        self.assertEqual(self.joueur.munition_total, 10)

    # tests sur animation

    def test_recuperer_image(self):
        image = self.joueur.recupererImage()

        self.assertIsInstance(image, pygame.Surface)

    def test_envoyer_rayon_lampe_nombre_rayons(self):
        grille = [[0 for _ in range(5)] for _ in range(5)]

        with patch.object(self.joueur, "jeterRayon", return_value=(1, 2, 3)) as mock_rayon:
            resultat = self.joueur.envoyerRayonLampe(grille, 10, 1.0)

        self.assertEqual(len(resultat), 10)
        self.assertEqual(mock_rayon.call_count, 10)

    def test_envoyer_rayon_lampe_direction_droite(self):
        self.joueur.directionVue = pygame.Vector2(1, 0)
        grille = [[0 for _ in range(5)] for _ in range(5)]

        with patch.object(self.joueur, "jeterRayon", return_value=(1, 2, 3)) as mock_rayon:
            resultat = self.joueur.envoyerRayonLampe(grille, 10, 1.0)

        self.assertEqual(len(resultat), 10)
        self.assertEqual(mock_rayon.call_count, 10)

    def test_envoyer_rayon_lampe_direction_haut(self):
        self.joueur.directionVue = pygame.Vector2(0, -1)
        grille = [[0 for _ in range(5)] for _ in range(5)]

        with patch.object(self.joueur, "jeterRayon", return_value=(1, 2, 3)) as mock_rayon:
            self.joueur.envoyerRayonLampe(grille, 1, 0.0)

        # avec 1 seul rayon et fov = 0, le rayon part exactement vers le haut
        angle = mock_rayon.call_args.args[1]
        self.assertAlmostEqual(angle, -math.pi / 2)

    def test_envoyer_rayon_lampe_direction_bas(self):
        self.joueur.directionVue = pygame.Vector2(0, 1)
        grille = [[0 for _ in range(5)] for _ in range(5)]

        with patch.object(self.joueur, "jeterRayon", return_value=(1, 2, 3)) as mock_rayon:
            self.joueur.envoyerRayonLampe(grille, 1, 0.0)

        angle = mock_rayon.call_args.args[1]
        self.assertAlmostEqual(angle, math.pi / 2)

    def test_recuperer_image_en_mouvement(self):
        animation_droite = self.joueur._Player__animations["right"]

        self.joueur.move("right", 1)
        image = self.joueur.recupererImage()

        self.assertIs(image, animation_droite[1])

    def test_animation_avance_avec_le_temps_de_jeu(self):
        animation_droite = self.joueur._Player__animations["right"]
        self.joueur.move("right", 0.01)
        self.joueur.mettreAJourAnimation(config.dureeImageJoueur)

        self.assertIs(self.joueur.recupererImage(), animation_droite[2])

    def test_animation_figee_a_l_arret(self):
        animation_droite = self.joueur._Player__animations["right"]
        self.joueur.move("right", 0.01)
        self.joueur.arreter()
        self.joueur.mettreAJourAnimation(config.dureeImageJoueur)

        self.assertIs(self.joueur.recupererImage(), animation_droite[0])

    # tests sur le rechargement

    def test_recharge_prend_du_temps(self):
        self.joueur.munition_barillet = 0
        self.assertTrue(self.joueur.commencerRecharge())

        self.assertFalse(self.joueur.mettreAJourRecharge(config.temps_de_recharge / 2))
        self.assertEqual(self.joueur.munition_barillet, 0)
        self.assertAlmostEqual(self.joueur.progressionRecharge(), 0.5)

        self.assertTrue(self.joueur.mettreAJourRecharge(config.temps_de_recharge / 2))
        self.assertEqual(self.joueur.munition_barillet, config.barrilet_capacity)
        self.assertFalse(self.joueur.enRecharge())

    def test_pas_de_recharge_barillet_plein(self):
        self.assertFalse(self.joueur.commencerRecharge())

    def test_pas_de_recharge_sans_reserve(self):
        self.joueur.munition_barillet = 0
        self.joueur.munition_total = 0

        self.assertFalse(self.joueur.commencerRecharge())

    def test_recharge_pas_relancee_si_deja_en_cours(self):
        self.joueur.munition_barillet = 0
        self.joueur.commencerRecharge()
        self.joueur.mettreAJourRecharge(config.temps_de_recharge / 2)

        self.assertFalse(self.joueur.commencerRecharge())
        self.assertAlmostEqual(self.joueur.progressionRecharge(), 0.5)


if __name__ == "__main__":
    unittest.main()