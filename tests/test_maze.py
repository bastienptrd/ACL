import os
import sys
import unittest

# Permet d'importer les modules du dossier src
sys.path.insert(0, os.path.abspath("src"))

import config
from model.maze import Maze


class TestMaze(unittest.TestCase):

    def setUp(self):
        # graine fixee pour avoir toujours le meme labyrinthe
        self.labyrinthe = Maze(11, 11, graine=42)
        self.labyrinthe.creerLabyrinthe()

    # parametres

    def test_changer_taille(self):
        self.labyrinthe.changeTaille(7, 9)

        self.assertEqual(self.labyrinthe.recupTaille(), (7, 9))

    def test_changer_graine(self):
        labyrinthe = Maze(11, 11)

        labyrinthe.changeGraine(5)

        self.assertEqual(labyrinthe.recupGraine(), 5)

    def test_changer_debut_fin(self):
        self.labyrinthe.changeDebutFin((1, 3), (5, 5))

        self.assertEqual((self.labyrinthe.recupDebut(), self.labyrinthe.recupFin()), ((1, 3), (5, 5)))

    def test_changer_cases_apparition_ennemi(self):
        self.labyrinthe.changeCasesApparitionEnnemi([(1, 1)])

        self.assertEqual(self.labyrinthe.recupCasesApparitionEnnemi(), [(1, 1)])

    # generation

    def test_case_de_depart(self):
        self.assertEqual(self.labyrinthe.grille[1][1], config.caseDebut)

    def test_case_d_arrivee(self):
        self.assertEqual(self.labyrinthe.grille[9][9], config.caseFin)

    def test_meme_graine_meme_labyrinthe(self):
        autre = Maze(11, 11, graine=42)

        autre.creerLabyrinthe()

        self.assertEqual(autre.grille, self.labyrinthe.grille)

    # obstacles, ennemis et objets

    def test_remplacer_un_mur_par_un_obstacle(self):
        self.labyrinthe.remplacerMurObstacles(1)

        nombre = sum(case == config.caseObstacle for colonne in self.labyrinthe.grille for case in colonne)
        self.assertEqual(nombre, 1)

    def test_ajouter_apparition_ennemi(self):
        self.labyrinthe.ajouterApparitionEnnemi(1)

        self.assertEqual(len(self.labyrinthe.recupCasesApparitionEnnemi()), 1)

    def test_choisir_cases_items(self):
        cases = self.labyrinthe.choisirCaseItems(4)

        self.assertEqual(len(cases), 4)


if __name__ == "__main__":
    unittest.main()
