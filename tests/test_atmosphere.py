import math
import os
import sys
import unittest

import pygame

# Permet d'importer les modules du dossier src
sys.path.insert(0, os.path.abspath("src"))

import config
from model.decor import genererDecor
from model.lampe import Lampe
from model.maze import Maze
from model.memoireCarte import MemoireCarte
from model.Player import Player
from model.visibilite import estBloquant, lancerRayon, polygoneVisibilite
from moteur import evenements
from moteur.evenements import BusEvenements
from view.eclairage import Eclairage, degrade, degradeBlanc, desaturer
from view.effets import Effets
from view.particules import SystemeParticules
from view.postTraitement import PostTraitement

M, V = config.caseMur, config.caseVide


def couloir():
    """Couloir horizontal de x = 1 à 6 en y = 1, avec un mur en x = 4 si demandé"""
    grille = [[M for _ in range(3)] for _ in range(8)]
    for x in range(1, 7):
        grille[x][1] = V
    return grille


class TestVisibilite(unittest.TestCase):

    def test_rayon_arrete_par_le_mur(self):
        distance, mur = lancerRayon(couloir(), (1.5, 1.5), 0.0, 20)

        self.assertTrue(mur)
        self.assertAlmostEqual(distance, 5.5)

    def test_rayon_limite_par_la_portee(self):
        distance, mur = lancerRayon(couloir(), (1.5, 1.5), 0.0, 2)

        self.assertFalse(mur)
        self.assertEqual(distance, 2)

    def test_cases_vues(self):
        cases = set()
        lancerRayon(couloir(), (1.5, 1.5), 0.0, 20, cases)

        self.assertEqual(cases, {(x, 1) for x in range(1, 8)})

    def test_polygone_cone(self):
        points = polygoneVisibilite(couloir(), (1.5, 1.5), 0.0, math.pi / 2, 10, 3)

        self.assertEqual(points[0], (1.5, 1.5))
        self.assertEqual(len(points), 12)

    def test_polygone_complet_sans_origine(self):
        points = polygoneVisibilite(couloir(), (3.5, 1.5), 0.0, math.tau, 36, 3)

        self.assertEqual(len(points), 36)
        # vers le haut (rayon 9 : on part de -π), le mur est à 0.5 case
        haut = points[9]
        self.assertAlmostEqual(haut[1], 1.0, places=5)

    def test_penetration_eclaire_le_bord_du_mur(self):
        points = polygoneVisibilite(couloir(), (3.5, 1.5), -math.pi / 2, 0.01, 2, 3, penetration=0.2)

        self.assertAlmostEqual(points[1][1], 0.8, places=3)


class TestLampe(unittest.TestCase):

    def test_pleine_charge_jamais_coupee(self):
        lampe = Lampe(graine=1)
        for _ in range(600):
            intensite = lampe.mettreAJour(1 / 60, 1.0)
            self.assertGreater(intensite, 0.9)
            self.assertFalse(lampe.estCoupee())

    def test_pile_vide_eteinte(self):
        lampe = Lampe(graine=1)

        self.assertEqual(lampe.mettreAJour(1 / 60, 0), 0)
        self.assertTrue(lampe.estCoupee())

    def test_pile_faible_coupures(self):
        lampe = Lampe(graine=3)
        coupures = 0
        for _ in range(60 * 20):
            lampe.mettreAJour(1 / 60, 0.05)
            coupures += lampe.estCoupee()

        self.assertGreater(coupures, 0)
        self.assertLess(coupures, 60 * 20)

    def test_moins_lumineuse_quand_la_pile_baisse(self):
        pleine, faible = Lampe(graine=1), Lampe(graine=1)

        self.assertGreater(pleine.mettreAJour(0.01, 1), faible.mettreAJour(0.01, 0.5))


class TestMemoireCarte(unittest.TestCase):

    def test_marquer(self):
        memoire = MemoireCarte(4, 3)
        memoire.marquer([(1, 1), (1, 1), (9, 9), (-1, 0)])

        self.assertTrue(memoire.estVue(1, 1))
        self.assertFalse(memoire.estVue(0, 0))
        self.assertFalse(memoire.estVue(9, 9))
        self.assertAlmostEqual(memoire.proportionVue(), 1 / 12)


class TestDecor(unittest.TestCase):

    def setUp(self):
        self.labyrinthe = Maze(15, 15, graine=5)
        self.labyrinthe.creerLabyrinthe()
        self.grille = self.labyrinthe.grille

    def test_meme_graine_meme_decor(self):
        self.assertEqual(genererDecor(self.grille, 5, 2), genererDecor(self.grille, 5, 2))

    def test_torches_sur_les_murs_lumiere_dans_le_couloir(self):
        decor = genererDecor(self.grille, 5, 2)

        self.assertGreater(len(decor["torches"]), 0)
        self.assertLessEqual(len(decor["torches"]), config.nombreTorchesDifficulte[2])
        for torche in decor["torches"]:
            murX, murY = torche["mur"]
            self.assertTrue(estBloquant(self.grille[murX][murY]))
            lumiereX, lumiereY = torche["lumiere"]
            self.assertFalse(estBloquant(self.grille[int(lumiereX)][int(lumiereY)]))

    def test_pas_de_torche_au_depart(self):
        debutX, debutY = self.labyrinthe.recupDebut()
        for torche in genererDecor(self.grille, 5, 2)["torches"]:
            x, y = torche["lumiere"]
            self.assertGreaterEqual(abs(int(x) - debutX) + abs(int(y) - debutY), 3)

    def test_champignons_et_taches_au_sol(self):
        decor = genererDecor(self.grille, 5, 2)
        for champignon in decor["champignons"]:
            x, y = champignon["position"]
            self.assertFalse(estBloquant(self.grille[int(x)][int(y)]))
        for tache in decor["taches"]:
            self.assertFalse(estBloquant(self.grille[tache["case"][0]][tache["case"][1]]))


class TestJoueurEclaire(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        pygame.init()
        pygame.display.set_mode((1, 1))

    def setUp(self):
        self.grille = couloir()
        self.joueur = Player(pygame.Vector2(1.5, 1.5))
        self.joueur.directionVue = pygame.Vector2(1, 0)
        self.joueur.lampe.mettreAJour(0.01, 1)

    def test_devant_dans_le_faisceau(self):
        self.assertTrue(self.joueur.eclaire(pygame.Vector2(3.5, 1.5), self.grille))

    def test_derriere_pas_eclaire(self):
        self.joueur.setPosition(pygame.Vector2(4.5, 1.5))

        self.assertFalse(self.joueur.eclaire(pygame.Vector2(2.5, 1.5), self.grille))

    def test_derriere_un_mur(self):
        self.grille[3][1] = M

        self.assertFalse(self.joueur.eclaire(pygame.Vector2(4.5, 1.5), self.grille))

    def test_trop_loin(self):
        self.joueur.health = 1  # blessé : la lampe porte moins loin

        self.assertFalse(self.joueur.eclaire(pygame.Vector2(1.5 + config.porteeLampeMin + 0.5, 1.5), self.grille))

    def test_lampe_eteinte(self):
        self.joueur.lampe.mettreAJour(0.01, 0)

        self.assertFalse(self.joueur.eclaire(pygame.Vector2(2.5, 1.5), self.grille))


class TestEffets(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        pygame.init()
        pygame.display.set_mode((64, 64))

    def setUp(self):
        self.bus = BusEvenements()
        self.effets = Effets(graine=1)
        self.effets.abonner(self.bus)
        self.joueur = Player(pygame.Vector2(1.5, 1.5))

    def test_tir_eclair_et_particules(self):
        self.bus.publier(evenements.TIR, joueur=self.joueur, direction=pygame.Vector2(1, 0))

        self.assertEqual(len(self.effets.lumieres()), 1)
        self.assertGreater(self.effets.particules.nombre(), 0)

    def test_eclair_bref(self):
        self.bus.publier(evenements.TIR, joueur=self.joueur, direction=pygame.Vector2(1, 0))
        self.effets.mettreAJour(config.dureeFlashTir + 0.01)

        self.assertEqual(self.effets.lumieres(), [])

    def test_monstre_touche_flash_blanc(self):
        from model.Ennemi import Fantome
        fantome = Fantome(pygame.Vector2(2.5, 1.5))
        self.bus.publier(evenements.ENNEMI_TOUCHE, joueur=self.joueur, ennemi=fantome)
        self.assertAlmostEqual(self.effets.flashEnnemi(fantome), 1)

        self.effets.mettreAJour(config.dureeFlashEnnemi)
        self.assertEqual(self.effets.flashEnnemi(fantome), 0)

    def test_monstre_mort_laisse_une_tache(self):
        from model.Ennemi import MonstreVert
        self.bus.publier(evenements.ENNEMI_MORT, joueur=self.joueur, ennemi=MonstreVert(pygame.Vector2(2.5, 1.5)))

        self.assertEqual(len(self.effets.recupTaches()), 1)

    def test_coup_recu_aberration(self):
        self.bus.publier(evenements.JOUEUR_BLESSE, joueur=self.joueur, source=self.joueur)

        self.assertAlmostEqual(self.effets.aberration(), 1)

    def test_poussiere_dans_le_faisceau(self):
        polygone = [(1.5, 1.5), (3, 1), (3, 2)]
        self.effets.emettrePoussiere(1, polygone, 1)

        self.assertGreater(self.effets.particules.nombre(), 5)
        for p in self.effets.particules.recupParticules():
            self.assertTrue(1.5 <= p.x <= 3)


class TestParticules(unittest.TestCase):

    def test_disparaissent_apres_leur_vie(self):
        systeme = SystemeParticules()
        systeme.emettre(0, 0, 1, 0, 0.5, 0.1, (255, 255, 255))
        systeme.mettreAJour(0.25)
        self.assertEqual(systeme.nombre(), 1)
        self.assertAlmostEqual(systeme.recupParticules()[0].x, 0.25)

        systeme.mettreAJour(0.3)
        self.assertEqual(systeme.nombre(), 0)

    def test_nombre_limite(self):
        systeme = SystemeParticules(maximum=10)
        for i in range(25):
            systeme.emettre(i, 0, 0, 0, 1, 0.1, (255, 255, 255))

        self.assertEqual(systeme.nombre(), 10)
        self.assertEqual(systeme.recupParticules()[0].x, 15)  # les plus anciennes sont parties


class TestEclairage(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        pygame.init()
        pygame.display.set_mode((200, 100))

    def test_lumiere_limitee_au_polygone(self):
        eclairage = Eclairage(echelle=1)
        eclairage.commencer((200, 100), (0, 0, 0))
        # Lumière au centre, polygone ne couvrant que la moitié droite
        eclairage.ajouterMasquee((100, 50), [(100, 0), (200, 0), (200, 100), (100, 100)], 80, (255, 255, 255))
        carte = eclairage.recupCarte()

        self.assertGreater(carte.get_at((120, 50)).r, 100)
        self.assertEqual(carte.get_at((80, 50)).r, 0)

    def test_degrade_brillant_au_centre_noir_au_bord(self):
        texture = degrade(40, (255, 200, 100))

        self.assertGreater(texture.get_at((40, 40)).r, 200)
        self.assertEqual(texture.get_at((0, 0)).r, 0)

    def test_appliquer_assombrit_l_ecran(self):
        ecran = pygame.Surface((200, 100))
        ecran.fill((200, 200, 200))
        eclairage = Eclairage(echelle=0.5)
        eclairage.commencer((200, 100), (0, 0, 0))
        eclairage.appliquer(ecran)

        self.assertEqual(ecran.get_at((10, 10)).r, 0)


class TestEclairageCouleurs(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        pygame.init()
        pygame.display.set_mode((200, 100))

    def test_desaturer(self):
        self.assertEqual(desaturer((255, 0, 0), 0), (255, 0, 0))
        r, g, b = desaturer((255, 0, 0), 1)
        self.assertEqual(r, g)
        self.assertEqual(g, b)

    def test_degrade_blanc_mis_en_cache_par_taille_arrondie(self):
        self.assertIs(degradeBlanc(100), degradeBlanc(103))

    def test_couleur_et_intensite_appliquees_au_dessin(self):
        eclairage = Eclairage(echelle=1)
        eclairage.commencer((200, 100), (0, 0, 0))
        eclairage.ajouterRadiale((100, 50), 40, (255, 0, 0), 0.5)
        centre = eclairage.recupCarte().get_at((100, 50))

        self.assertGreater(centre.r, 100)
        self.assertLess(centre.r, 140)
        self.assertEqual(centre.g, 0)

    def test_teinter(self):
        eclairage = Eclairage(echelle=1)
        eclairage.commencer((200, 100), (200, 200, 200))
        eclairage.teinter((255, 0, 0))

        self.assertEqual(tuple(eclairage.recupCarte().get_at((5, 5)))[:3], (200, 0, 0))


class TestPostTraitement(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        pygame.init()
        pygame.display.set_mode((64, 64))

    def test_desaturation_seulement_blesse(self):
        self.assertEqual(PostTraitement.forceDesaturation(1), 0)
        self.assertGreater(PostTraitement.forceDesaturation(0.1), 0.5)

    def test_aberration_apres_un_coup(self):
        self.assertEqual(PostTraitement.forceAberration(1, 0), 0)
        self.assertEqual(PostTraitement.forceAberration(1, 1), 1)
        self.assertGreater(PostTraitement.forceAberration(0.05, 0), 0)

    def test_vignette_plus_sombre_quand_blesse(self):
        post = PostTraitement(graine=1)
        enForme = post.vignette((64, 32), 1).get_at((0, 0)).r
        blesse = post.vignette((64, 32), 0.1).get_at((0, 0)).r

        self.assertLess(blesse, enForme)
        self.assertEqual(post.vignette((64, 32), 1).get_at((32, 16)).r, 255)

    def test_pulsation_seulement_a_vie_tres_basse(self):
        post = PostTraitement(graine=1)
        battement = 1 / (4 * 1.6)  # sommet du sinus

        self.assertIsNone(post.pulsation((64, 32), 1, battement))
        rouge = post.pulsation((64, 32), 0.05, battement)
        bord = rouge.get_at((0, 0))
        self.assertEqual(bord.r, 255)
        self.assertLess(bord.g, 150)

    def test_appliquer_sans_erreur(self):
        ecran = pygame.Surface((300, 200))
        ecran.fill((120, 60, 30))
        PostTraitement(graine=1).appliquer(ecran, 0.1, 0.3, 1)


if __name__ == "__main__":
    unittest.main()
