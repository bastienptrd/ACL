import os
import sys
import unittest

# Permet d'importer les modules du dossier src
sys.path.insert(0, os.path.abspath("src"))

from moteur.horloge import Horloge


class TestHorloge(unittest.TestCase):

    def setUp(self):
        self.horloge = Horloge(dtMax=0.05)

    def test_avance_du_temps_donne(self):
        dt = self.horloge.avancer(0.016)

        self.assertAlmostEqual(dt, 0.016)
        self.assertAlmostEqual(self.horloge.maintenant(), 0.016)

    def test_grand_saut_borne(self):
        # fenêtre déplacée pendant 2 secondes : on ne simule pas 2 secondes d'un coup
        dt = self.horloge.avancer(2)

        self.assertAlmostEqual(dt, 0.05)
        self.assertAlmostEqual(self.horloge.maintenant(), 0.05)

    def test_pause_fige_le_temps(self):
        self.horloge.avancer(0.01)
        self.horloge.mettreEnPause()
        dt = self.horloge.avancer(0.01)

        self.assertEqual(dt, 0)
        self.assertTrue(self.horloge.estEnPause())
        self.assertAlmostEqual(self.horloge.maintenant(), 0.01)

    def test_reprendre_apres_pause(self):
        self.horloge.mettreEnPause()
        self.horloge.reprendre()

        self.assertAlmostEqual(self.horloge.avancer(0.01), 0.01)

    def test_temps_negatif_ignore(self):
        self.assertEqual(self.horloge.avancer(-1), 0)

    def test_reinitialiser(self):
        self.horloge.avancer(0.03)
        self.horloge.mettreEnPause()
        self.horloge.reinitialiser()

        self.assertEqual(self.horloge.maintenant(), 0)
        self.assertFalse(self.horloge.estEnPause())


if __name__ == "__main__":
    unittest.main()
