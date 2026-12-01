import math
import os
import sys
import unittest
from unittest.mock import patch

import pygame

# Permet d'importer les modules du dossier src
sys.path.insert(0, os.path.abspath("src"))

import config
from controller.gameController import GameController
from model.chemin import CartesDistances, champDistances, prochaineCase
from model.Ennemi import (CHARGE, ENQUETE, FIGE, FUITE, GARDE, PREPARATION, TRAQUE, Araignee, ContexteIA, Fantome,
                          Hurleur, MonstreVert, Rodeur)
from model.Items import Items, TypeItem
from model.maze import Maze
from model.objetsLances import ObjetLance
from model.Player import Player
from moteur import evenements
from moteur.evenements import BusEvenements
from moteur.horloge import Horloge
from view.gameView import GameView

M, V = config.caseMur, config.caseVide


def salle(largeur=9, hauteur=9):
    """Grande salle vide entourée de murs"""
    grille = [[M] * hauteur for _ in range(largeur)]
    for x in range(1, largeur - 1):
        for y in range(1, hauteur - 1):
            grille[x][y] = V
    return grille


def enL():
    """Couloir en L : de (1,1) vers la droite jusqu'à (5,1), puis vers le bas jusqu'à (5,5)"""
    grille = [[M] * 7 for _ in range(7)]
    for x in range(1, 6):
        grille[x][1] = V
    for y in range(1, 6):
        grille[5][y] = V
    return grille


class TouchesEnfoncees:
    def __init__(self, *touches):
        self.touches = set(touches)

    def __getitem__(self, touche):
        return touche in self.touches


class AvecAffichage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pygame.init()
        cls.ecran = pygame.display.set_mode(config.screenSize)


class TestChemin(unittest.TestCase):

    def test_distances_en_suivant_les_couloirs(self):
        champ = champDistances(enL(), (1, 1))

        self.assertEqual(champ[5][1], 4)
        self.assertEqual(champ[5][5], 8)
        self.assertEqual(champ[0][0], -1)  # mur

    def test_prochaine_case_contourne_le_coin(self):
        champ = champDistances(enL(), (5, 5))

        self.assertEqual(prochaineCase(champ, (5, 1)), (5, 2))
        self.assertEqual(prochaineCase(champ, (3, 1)), (4, 1))
        self.assertIsNone(prochaineCase(champ, (5, 5)))

    def test_fuir(self):
        champ = champDistances(enL(), (5, 5))

        self.assertEqual(prochaineCase(champ, (5, 3), fuir=True), (5, 2))

    def test_cache(self):
        cartes = CartesDistances(enL())

        self.assertIs(cartes.depuis((1.4, 1.7)), cartes.depuis((1, 1)))


class TestBoucles(unittest.TestCase):

    def test_ouvrir_boucles(self):
        labyrinthe = Maze(15, 15, graine=3)
        labyrinthe.creerLabyrinthe()
        murs = sum(case == M for colonne in labyrinthe.grille for case in colonne)
        ouverts = labyrinthe.ouvrirBoucles(5)

        self.assertEqual(ouverts, 5)
        self.assertEqual(sum(case == M for colonne in labyrinthe.grille for case in colonne), murs - 5)
        # le bord reste fermé
        self.assertTrue(all(labyrinthe.grille[x][0] == M for x in range(15)))


class TestObjetsEtJoueur(AvecAffichage):

    def setUp(self):
        self.joueur = Player(pygame.Vector2(1.5, 1.5))

    def test_cle_ramassee_vite(self):
        cle = Items(TypeItem.CLE, pygame.Vector2(1.5, 1.5))

        self.assertTrue(cle.mettreAJour(config.tempsRamassageParType["cle"], True))
        self.joueur.appliquerItem(cle)
        self.assertTrue(self.joueur.aCle)

    def test_fusee_et_leurre_dans_l_inventaire(self):
        self.joueur.appliquerItem(Items(TypeItem.FUSEE, pygame.Vector2(1.5, 1.5)))
        self.joueur.appliquerItem(Items(TypeItem.LEURRE, pygame.Vector2(1.5, 1.5)))

        self.assertEqual(self.joueur.fusees, config.fuseesDepart + 1)
        self.assertEqual(self.joueur.leurres, config.leurresDepart + 1)

    def test_endurance_course_et_essoufflement(self):
        for _ in range(10 * 60):
            self.joueur.mettreAJourEndurance(1 / 60, True)
        self.assertEqual(self.joueur.endurance, 0)
        self.assertTrue(self.joueur.estEssouffle())
        self.assertFalse(self.joueur.peutCourir())

        # Repos : l'endurance remonte, et on peut recourir une fois le seuil atteint
        for _ in range(4 * 60):
            self.joueur.mettreAJourEndurance(1 / 60, False)
        self.assertGreaterEqual(self.joueur.endurance, config.enduranceMinCourse)
        self.assertTrue(self.joueur.peutCourir())

    def test_flash_consomme_la_pile_et_se_recharge(self):
        charge = self.joueur.chargeLampe()
        self.assertTrue(self.joueur.flasher())
        self.assertAlmostEqual(self.joueur.chargeLampe(), charge - config.coutFlash, places=2)
        self.assertFalse(self.joueur.flasher())

        self.joueur.mettreAJourPouvoirs(config.rechargeFlash)
        self.assertTrue(self.joueur.peutFlasher())

    def test_pas_de_flash_sans_pile(self):
        self.joueur.opacite = 0

        self.assertFalse(self.joueur.flasher())

    def test_objet_lance_glisse_et_s_arrete_contre_le_mur(self):
        objet = ObjetLance("fusee", pygame.Vector2(2.5, 1.5), pygame.Vector2(1, 0))
        grille = enL()
        for _ in range(5 * 60):
            objet.mettreAJour(1 / 60, grille)

        self.assertFalse(objet.estEnMouvement())
        self.assertLess(objet.position.x, 6)  # jamais dans le mur
        self.assertGreater(objet.position.x, 2.5)

    def test_leurre_fait_du_bruit_regulierement_puis_s_eteint(self):
        objet = ObjetLance("leurre", pygame.Vector2(1.5, 1.5), pygame.Vector2())
        bruits = sum(objet.mettreAJour(0.1, salle()) for _ in range(int(config.dureeLeurre * 10) + 5))

        self.assertGreaterEqual(bruits, config.dureeLeurre / config.intervalleBruitLeurre - 1)
        self.assertFalse(objet.estActif())


class TestIA(AvecAffichage):

    def setUp(self):
        self.grille = salle()
        self.cartes = CartesDistances(self.grille)
        self.joueur = Player(pygame.Vector2(2.5, 4.5))

    def contexte(self, eclaire=False, lampeEteinte=False, bruits=(), fusees=()):
        return ContexteIA(self.joueur, self.grille, self.cartes, lambda position: eclaire, lampeEteinte, bruits, fusees)

    def test_fantome_fige_dans_la_lumiere(self):
        fantome = Fantome(pygame.Vector2(4.5, 4.5))
        direction, vitesse = fantome.decider(self.contexte(eclaire=True), 1 / 60)

        self.assertEqual(vitesse, 0)
        self.assertEqual(fantome.etat, FIGE)

    def test_fantome_traque_dans_le_noir(self):
        fantome = Fantome(pygame.Vector2(4.5, 4.5))
        direction, vitesse = fantome.decider(self.contexte(), 1 / 60)

        self.assertEqual(fantome.etat, TRAQUE)
        self.assertLess(direction.x, 0)

    def test_monstre_vert_enquete_sur_un_bruit(self):
        monstre = MonstreVert(pygame.Vector2(7.5, 7.5))
        monstre.distanceVue = 0  # ne voit rien
        monstre.decider(self.contexte(bruits=[(pygame.Vector2(7.5, 2.5), 6)]), 1 / 60)

        self.assertEqual(monstre.etat, ENQUETE)
        self.assertEqual(monstre.cibleEnquete, pygame.Vector2(7.5, 2.5))

    def test_fantome_sourd(self):
        fantome = Fantome(pygame.Vector2(7.5, 7.5))
        fantome.distanceVue = 0
        fantome.decider(self.contexte(bruits=[(pygame.Vector2(7.5, 6.5), 10)]), 1 / 60)

        self.assertNotEqual(fantome.etat, ENQUETE)

    def test_rodeur_charge_quand_la_lampe_s_eteint(self):
        rodeur = Rodeur(pygame.Vector2(6.5, 4.5))
        direction, vitesse = rodeur.decider(self.contexte(lampeEteinte=True), 1 / 60)

        self.assertEqual(rodeur.etat, CHARGE)
        self.assertEqual(vitesse, config.vitesseChargeRodeur)

    def test_rodeur_fuit_la_lumiere_et_n_attaque_pas(self):
        rodeur = Rodeur(pygame.Vector2(6.5, 4.5))
        contexte = self.contexte(eclaire=True)
        direction, _ = rodeur.decider(contexte, 1 / 60)

        self.assertEqual(rodeur.etat, FUITE)
        self.assertGreaterEqual(direction.x, 0)
        self.assertFalse(rodeur.attaqueAutorisee(contexte))

    def test_rodeur_garde_ses_distances(self):
        rodeur = Rodeur(pygame.Vector2(6.5, 4.5))  # 4 cases de marche : dans sa zone d'attente
        direction, vitesse = rodeur.decider(self.contexte(), 1 / 60)

        self.assertEqual(rodeur.etat, GARDE)
        self.assertEqual(vitesse, 0)

    def test_hurleur_prepare_son_cri_puis_crie_une_seule_fois(self):
        hurleur = Hurleur(pygame.Vector2(4.5, 4.5))
        contexte = self.contexte(eclaire=True)
        hurleur.decider(contexte, 1 / 60)
        self.assertEqual(hurleur.etat, PREPARATION)

        hurleur.decider(contexte, config.dureePreparationCri)
        self.assertTrue(hurleur.consommerCri())
        self.assertFalse(hurleur.consommerCri())

    def test_flash_interrompt_le_cri(self):
        hurleur = Hurleur(pygame.Vector2(4.5, 4.5))
        hurleur.decider(self.contexte(eclaire=True), 1 / 60)
        hurleur.etourdir(1)
        hurleur.decider(self.contexte(eclaire=True), config.dureePreparationCri)

        self.assertFalse(hurleur.consommerCri())

    def test_araignee_fuit_la_fusee(self):
        araignee = Araignee(pygame.Vector2(4.5, 4.5))
        direction, _ = araignee.decider(self.contexte(fusees=[pygame.Vector2(3.5, 4.5)]), 1 / 60)

        self.assertEqual(araignee.etat, FUITE)
        self.assertGreater(direction.x, 0)

    def test_etourdi_ne_bouge_ni_n_attaque(self):
        fantome = Fantome(pygame.Vector2(4.5, 4.5))
        fantome.etourdir(1)

        self.assertEqual(fantome.decider(self.contexte(), 1 / 60)[1], 0)
        self.assertFalse(fantome.peutAttaquer())
        fantome.mettreAJour(1)
        self.assertTrue(fantome.peutAttaquer())

    def test_suit_les_couloirs(self):
        grille = enL()
        self.joueur.setPosition(pygame.Vector2(5.5, 5.5))
        monstre = MonstreVert(pygame.Vector2(1.5, 1.5))
        contexte = ContexteIA(self.joueur, grille, CartesDistances(grille))
        direction = monstre._aller(contexte, self.joueur.getPosition())

        # La ligne droite traverserait le mur : il part d'abord vers la droite
        self.assertAlmostEqual(direction.x, 1)


class TestPartieEtendue(AvecAffichage):

    def setUp(self):
        self.bus = BusEvenements()
        self.vue = GameView(self.ecran, [], tailleRenduCase=config.tailleCaseRendu)
        self.vue.abonner(self.bus)
        self.jeu = GameController(self.vue, self.bus, Horloge())
        self.jeu.initialiserVariable(2, graine=21)
        self.recus = []

    def ecouter(self, *noms):
        for nom in noms:
            self.bus.abonner(nom, lambda nom=nom, **donnees: self.recus.append((nom, donnees)))

    def noms(self):
        return [nom for nom, _ in self.recus]

    def ecarterMonstres(self):
        for ennemi in self.jeu.recupEnnemis():
            ennemi.setPosition(pygame.Vector2(-40, -40))

    def test_composition_des_monstres(self):
        composition = config.compositionMonstresDifficulte[2]
        attendus = sum(composition.values()) + composition["Araignee"] * (config.araigneesParNid - 1)
        attendus += 4 + 2 * 2 + 1  # partie libre : une colonie de rats et une goule
        self.assertEqual(len(self.jeu.recupEnnemis()), attendus)
        noms = {ennemi.name for ennemi in self.jeu.recupEnnemis()}
        self.assertEqual(noms, {"Fantome", "Monstre vert", "Rodeur", "Hurleur", "Araignee", "Mimique", "Fouisseur",
                                "Feu follet", "Rat", "Goule"})

    def test_monstres_loin_du_depart(self):
        champ = champDistances(self.jeu.recupLabyrinthe().grille, self.jeu.recupLabyrinthe().recupDebut())
        for ennemi in self.jeu.recupEnnemis():
            x, y = int(ennemi.getPosition().x), int(ennemi.getPosition().y)
            self.assertGreaterEqual(champ[x][y], config.distanceApparitionMin)

    def test_une_seule_cle(self):
        cles = [item for item in self.jeu.recupItems() if item.typeItem == TypeItem.CLE]

        self.assertEqual(len(cles), 1)

    def test_sortie_scellee_sans_cle(self):
        self.ecouter(evenements.SORTIE_SCELLEE, evenements.MESSAGE)
        self.ecarterMonstres()
        self.jeu.recupJoueur().setPosition(self.jeu.recupFin().getPosition())

        self.assertEqual(self.jeu.updateJeu(1 / 60), "jeu")
        self.assertIn(evenements.SORTIE_SCELLEE, self.noms())

    def test_la_cle_ouvre_la_sortie(self):
        self.ecouter(evenements.SORTIE_OUVERTE, evenements.VICTOIRE)
        self.ecarterMonstres()
        joueur = self.jeu.recupJoueur()
        cle = next(item for item in self.jeu.recupItems() if item.typeItem == TypeItem.CLE)
        joueur.setPosition(cle.getPosition())
        for _ in range(30):
            self.jeu.updateJeu(1 / 60)
        self.assertTrue(joueur.aCle)
        self.assertIn(evenements.SORTIE_OUVERTE, self.noms())

        joueur.setPosition(self.jeu.recupFin().getPosition())
        self.assertEqual(self.jeu.updateJeu(1 / 60), "finVictoire")

    def placer(self, classe, decalage):
        """Salle vide autour du joueur, un seul monstre à côté"""
        grille = self.jeu.recupLabyrinthe().grille
        for x in range(1, len(grille) - 1):
            for y in range(1, len(grille[0]) - 1):
                grille[x][y] = V
        self.jeu._GameController__collision.murs = []
        self.jeu._GameController__cartes = CartesDistances(grille)
        joueur = self.jeu.recupJoueur()
        joueur.setPosition(pygame.Vector2(5.5, 5.5))
        joueur.directionVue = pygame.Vector2(1, 0)
        self.ecarterMonstres()
        monstre = classe(joueur.getPosition() + pygame.Vector2(decalage))
        self.jeu.recupEnnemis().append(monstre)
        return joueur, monstre

    def test_flash_etourdit_et_brule_le_fantome(self):
        self.ecouter(evenements.FLASH, evenements.POUVOIR_INDISPONIBLE)
        joueur, fantome = self.placer(Fantome, (-2, 0))  # derrière le joueur : le flash éclaire tout autour
        self.jeu.gererEvenement(pygame.event.Event(pygame.KEYDOWN, key=config.touches["Flash"]))

        self.assertTrue(fantome.estEtourdi())
        self.assertEqual(fantome.health, config.vieFantome - config.degatsFlashFantome)
        self.jeu.gererEvenement(pygame.event.Event(pygame.KEYDOWN, key=config.touches["Flash"]))
        self.assertEqual(self.noms(), [evenements.FLASH, evenements.POUVOIR_INDISPONIBLE])

    def test_lancer_une_fusee(self):
        self.ecouter(evenements.FUSEE_LANCEE)
        joueur, _ = self.placer(Araignee, (8, 8))
        fusees = joueur.fusees
        self.jeu.gererEvenement(pygame.event.Event(pygame.KEYDOWN, key=config.touches["Fusee"]))
        for _ in range(20):
            self.jeu.updateJeu(1 / 60)

        self.assertEqual(joueur.fusees, fusees - 1)
        self.assertEqual(len(self.jeu.recupObjets()), 1)
        self.assertTrue(self.jeu.recupObjets()[0].polygone)
        self.assertTrue(self.jeu.eclaire(self.jeu.recupObjets()[0].position))

    def test_plus_de_fusee(self):
        self.ecouter(evenements.POUVOIR_INDISPONIBLE)
        self.jeu.recupJoueur().fusees = 0
        self.jeu.gererEvenement(pygame.event.Event(pygame.KEYDOWN, key=config.touches["Fusee"]))

        self.assertEqual(self.noms(), [evenements.POUVOIR_INDISPONIBLE])

    def test_le_tir_attire_le_monstre_vert(self):
        joueur, monstre = self.placer(MonstreVert, (-5, 0))
        monstre.distanceVue = 0
        self.jeu.gererEvenement(pygame.event.Event(pygame.KEYDOWN, key=config.touches["Tirer"]))
        self.jeu.updateJeu(1 / 60)

        self.assertEqual(monstre.etat, ENQUETE)

    def test_cri_du_hurleur(self):
        self.ecouter(evenements.CRI)
        joueur, hurleur = self.placer(Hurleur, (2, 0))
        for _ in range(int(config.dureePreparationCri * 60) + 10):
            self.jeu.updateJeu(1 / 60)

        self.assertEqual(self.noms().count(evenements.CRI), 1)

    def deplacement(self, *touches):
        joueur, _ = self.placer(Fantome, (-30, -30))
        depart = joueur.getPosition()
        with patch("pygame.key.get_pressed", return_value=TouchesEnfoncees(config.touches["Droite"], *touches)):
            for _ in range(20):
                self.jeu.updateJeu(1 / 60)
        return joueur.getPosition().x - depart.x

    def test_courir_plus_vite_que_marcher(self):
        marche = self.deplacement()
        self.setUp()
        course = self.deplacement(config.touches["Courir"])

        self.assertAlmostEqual(course / marche, config.multiplicateurCourse, places=2)

    def test_marche_discrete_lente_et_silencieuse(self):
        discret = self.deplacement(config.touches["Discretion"])

        self.assertAlmostEqual(discret, config.vitesseJoueur * config.multiplicateurDiscretion * 20 / 60, places=3)
        self.assertEqual(self.jeu.recupBruits(), [])

    def test_rendu_avec_tout(self):
        joueur, _ = self.placer(Hurleur, (2, 0))
        self.jeu.gererEvenement(pygame.event.Event(pygame.KEYDOWN, key=config.touches["Fusee"]))
        self.jeu.gererEvenement(pygame.event.Event(pygame.KEYDOWN, key=config.touches["Leurre"]))
        self.jeu.gererEvenement(pygame.event.Event(pygame.KEYDOWN, key=config.touches["Flash"]))
        for _ in range(10):
            self.jeu.updateJeu(1 / 60)
        self.jeu.dessiner()
        self.assertIsNotNone(self.vue.recupMessage())


if __name__ == "__main__":
    unittest.main()
