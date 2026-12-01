import os
import sys
import unittest

# Permet d'importer les modules du dossier src
sys.path.insert(0, os.path.abspath("src"))

from moteur.evenements import BusEvenements


class TestBusEvenements(unittest.TestCase):

    def setUp(self):
        self.bus = BusEvenements()
        self.recus = []

    def test_abonne_recoit_les_donnees(self):
        self.bus.abonner("tir", lambda **donnees: self.recus.append(donnees))
        self.bus.publier("tir", munitions=3)

        self.assertEqual(self.recus, [{"munitions": 3}])

    def test_seul_le_bon_evenement_est_recu(self):
        self.bus.abonner("tir", lambda **donnees: self.recus.append("tir"))
        self.bus.publier("victoire")

        self.assertEqual(self.recus, [])

    def test_ordre_d_abonnement(self):
        self.bus.abonner("tir", lambda: self.recus.append(1))
        self.bus.abonner("tir", lambda: self.recus.append(2))
        self.bus.publier("tir")

        self.assertEqual(self.recus, [1, 2])

    def test_pas_de_double_abonnement(self):
        fonction = lambda: self.recus.append(1)
        self.bus.abonner("tir", fonction)
        self.bus.abonner("tir", fonction)
        self.bus.publier("tir")

        self.assertEqual(self.recus, [1])

    def test_desabonner(self):
        fonction = lambda: self.recus.append(1)
        self.bus.abonner("tir", fonction)
        self.bus.desabonner("tir", fonction)
        self.bus.publier("tir")

        self.assertEqual(self.recus, [])
        self.assertEqual(self.bus.nombreAbonnes("tir"), 0)

    def test_desabonnement_pendant_l_envoi(self):
        def uneFois():
            self.recus.append("une fois")
            self.bus.desabonner("tir", uneFois)

        self.bus.abonner("tir", uneFois)
        self.bus.abonner("tir", lambda: self.recus.append("toujours"))
        self.bus.publier("tir")
        self.bus.publier("tir")

        self.assertEqual(self.recus, ["une fois", "toujours", "toujours"])

    def test_vider(self):
        self.bus.abonner("tir", lambda: self.recus.append(1))
        self.bus.vider()
        self.bus.publier("tir")

        self.assertEqual(self.recus, [])


if __name__ == "__main__":
    unittest.main()
