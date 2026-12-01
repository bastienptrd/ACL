import json
import os
import sys
import tempfile
import unittest
from unittest.mock import patch

import pygame

# Permet d'importer les modules du dossier src
sys.path.insert(0, os.path.abspath("src"))

import config
from moteur.sauvegarde import Sauvegarde


class TestSauvegarde(unittest.TestCase):

    def setUp(self):
        self.dossier = tempfile.TemporaryDirectory()
        self.chemin = os.path.join(self.dossier.name, "sous_dossier", "sauvegarde.json")
        self.sauvegarde = Sauvegarde(self.chemin)
        # Les tests modifient config : on la remet en état après chaque test
        self.configOrigine = {nom: getattr(config, nom) for nom in
                              ("volumeFond", "volumeClic", "intensiteSecousse", "pleinEcran", "tailleFenetre")}
        self.touchesOrigine = dict(config.touches)

    def tearDown(self):
        for nom, valeur in self.configOrigine.items():
            setattr(config, nom, valeur)
        config.touches.clear()
        config.touches.update(self.touchesOrigine)
        self.dossier.cleanup()

    def ecrireFichier(self, contenu):
        os.makedirs(os.path.dirname(self.chemin), exist_ok=True)
        with open(self.chemin, "w", encoding="utf-8") as fichier:
            fichier.write(contenu)

    def test_fichier_absent(self):
        self.assertFalse(self.sauvegarde.charger())
        self.assertEqual(self.sauvegarde.recupDifficulte(), 0)

    def test_aller_retour(self):
        self.sauvegarde.changeDifficulte(2)
        self.sauvegarde.enregistrerTemps(2, 83.456)
        self.sauvegarde.debloquer("sansTirer")
        self.assertTrue(self.sauvegarde.ecrire())

        relue = Sauvegarde(self.chemin)
        self.assertTrue(relue.charger())
        self.assertEqual(relue.recupDifficulte(), 2)
        self.assertEqual(relue.meilleurTemps(2), 83.46)
        self.assertTrue(relue.estDebloque("sansTirer"))

    def test_fichier_corrompu(self):
        self.ecrireFichier("{pas du json")

        self.assertFalse(self.sauvegarde.charger())
        self.assertEqual(self.sauvegarde.recupDifficulte(), 0)
        # l'ancien fichier est mis de côté, pas effacé
        self.assertTrue(os.path.exists(self.chemin + ".corrompu"))

    def test_valeurs_de_mauvais_type_ignorees(self):
        self.ecrireFichier(json.dumps({"parametres": {"volumeFond": "fort", "pleinEcran": 1},
                                       "progression": {"difficulte": 99}}))
        self.sauvegarde.charger()

        self.assertEqual(self.sauvegarde.donnees["parametres"]["volumeFond"], config.volumeFond)
        self.assertEqual(self.sauvegarde.donnees["parametres"]["pleinEcran"], config.pleinEcran)
        self.assertEqual(self.sauvegarde.recupDifficulte(), 0)

    def test_record(self):
        self.assertTrue(self.sauvegarde.enregistrerTemps(0, 60))
        self.assertFalse(self.sauvegarde.enregistrerTemps(0, 70))
        self.assertTrue(self.sauvegarde.enregistrerTemps(0, 50))

        self.assertEqual(self.sauvegarde.meilleurTemps(0), 50)
        self.assertIsNone(self.sauvegarde.meilleurTemps(1))

    def test_deblocage_une_seule_fois(self):
        self.assertTrue(self.sauvegarde.debloquer("speedrun"))
        self.assertFalse(self.sauvegarde.debloquer("speedrun"))

    def test_parametres_appliques_a_config(self):
        self.ecrireFichier(json.dumps({"version": 2, "parametres": {
            "volumeFond": 0.2, "volumeClic": 3, "intensiteSecousse": 0.0,
            "touches": {"Tirer": pygame.K_SPACE, "Inconnue": 5, "Recharger": "r"},
            "tailleFenetre": [800, 600]}}))
        self.sauvegarde.charger()
        self.sauvegarde.appliquerParametres()

        self.assertEqual(config.volumeFond, 0.2)
        self.assertEqual(config.volumeClic, 1)  # borné entre 0 et 1
        self.assertEqual(config.intensiteSecousse, 0)
        self.assertEqual(config.touches["Tirer"], pygame.K_SPACE)
        self.assertNotIn("Inconnue", config.touches)
        self.assertEqual(config.touches["Recharger"], self.touchesOrigine["Recharger"])
        self.assertEqual(config.tailleFenetre, (800, 600))

    def test_anciennes_touches_abandonnees(self):
        # version 1 : les flèches servaient à se déplacer, elles visent maintenant avec la lampe
        self.ecrireFichier(json.dumps({"version": 1, "parametres": {
            "volumeFond": 0.2, "touches": {"Haut": pygame.K_UP, "Tirer": pygame.K_SPACE}}}))
        self.sauvegarde.charger()
        self.sauvegarde.appliquerParametres()

        self.assertEqual(config.touches["Haut"], self.touchesOrigine["Haut"])
        self.assertEqual(config.touches["Tirer"], self.touchesOrigine["Tirer"])
        self.assertEqual(config.volumeFond, 0.2)  # le reste est conservé
        self.assertEqual(self.sauvegarde.donnees["version"], 2)

    def test_taille_fenetre_trop_petite_ignoree(self):
        with patch.object(config, "tailleFenetre", (1080, 720)):
            self.ecrireFichier(json.dumps({"parametres": {"tailleFenetre": [10, 10]}}))
            self.sauvegarde.charger()
            self.sauvegarde.appliquerParametres()

            self.assertEqual(config.tailleFenetre, (1080, 720))

    def test_memoriser_parametres(self):
        config.volumeFond = 0.3
        config.touches["Tirer"] = pygame.K_f
        self.sauvegarde.memoriserParametres()

        self.assertEqual(self.sauvegarde.donnees["parametres"]["volumeFond"], 0.3)
        self.assertEqual(self.sauvegarde.donnees["parametres"]["touches"]["Tirer"], pygame.K_f)


if __name__ == "__main__":
    unittest.main()
