import os
import sys
import unittest

# Permet d'importer les modules du dossier src
sys.path.insert(0, os.path.abspath("src"))

from moteur.scenes import GestionnaireScenes, Scene


class SceneTest(Scene):
    """Scène qui note tout ce qui lui arrive"""

    def __init__(self, nom, journal, suivante=None):
        super().__init__(nom)
        self.journal = journal
        self.suivante = suivante or nom

    def entrer(self, depuis):
        self.journal.append(("entrer", self.nom, depuis))

    def quitter(self, vers):
        self.journal.append(("quitter", self.nom, vers))

    def gererEvenement(self, event):
        return event

    def mettreAJour(self, dt):
        return self.suivante

    def dessiner(self):
        self.journal.append(("dessiner", self.nom))


class TestGestionnaireScenes(unittest.TestCase):

    def setUp(self):
        self.journal = []
        self.scenes = GestionnaireScenes(dureeFondu=0.5)
        self.scenes.enregistrer(SceneTest("menu", self.journal))
        self.scenes.enregistrer(SceneTest("jeu", self.journal))

    def test_premiere_scene(self):
        self.scenes.changer("menu")

        self.assertEqual(self.scenes.nomCourant(), "menu")
        self.assertEqual(self.journal, [("entrer", "menu", None)])

    def test_transition_quitte_puis_entre(self):
        self.scenes.changer("menu")
        self.scenes.gererEvenement("jeu")  # la scène menu renvoie "jeu"

        self.assertEqual(self.scenes.nomCourant(), "jeu")
        self.assertEqual(self.journal[1:], [("quitter", "menu", "jeu"), ("entrer", "jeu", "menu")])

    def test_rester_dans_la_meme_scene_ne_fait_rien(self):
        self.scenes.changer("menu")
        self.scenes.mettreAJour(0.016)

        self.assertEqual(self.journal, [("entrer", "menu", None)])

    def test_mise_a_jour_peut_changer_de_scene(self):
        self.scenes.enregistrer(SceneTest("victoire", self.journal, suivante="menu"))
        self.scenes.changer("victoire")
        self.scenes.mettreAJour(0.016)

        self.assertEqual(self.scenes.nomCourant(), "menu")

    def test_quitter_arrete_le_jeu(self):
        self.scenes.changer("menu")
        self.scenes.gererEvenement("quitter")

        self.assertFalse(self.scenes.estEnCours())

    def test_scene_inconnue(self):
        with self.assertRaises(KeyError):
            self.scenes.changer("inventaire")

    def test_dessine_la_scene_courante(self):
        self.scenes.changer("jeu")
        self.scenes.dessiner()

        self.assertEqual(self.journal[-1], ("dessiner", "jeu"))

    def test_fondu_au_changement_puis_disparait(self):
        self.scenes.changer("menu")
        self.assertEqual(self.scenes.opaciteFondu(), 255)

        self.scenes.mettreAJour(0.25)
        self.assertEqual(self.scenes.opaciteFondu(), 127)

        self.scenes.mettreAJour(1)
        self.assertEqual(self.scenes.opaciteFondu(), 0)

    def test_pas_de_fondu_pour_une_scene_sans_fondu(self):
        pause = SceneTest("pause", self.journal)
        pause.fondu = False
        self.scenes.enregistrer(pause)
        self.scenes.changer("jeu")
        self.scenes.mettreAJour(1)
        self.scenes.changer("pause")
        self.assertEqual(self.scenes.opaciteFondu(), 0)

        # en sortant de la pause non plus
        self.scenes.changer("jeu")
        self.assertEqual(self.scenes.opaciteFondu(), 0)

    def test_observateur_prevenu(self):
        changements = []
        self.scenes.observer(lambda ancienne, nouvelle: changements.append((ancienne, nouvelle)))
        self.scenes.changer("menu")
        self.scenes.changer("jeu")

        self.assertEqual(changements, [(None, "menu"), ("menu", "jeu")])


if __name__ == "__main__":
    unittest.main()
