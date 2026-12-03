import os
import sys
import unittest
from unittest.mock import patch

import pygame

# Permet d'importer les modules du dossier src
sys.path.insert(0, os.path.abspath("src"))

import config
from controller.gameController import GameController
from controller.scenesHistoire import ScenePreparation, SceneRecit, recitIntro, recitVictoire
from model.Bullet import Bullet
from model.directeur import ACTION_FIN_REPIT, ACTION_REPIT, ACTION_TRAQUE, Directeur
from model.campagne import LIBRE, Campagne
from model.chemin import CartesDistances
from model.Ennemi import Araignee, ContexteIA, Etranger, Fantome, Gardien, Goule, MonstreVert, Rat
from model.Items import Items, TypeItem
from model.Player import Player
from moteur import evenements
from moteur.evenements import BusEvenements
from moteur.horloge import Horloge
from view.gameView import GameView
from view.histoireView import HistoireView
from view.menuView import MenuView

V = config.caseVide


class TouchesEnfoncees:
    def __init__(self, *touches):
        self.touches = set(touches)

    def __getitem__(self, touche):
        return touche in self.touches


class AvecJeu(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pygame.init()
        cls.ecran = pygame.display.set_mode(config.screenSize)

    def creer(self, nombreJoueurs=1, classes=None, chapitre=None, tirAllie=False, difficulte=1):
        self.bus = BusEvenements()
        self.vue = GameView(self.ecran, [], tailleRenduCase=config.tailleCaseRendu)
        self.vue.abonner(self.bus)
        self.jeu = GameController(self.vue, self.bus, Horloge())
        self.jeu.initialiserVariable(difficulte, graine=5, nombreJoueurs=nombreJoueurs,
                                     mode="hote" if nombreJoueurs > 1 else "solo", classes=classes, chapitre=chapitre,
                                     tirAllie=tirAllie)
        self.recus = []
        return self.jeu

    def ecouter(self, *noms):
        for nom in noms:
            self.bus.abonner(nom, lambda nom=nom, **donnees: self.recus.append((nom, donnees)))

    def noms(self):
        return [nom for nom, _ in self.recus]

    def salleVide(self):
        """Tout le labyrinthe devient une grande salle, sans monstre"""
        grille = self.jeu.recupLabyrinthe().grille
        for x in range(1, len(grille) - 1):
            for y in range(1, len(grille[0]) - 1):
                grille[x][y] = V
        self.jeu._GameController__collision.murs = []
        self.jeu._GameController__cartes = CartesDistances(grille)
        self.jeu.recupEnnemis().clear()
        for index, joueur in enumerate(self.jeu.recupJoueurs()):
            joueur.setPosition(pygame.Vector2(4.5 + index * 0.4, 4.5))
            joueur.directionVue = pygame.Vector2(1, 0)

    def ajouter(self, classe, decalage):
        joueur = self.jeu.recupJoueur()
        monstre = classe(joueur.getPosition() + pygame.Vector2(decalage))
        self.jeu.recupEnnemis().append(monstre)
        return monstre

    def appuyer(self, action):
        self.jeu.gererEvenement(pygame.event.Event(pygame.KEYDOWN, key=config.touches[action]))

    def images(self, nombre, *touches):
        with patch("pygame.key.get_pressed", return_value=TouchesEnfoncees(*touches)):
            for _ in range(nombre):
                self.jeu.updateJeu(1 / 60)


class TestClasses(AvecJeu):

    def test_statistiques_des_classes(self):
        boxeur, coureur = Player(pygame.Vector2(), "boxeur"), Player(pygame.Vector2(), "coureur")
        self.assertEqual(boxeur.healthMax, config.classes["boxeur"]["vie"])
        self.assertEqual(boxeur.armeActuelle, "poings")
        self.assertGreater(coureur.speed, boxeur.speed)
        self.assertEqual(coureur.enduranceMax, config.classes["coureur"]["endurance"])
        self.assertEqual(Player(pygame.Vector2()).classe, "survivante")

    def test_uppercut_assomme_et_blesse(self):
        self.creer(classes=["boxeur"])
        self.salleVide()
        monstre = self.ajouter(MonstreVert, (0.8, 0))
        self.appuyer("Pouvoir")

        self.assertTrue(monstre.estEtourdi())
        self.assertLess(monstre.health, monstre.healthMax)
        self.appuyer("Pouvoir")
        self.assertGreater(self.jeu.recupJoueur().rechargePouvoir, 0)  # rechargement : rien de plus

    def test_darren_charme_un_monstre_qui_se_bat_pour_lui(self):
        self.creer(classes=["darren"])
        self.salleVide()
        self.ecouter(evenements.BULLE, evenements.MONSTRE_CHARME)
        charme = self.ajouter(MonstreVert, (1.5, 0))
        self.appuyer("Pouvoir")

        self.assertTrue(charme.estCharme())
        self.assertIn(evenements.BULLE, self.noms())
        victime = self.ajouter(Fantome, (1.5, 0.05))
        self.images(30)
        self.assertLess(victime.health, victime.healthMax)
        self.assertEqual(self.jeu.recupJoueur().health, self.jeu.recupJoueur().healthMax)  # il ne mord pas Darren

    def test_le_gardien_resiste_au_charme(self):
        self.assertFalse(Gardien(pygame.Vector2(3, 3)).charmer(None, 5))

    def test_second_souffle_du_coureur(self):
        self.creer(classes=["coureur"])
        self.salleVide()
        joueur = self.jeu.recupJoueur()
        depart = joueur.getPosition().x
        self.images(20, config.touches["Droite"])
        normal = joueur.getPosition().x - depart
        self.appuyer("Pouvoir")
        depart = joueur.getPosition().x
        self.images(20, config.touches["Droite"])

        self.assertAlmostEqual((joueur.getPosition().x - depart) / normal, config.multiplicateurSecondSouffle, places=1)
        self.assertEqual(self.jeu.recupBruits(), [])

    def test_trousse_de_la_medecin(self):
        self.creer(nombreJoueurs=2, classes=["medecin", "boxeur"])
        self.salleVide()
        medecin, allie = self.jeu.recupJoueurs()
        allie.health = 0
        medecin.health = 50
        self.appuyer("Pouvoir")

        self.assertGreater(allie.health, 0)
        self.assertGreater(medecin.health, 50)


class TestArmes(AvecJeu):

    def test_fusil_a_pompe_tire_une_gerbe(self):
        self.creer()
        joueur = self.jeu.recupJoueur()
        joueur.ajouterArme("fusilPompe")
        joueur.armeActuelle = "fusilPompe"
        self.appuyer("Tirer")

        self.assertEqual(len(self.jeu.recupBalles()), config.armes["fusilPompe"]["projectiles"])
        self.assertEqual(joueur.munition_barillet, config.armes["fusilPompe"]["capacite"] - 1)

    def test_mitraillette_automatique(self):
        self.creer()
        self.salleVide()
        joueur = self.jeu.recupJoueur()
        joueur.ajouterArme("mitraillette")
        joueur.armeActuelle = "mitraillette"
        self.images(30, config.touches["Tirer"])

        tirs = config.armes["mitraillette"]["capacite"] - joueur.munition_barillet
        self.assertGreaterEqual(tirs, 5)

    def test_arbalete_transperce(self):
        self.creer()
        self.salleVide()
        premier, second = self.ajouter(MonstreVert, (1, 0)), self.ajouter(MonstreVert, (2, 0))
        balle = Bullet(self.jeu.recupJoueur().getPosition(), pygame.Vector2(1, 0), "arbalete", self.jeu.recupJoueur())
        self.jeu.recupBalles().append(balle)
        self.images(40)

        self.assertLess(premier.health, premier.healthMax)
        self.assertLess(second.health, second.healthMax)

    def test_taser_etourdit_et_flammes_brulent(self):
        self.creer()
        self.salleVide()
        cible = self.ajouter(MonstreVert, (0.6, 0))
        joueur = self.jeu.recupJoueur()
        self.jeu.recupBalles().append(Bullet(joueur.getPosition(), pygame.Vector2(1, 0), "taser", joueur))
        self.images(10)
        self.assertTrue(cible.estEtourdi())

        brule = self.ajouter(Goule, (0.6, 0.0))
        self.jeu.recupBalles().append(Bullet(joueur.getPosition(), pygame.Vector2(1, 0), "lanceFlammes", joueur))
        self.images(10)
        vie = brule.health
        self.images(60)
        self.assertLess(brule.health, vie)  # elle brûle encore

    def test_coup_de_poing(self):
        self.creer(classes=["boxeur"])
        self.salleVide()
        monstre = self.ajouter(MonstreVert, (0.45, 0))
        self.appuyer("Tirer")

        self.assertEqual(monstre.health, monstre.healthMax - config.degatsPoingsBoxeur)

    def test_changer_d_arme_et_ramasser(self):
        self.creer()
        joueur = self.jeu.recupJoueur()
        joueur.appliquerItem(Items(TypeItem.ARME, pygame.Vector2(), "arbalete"))
        self.assertEqual(joueur.armeActuelle, "arbalete")
        self.appuyer("Arme suivante")
        self.assertEqual(joueur.armeActuelle, "revolver")
        joueur.armes["arbalete"][1] = 0
        joueur.appliquerItem(Items(TypeItem.MUNITION, pygame.Vector2()))
        self.assertEqual(joueur.armes["arbalete"][1], config.armes["arbalete"]["munitions"])


class TestReanimationEtTirAllie(AvecJeu):

    def test_relever_un_allie(self):
        self.creer(nombreJoueurs=2)
        self.salleVide()
        self.ecouter(evenements.JOUEUR_REANIME)
        joueurs = self.jeu.recupJoueurs()
        joueurs[1].health = 0
        self.images(int(config.tempsReanimation * 60) + 5)

        self.assertFalse(joueurs[1].estMort())
        self.assertIn(evenements.JOUEUR_REANIME, self.noms())

    def test_trop_tard_pour_relever(self):
        self.creer(nombreJoueurs=2)
        self.salleVide()
        joueurs = self.jeu.recupJoueurs()
        joueurs[1].health = 0
        joueurs[1].tempsATerre = config.tempsSaignement
        self.images(int(config.tempsReanimation * 60) + 5)

        self.assertTrue(joueurs[1].estMort())

    def test_tir_allie(self):
        for tirAllie in (False, True):
            self.creer(nombreJoueurs=2, tirAllie=tirAllie)
            self.salleVide()
            tireur, cible = self.jeu.recupJoueurs()
            cible.setPosition(tireur.getPosition() + pygame.Vector2(1.5, 0))
            self.appuyer("Tirer")
            self.images(40)
            self.assertEqual(cible.health < cible.healthMax, tirAllie)


class TestEcosysteme(AvecJeu):

    def contexte(self, joueur, monstres, cadavres=()):
        grille = [[config.caseMur] * 9] + [[config.caseMur] + [V] * 7 + [config.caseMur] for _ in range(7)] + [[config.caseMur] * 9]
        return ContexteIA(joueur, grille, CartesDistances(grille), lambda p: False, False, (), (), monstres, cadavres)

    def test_la_goule_ignore_les_joueurs_sauf_provoquee(self):
        joueur = Player(pygame.Vector2(2.5, 2.5))
        goule = Goule(pygame.Vector2(2.6, 2.5))
        contexte = self.contexte(joueur, [goule])
        self.assertFalse(goule.attaqueAutorisee(contexte))
        goule.subirDegats(5)
        self.assertTrue(goule.attaqueAutorisee(contexte))

    def test_la_goule_va_vers_les_cadavres(self):
        goule = Goule(pygame.Vector2(2.5, 2.5))
        goule.faim = 30
        goule.decider(self.contexte(Player(pygame.Vector2(7.5, 7.5)), [goule], [pygame.Vector2(5.5, 2.5)]), 1 / 60)
        self.assertEqual(goule.etat, "chasse")

    def test_un_rat_seul_fuit(self):
        joueur = Player(pygame.Vector2(3.5, 3.5))
        rat = Rat(pygame.Vector2(4.5, 3.5))
        direction, _ = rat.decider(self.contexte(joueur, [rat]), 1 / 60)
        self.assertGreater(direction.x, 0)

    def test_les_monstres_se_mangent_entre_eux(self):
        self.creer()
        self.salleVide()
        self.ecouter(evenements.COMBAT_MONSTRES)
        araignee = self.ajouter(Araignee, (3, 0))
        rat = self.ajouter(Rat, (3.05, 0))
        self.images(90)

        self.assertTrue(rat.estMort())
        self.assertIn(evenements.COMBAT_MONSTRES, self.noms())
        self.assertTrue(self.jeu.recupCadavres())

    def test_les_rats_se_reproduisent(self):
        self.creer()
        self.salleVide()
        self.ajouter(Rat, (4, 2))
        self.ajouter(Rat, (4, 2.1))
        self.images(int(config.intervalleNaissanceRats * 60) + 2)
        self.assertEqual(sum(isinstance(e, Rat) for e in self.jeu.recupEnnemis()), 3)


class TestHistoireEtMysteres(AvecJeu):

    def test_chapitre_du_gardien(self):
        self.creer(chapitre=4)
        self.assertFalse(any(item.typeItem == TypeItem.CLE for item in self.jeu.recupItems()))
        gardien = next(e for e in self.jeu.recupEnnemis() if isinstance(e, Gardien))
        gardien.subirDegats(gardien.healthMax * 0.5)
        self.assertEqual(gardien.consommerSignaux(), ["invocation"])
        self.jeu._GameController__blesser(self.jeu.recupJoueur(), gardien, gardien.health)
        self.assertTrue(any(item.typeItem == TypeItem.CLE for item in self.jeu.recupItems()))

    def test_l_etranger_laisse_une_rune(self):
        self.creer()
        self.salleVide()
        self.ecouter(evenements.RUNE_TROUVEE)
        etranger = self.ajouter(Etranger, (1.5, 0))
        etranger.rune = 2
        self.images(int(config.dureeRegardEtranger * 60) + 10)

        self.assertTrue(etranger.estMort())
        rune = next(item for item in self.jeu.recupItems() if item.typeItem == TypeItem.RUNE)
        self.jeu.recupJoueur().setPosition(rune.getPosition())
        self.images(60)
        self.assertIn(evenements.RUNE_TROUVEE, self.noms())

    def test_campagne(self):
        campagne = Campagne()
        self.assertEqual(campagne.choixPossibles()[:2], [0, LIBRE])
        self.assertEqual(len(campagne.choixPossibles()), 1 + len(config.ordreCartes))  # le chapitre 1, puis chaque carte libre
        campagne.chapitre = LIBRE - 3
        self.assertEqual(campagne.carteJouee(), config.ordreCartes[3])
        self.assertIn(config.cartes[config.ordreCartes[3]]["titre"], campagne.nomChoix())
        campagne.chapitre = 0
        self.assertFalse(campagne.victoire())
        self.assertEqual((campagne.chapitre, campagne.chapitreMax), (1, 1))
        campagne.chapitre = campagne.chapitreMax = len(config.chapitres) - 1
        campagne.runes = set(range(config.nombreRunes))
        self.assertTrue(campagne.victoire())
        self.assertTrue(campagne.finSecreteVue)
        copie = Campagne()
        copie.importer(campagne.exporter())
        self.assertEqual(copie.exporter(), campagne.exporter())
        copie.importer({"chapitre": 99, "classe": "dragon", "runes": [1, "x", 42]})
        self.assertEqual((copie.chapitre, copie.runes), (0, {1}))

    def test_un_fragment_manquant_par_partie(self):
        campagne = Campagne()
        campagne.fragments = {0, 1}
        jeu = self.creer()
        jeu.definirCampagne(campagne)
        jeu.initialiserVariable(1, graine=9)
        fragments = [item.variante for item in jeu.recupItems() if item.typeItem == TypeItem.FRAGMENT]
        self.assertEqual(fragments, [2])

    def test_chaque_chapitre_se_joue_et_se_dessine(self):
        for chapitre in range(len(config.chapitres)):
            jeu = self.creer(chapitre=chapitre)
            for _ in range(5):
                jeu.updateJeu(1 / 60)
            jeu.dessiner()

    def test_ecrans_de_l_histoire(self):
        menu = MenuView(self.ecran, None)
        vue = HistoireView(menu, None)
        campagne = Campagne()
        preparation = ScenePreparation(campagne, vue, type("M", (), {"recupererDifficulte": lambda self: 1})())
        self.assertEqual(preparation.gererEvenement(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RIGHT, unicode="")), "preparation")
        self.assertEqual(campagne.classe, config.ordreClasses[1])
        preparation.dessiner()
        self.assertEqual(preparation.gererEvenement(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN, unicode="")), "recit")
        recit = SceneRecit(campagne, vue)
        recit.entrer("preparation")
        recit.dessiner()
        campagne.victoire()
        self.assertEqual(recitVictoire(campagne, 0, False)["suivante"], "jeu")
        self.assertIn("Chapitre 1", recitIntro(Campagne())["titre"])
        vue.dessinerJournal(campagne)


class TestSignal(AvecJeu):

    def setUp(self):
        self.creer(nombreJoueurs=2)
        self.salleVide()
        self.jeu._GameController__listItems = []
        self.ecouter(evenements.SIGNAL_JOUEUR)

    def signaux(self):
        return [donnees for nom, donnees in self.recus if nom == evenements.SIGNAL_JOUEUR]

    def test_signal_sur_le_sol(self):
        self.appuyer("Signaler")
        signal = self.signaux()[0]
        self.assertEqual(signal["genre"], "ici")
        self.assertIs(signal["joueur"], self.jeu.recupJoueur())
        self.assertGreater(signal["position"].x, self.jeu.recupJoueur().getPosition().x)

    def test_signal_designe_le_monstre_vise(self):
        rat = self.ajouter(Rat, (2, 0.2))
        self.appuyer("Signaler")
        signal = self.signaux()[0]
        self.assertEqual((signal["genre"], signal["texte"]), ("monstre", "Rat !"))
        self.assertEqual(signal["position"], rat.getPosition())

    def test_signal_designe_une_arme(self):
        arme = Items(TypeItem.ARME, self.jeu.recupJoueur().getPosition() + pygame.Vector2(1.5, 0), "arbalete")
        self.jeu._GameController__listItems = [arme]
        self.appuyer("Signaler")
        self.assertEqual(self.signaux()[0]["texte"], config.armes["arbalete"]["nom"])

    def test_on_ne_peut_pas_spammer(self):
        self.appuyer("Signaler")
        self.appuyer("Signaler")
        self.assertEqual(len(self.signaux()), 1)

    def test_le_signal_s_affiche(self):
        self.ajouter(Rat, (2, 0))
        self.appuyer("Signaler")
        self.jeu.recupJoueurs()[1].directionVue = pygame.Vector2(-1, 0)
        self.jeu.signaler(self.jeu.recupJoueurs()[1])
        self.jeu.updateJeu(1 / 60)
        self.jeu.dessiner()  # ne doit pas planter (losange à l'écran)
        self.jeu.recupJoueur().setPosition(pygame.Vector2(1.5, 1.5))
        self.jeu.updateJeu(1 / 60)
        self.jeu.dessiner()  # ni avec la flèche au bord de l'écran



class TestTraces(AvecJeu):

    def setUp(self):
        self.creer()
        self.salleVide()
        self.traces = self.vue.traces

    def test_un_coup_laisse_du_sang_de_la_couleur_du_monstre(self):
        rat = self.ajouter(Rat, (1, 0))
        self.jeu._GameController__blesser(self.jeu.recupJoueur(), rat, 1)
        self.assertEqual(self.traces.nombre(), 1)
        centre = self.traces.recupTraces()[0].image.get_at((48, 48))
        self.assertEqual((centre.r, centre.g, centre.b), config.couleursSang["Rat"])

    def test_le_feu_follet_ne_saigne_pas(self):
        from model.Ennemi import FeuFollet
        feu = self.ajouter(FeuFollet, (1, 0))
        self.jeu._GameController__blesser(self.jeu.recupJoueur(), feu, 1)
        self.assertEqual(self.traces.nombre(), 0)

    def test_nombre_de_traces_limite_et_effacement(self):
        for i in range(config.tracesMax + 20):
            self.traces.impact(pygame.Vector2(2 + i * 0.01, 2))
        self.assertEqual(self.traces.nombre(), config.tracesMax)
        self.traces.mettreAJour(config.dureeTraces + 1)
        self.assertEqual(self.traces.nombre(), 0)

    def test_marcher_dans_le_sang_laisse_des_empreintes(self):
        joueur = self.jeu.recupJoueur()
        self.traces.sang(joueur.getPosition(), (150, 0, 0), 0.4)
        for k in range(40):
            joueur.setPosition(joueur.getPosition() + pygame.Vector2(0.03, 0))
            self.traces.mettreAJour(1 / 60, [joueur])
        empreintes = [trace for trace in self.traces.recupTraces() if trace.genre == "empreinte"]
        self.assertGreaterEqual(len(empreintes), 3)

    def test_chiffre_de_degats_et_dessin(self):
        rat = self.ajouter(Rat, (1, 0))
        self.jeu._GameController__blesser(self.jeu.recupJoueur(), rat, 4)
        self.assertEqual(self.vue._GameView__chiffres[0][1], "4")
        self.jeu.updateJeu(1 / 60)
        self.jeu.dessiner()



class TestCarte(AvecJeu):

    def test_maintenir_m_affiche_la_carte(self):
        self.creer()
        self.jeu.gererEvenement(pygame.event.Event(pygame.KEYDOWN, key=config.touches["Carte"]))
        for _ in range(20):
            self.jeu.updateJeu(1 / 60)
        self.assertEqual(self.vue.carte.ouverture, 1.0)
        self.jeu.dessiner()  # partie libre, sans chapitre : ne plante pas
        self.jeu.gererEvenement(pygame.event.Event(pygame.KEYUP, key=config.touches["Carte"]))
        for _ in range(20):
            self.jeu.updateJeu(1 / 60)
        self.assertEqual(self.vue.carte.ouverture, 0.0)

    def test_carte_d_un_chapitre_a_plusieurs(self):
        self.creer(nombreJoueurs=2, chapitre=1)
        self.vue.carteVisible = True
        for _ in range(20):
            self.jeu.updateJeu(1 / 60)
        self.jeu.dessiner()



class TestRoulade(AvecJeu):

    def setUp(self):
        self.creer()
        self.salleVide()
        self.joueur = self.jeu.recupJoueur()
        self.ecouter(evenements.ROULADE, evenements.ESQUIVE, evenements.JOUEUR_BLESSE)

    def rouler(self, *touches, images=30):
        with patch("pygame.key.get_pressed", return_value=TouchesEnfoncees(*touches)):
            self.appuyer("Roulade")
            for _ in range(images):
                self.jeu.updateJeu(1 / 60)

    def test_la_roulade_projette_dans_la_direction_demandee(self):
        depart = self.joueur.getPosition()
        endurance = self.joueur.endurance
        self.rouler(config.touches["Droite"], images=25)
        self.assertGreater(self.joueur.getPosition().x - depart.x, 1.5)
        self.assertLess(self.joueur.endurance, endurance)
        self.assertIn(evenements.ROULADE, self.noms())

    def test_sans_direction_on_roule_vers_la_lampe(self):
        self.joueur.directionVue = pygame.Vector2(0, -1)
        depart = self.joueur.getPosition()
        self.rouler(images=25)
        self.assertLess(self.joueur.getPosition().y, depart.y - 1)

    def test_pas_de_roulade_sans_endurance_ni_en_boucle(self):
        self.joueur.endurance = config.coutRoulade - 1
        self.rouler(images=1)
        self.assertNotIn(evenements.ROULADE, self.noms())
        self.joueur.endurance = self.joueur.enduranceMax
        self.rouler(images=1)
        self.rouler(images=1)  # encore en recharge
        self.assertEqual(self.noms().count(evenements.ROULADE), 1)

    def test_les_murs_arretent_la_roulade(self):
        grille = self.jeu.recupLabyrinthe().grille
        self.jeu._GameController__actualiserMurs()  # salleVide a retiré les murs de collision : on les remet
        self.joueur.setPosition(pygame.Vector2(len(grille) - 1.5, 4.5))
        self.rouler(config.touches["Droite"], images=25)
        self.assertLess(self.joueur.getPosition().x, len(grille) - 1)

    def test_on_esquive_les_coups_en_roulant_et_le_temps_ralentit(self):
        rat = self.ajouter(Rat, (0, 0))
        rat.health = 999
        vie = self.joueur.health
        self.joueur.commencerRoulade(pygame.Vector2(0, 0.01))
        self.jeu.updateJeu(1 / 60)
        self.assertEqual(self.joueur.health, vie)
        self.assertIn(evenements.ESQUIVE, self.noms())
        self.assertGreater(self.jeu._GameController__ralenti, 0)

    def test_le_dessin_d_une_roulade(self):
        self.joueur.commencerRoulade(pygame.Vector2(1, 0))
        self.jeu.updateJeu(1 / 60)
        self.jeu.dessiner()



class TestDirecteur(unittest.TestCase):

    def test_submerge_puis_repit(self):
        directeur = Directeur(1)
        directeur.blessure(100)
        actions = directeur.mettreAJour(0.1, 2, 0.3)
        self.assertEqual(actions, [ACTION_REPIT])
        self.assertTrue(directeur.enRepit())
        actions = []
        for _ in range(int(config.dureeRepit[1] * 10) + 2):
            actions += directeur.mettreAJour(0.1, 0, 1.0)
        self.assertIn(ACTION_FIN_REPIT, actions)
        self.assertFalse(directeur.enRepit())

    def test_trop_calme_puis_traque(self):
        directeur = Directeur(2)
        actions = []
        for _ in range(int(config.delaiEnnui[2] * 10) + 2):
            actions += directeur.mettreAJour(0.1, 0, 1.0)
        self.assertEqual(actions, [ACTION_TRAQUE])

    def test_le_repit_vient_plus_tot_en_facile(self):
        facile, difficile = Directeur(0), Directeur(2)
        for directeur in (facile, difficile):
            directeur.blessure(65)
        self.assertEqual(facile.mettreAJour(0.1, 0, 1.0), [ACTION_REPIT])
        self.assertEqual(difficile.mettreAJour(0.1, 0, 1.0), [])


class TestEquilibrage(AvecJeu):

    def test_les_monstres_suivent_la_difficulte(self):
        vies, degats = [], []
        for difficulte in range(3):
            self.creer(difficulte=difficulte)
            fantome = next(e for e in self.jeu.recupEnnemis() if isinstance(e, Fantome))
            vies.append(fantome.healthMax)
            degats.append(fantome.degatAttaque)
        self.assertLess(vies[0], vies[1])
        self.assertLess(vies[1], vies[2])
        self.assertLess(degats[0], degats[2])

    def test_le_gardien_s_adapte_au_nombre_de_joueurs(self):
        vies = []
        for nombre in (1, 2):
            self.creer(nombreJoueurs=nombre, chapitre=4)
            vies.append(next(e for e in self.jeu.recupEnnemis() if isinstance(e, Gardien)).healthMax)
        self.assertLess(vies[0], vies[1])

    def test_repit_quand_on_est_submerge(self):
        self.creer()
        self.salleVide()
        self.ecouter(evenements.MESSAGE)
        joueur = self.jeu.recupJoueur()
        self.jeu.updateJeu(1 / 60)
        joueur.health -= 80
        self.jeu.updateJeu(1 / 60)
        self.assertTrue(self.jeu.recupDirecteur().enRepit())
        self.assertGreaterEqual(self.jeu._GameController__phenomenes.avantProchain(), config.dureeRepit[1] - 1)

    def test_aide_sans_munitions(self):
        self.creer()
        self.salleVide()
        self.jeu._GameController__listItems = []
        joueur = self.jeu.recupJoueur()
        for nom in joueur.armes:
            joueur.armes[nom] = [0, 0]
        self.ecouter(evenements.MESSAGE)
        for _ in range(int(config.intervalleAide * 60) + 5):
            self.jeu.updateJeu(1 / 60)
        types = [item.typeItem for item in self.jeu.recupItems()]
        self.assertIn(TypeItem.MUNITION, types)

    def test_serie_d_eliminations(self):
        self.creer()
        self.salleVide()
        self.ecouter(evenements.SERIE)
        joueur = self.jeu.recupJoueur()
        joueur.health = 50
        for decalage in ((1, 0), (0, 1)):
            rat = self.ajouter(Rat, decalage)
            self.jeu._GameController__blesser(joueur, rat, 999)
        self.assertEqual(self.recus[-1][1]["nombre"], 2)
        self.assertGreater(joueur.health, 50)
        self.jeu.dessiner()



class TestPseudos(AvecJeu):

    def test_les_pseudos_vont_jusqu_au_client(self):
        hote = self.creer(nombreJoueurs=2)
        hote.definirNoms(["Alexis", "Leo"])
        debut = hote.exporterDebut()
        _, client = self.bus, GameController(GameView(self.ecran, [], tailleRenduCase=config.tailleCaseRendu), BusEvenements(), Horloge())
        client.initialiserClient(debut, 1)
        self.assertEqual(client.recupNoms(), ["Alexis", "Leo"])
        self.assertEqual(hote.nomJoueur(hote.recupJoueurs()[1]), "Leo")

    def test_sans_pseudo_on_garde_j1_j2(self):
        jeu = self.creer(nombreJoueurs=2)
        self.assertEqual(jeu.recupNoms(), ["J1", "J2"])



class TestArsenal(AvecJeu):

    def setUp(self):
        self.creer(nombreJoueurs=2)
        self.salleVide()
        self.joueur = self.jeu.recupJoueur()
        self.joueur.health = 10_000
        self.joueur.healthMax = 10_000

    def tirer(self, arme, images=90):
        self.joueur.ajouterArme(arme)
        self.joueur.armeActuelle = arme
        self.joueur.tempsAvantTir = 0
        self.appuyer("Tirer")
        for _ in range(images):
            self.jeu.updateJeu(1 / 60)

    def test_chaque_arme_tire_sans_planter(self):
        from controller.gameController import ARMES_TROUVABLES
        self.assertGreaterEqual(len(ARMES_TROUVABLES), 26)
        for arme in ARMES_TROUVABLES:
            for decalage in ((1.5, 0), (2.2, 0.3), (1.8, -0.4)):
                monstre = self.ajouter(MonstreVert, decalage)
                monstre.etourdir(10)
            self.tirer(arme, 40)
            self.jeu.dessiner()
            self.jeu.recupEnnemis().clear()

    def test_explosion_touche_tout_autour(self):
        monstres = [self.ajouter(MonstreVert, (2, dy)) for dy in (-0.5, 0, 0.5)]
        for monstre in monstres:
            monstre.etourdir(10)
        self.tirer("lanceRoquettes")
        self.assertTrue(all(m.health < m.healthMax for m in monstres))

    def test_l_arc_saute_de_monstre_en_monstre(self):
        monstres = [self.ajouter(MonstreVert, (1.5 + k * 0.8, 0.6 * (k % 2))) for k in range(3)]
        for monstre in monstres:
            monstre.etourdir(10)
        self.tirer("arcElectrique")
        self.assertTrue(all(m.health < m.healthMax for m in monstres))

    def test_le_fusil_vampire_soigne(self):
        self.joueur.health = 5000
        monstre = self.ajouter(MonstreVert, (1.5, 0))
        monstre.etourdir(10)
        self.tirer("fusilVampire")
        self.assertGreater(self.joueur.health, 5000)

    def test_le_boomerang_revient(self):
        self.tirer("boomerang", 10)
        self.assertEqual(self.joueur.armes["boomerang"][0], 0)
        self.tirer("boomerang", 300)
        self.assertEqual(self.joueur.armes["boomerang"][0], 1)

    def test_le_pistolet_soigneur_soigne_un_allie(self):
        allie = self.jeu.recupJoueurs()[1]
        allie.setPosition(self.joueur.getPosition() + pygame.Vector2(1.2, 0))
        allie.health = 20
        self.tirer("pistoletSoin")
        self.assertGreater(allie.health, 20)

    def test_les_legendaires_sont_rares(self):
        import random
        from controller.gameController import choisirArme
        aleatoire = random.Random(1)
        tirages = [config.armes[choisirArme(aleatoire)]["rarete"] for _ in range(4000)]
        self.assertGreater(tirages.count(0), tirages.count(1))
        self.assertGreater(tirages.count(1), tirages.count(2))
        self.assertGreater(tirages.count(2), tirages.count(3))
        self.assertLess(tirages.count(3) / len(tirages), 0.05)



class TestNouvellesClasses(AvecJeu):

    def preparer(self, classe):
        self.creer(classes=[classe])
        self.salleVide()
        return self.jeu.recupJoueur()

    def test_nova_du_pyromane(self):
        joueur = self.preparer("pyromane")
        monstre = self.ajouter(MonstreVert, (1, 0))
        self.jeu.utiliserPouvoir(joueur)
        self.assertLess(monstre.health, monstre.healthMax)
        self.assertGreater(monstre.degatsBrulure(1.0), 0)

    def test_marque_de_la_chasseuse(self):
        joueur = self.preparer("chasseuse")
        joueur.armeActuelle = "revolver"
        self.jeu.utiliserPouvoir(joueur)
        self.appuyer("Tirer")
        balle = self.jeu._GameController__bulletList[0]
        self.assertEqual(balle.damage, round(config.bullet_damage * config.multiplicateurMarque))

    def test_disparition_de_l_ombre(self):
        joueur = self.preparer("ombre")
        fantome = self.ajouter(Fantome, (0.05, 0))
        self.jeu.utiliserPouvoir(joueur)
        vie = joueur.health
        self.images(30)
        self.assertEqual(joueur.health, vie)
        self.assertFalse(fantome.voit(joueur, self.jeu.recupLabyrinthe().grille))
        self.appuyer("Tirer")
        self.assertFalse(joueur.estInvisible())

    def test_lumiere_sacree_de_l_exorciste(self):
        joueur = self.preparer("exorciste")
        joueur.health = 50
        fantome = self.ajouter(Fantome, (1.5, 0))
        self.jeu.utiliserPouvoir(joueur)
        self.assertTrue(fantome.estEtourdi())
        self.assertLess(fantome.health, fantome.healthMax)
        self.assertGreater(joueur.health, 50)



class TestCartes(AvecJeu):

    def carte(self, nom, nombreJoueurs=1):
        self.bus = BusEvenements()
        self.vue = GameView(self.ecran, [], tailleRenduCase=config.tailleCaseRendu)
        self.vue.abonner(self.bus)
        self.jeu = GameController(self.vue, self.bus, Horloge())
        self.jeu.initialiserVariable(1, graine=4, nombreJoueurs=nombreJoueurs, carte=nom,
                                     mode="hote" if nombreJoueurs > 1 else "solo")
        self.recus = []
        return self.jeu

    def poser(self, valeur):
        """Met une case spéciale sous les pieds du joueur"""
        joueur = self.jeu.recupJoueur()
        x, y = int(joueur.getPosition().x), int(joueur.getPosition().y)
        self.jeu.recupLabyrinthe().grille[x][y] = valeur
        return joueur

    def test_toutes_les_cartes_se_jouent(self):
        for nom in config.ordreCartes:
            jeu = self.carte(nom)
            self.assertEqual(jeu.biome(), config.cartes[nom]["biome"])
            for _ in range(120):
                jeu.updateJeu(1 / 60)
            jeu.dessiner()

    def test_la_lave_brule(self):
        self.carte("volcan")
        joueur = self.poser(config.caseLave)
        vie = joueur.health
        self.images(60)
        self.assertLess(joueur.health, vie)

    def test_on_glisse_sur_la_glace(self):
        self.carte("glacier")
        joueur = self.poser(config.caseGlace)
        self.jeu.recupEnnemis().clear()
        self.images(5, config.touches["Droite"])
        elan = self.jeu._GameController__elan
        self.assertGreater(elan.x, 0)
        self.assertLess(elan.x, joueur.speed * 0.5)  # l'élan vient lentement

    def test_la_boue_ralentit(self):
        self.carte("marais")
        self.salleVide()
        joueur = self.jeu.recupJoueur()
        depart = joueur.getPosition()
        self.images(20, config.touches["Droite"])
        normal = joueur.getPosition().x - depart.x
        grille = self.jeu.recupLabyrinthe().grille
        for x in range(1, len(grille) - 1):
            grille[x][4] = config.caseBoue
        joueur.setPosition(depart)
        self.images(20, config.touches["Droite"])
        self.assertLess(joueur.getPosition().x - depart.x, normal * 0.7)

    def test_le_gaz_explose(self):
        jeu = self.carte("mine")
        grille = jeu.recupLabyrinthe().grille
        gaz = [(x, y) for x in range(len(grille)) for y in range(len(grille[0])) if grille[x][y] == config.caseGaz]
        self.assertTrue(gaz)
        self.ecouter(evenements.EXPLOSION)
        x, y = gaz[0]
        jeu._GameController__exploserGaz(x, y, None)
        self.assertIn(evenements.EXPLOSION, self.noms())
        self.assertEqual(grille[x][y], config.caseVide)

    def test_les_teleporteurs(self):
        jeu = self.carte("laboratoire")
        a, b = jeu._GameController__extrasCarte["teleporteurs"][0]
        joueur = jeu.recupJoueur()
        joueur.setPosition(pygame.Vector2(a) + pygame.Vector2(0.5, 0.5))
        self.images(2)
        self.assertEqual((int(joueur.getPosition().x), int(joueur.getPosition().y)), tuple(b))

    def test_les_vagues_du_colisee_donnent_la_cle(self):
        jeu = self.carte("colisee")
        self.assertFalse(any(item.typeItem == TypeItem.CLE for item in jeu.recupItems()))
        for _ in range(len(config.vaguesColisee) + 1):
            self.images(int(config.pauseEntreVagues * 60) + 5)
            for ennemi in jeu.recupEnnemis():
                ennemi.health = 0
        self.images(int(config.pauseEntreVagues * 60) + 5)
        self.assertTrue(any(item.typeItem == TypeItem.CLE for item in jeu.recupItems()))

    def test_une_tombe_s_ouvre(self):
        jeu = self.carte("cimetiere")
        avant = len(jeu.recupEnnemis())
        joueur = jeu.recupJoueur()
        joueur.health = joueur.healthMax = 10_000
        self.images(int(config.intervalleTombe * 60) + 5)
        self.assertGreaterEqual(len(jeu.recupEnnemis()), avant)

    def test_les_cartes_vont_jusqu_au_client(self):
        hote = self.carte("laboratoire", nombreJoueurs=2)
        client = GameController(GameView(self.ecran, [], tailleRenduCase=config.tailleCaseRendu), BusEvenements(), Horloge())
        client.initialiserClient(hote.exporterDebut(), 1)
        self.assertEqual(client.biome(), config.cartes["laboratoire"]["biome"])
        self.assertEqual(client.recupLabyrinthe().grille, hote.recupLabyrinthe().grille)



class TestPvp(AvecJeu):

    def pvp(self, mode, nombre=2):
        self.bus = BusEvenements()
        self.vue = GameView(self.ecran, [], tailleRenduCase=config.tailleCaseRendu)
        self.vue.abonner(self.bus)
        self.jeu = GameController(self.vue, self.bus, Horloge())
        self.jeu.initialiserVariable(1, graine=6, nombreJoueurs=nombre, mode="hote", modeJeu=mode)
        self.recus = []
        self.salleVide()
        return self.jeu

    def tuer(self, tueur, victime):
        victime.tempsProtection = 0
        self.jeu._GameController__blesserJoueur(victime, 9999, tueur)

    def test_chacun_pour_soi(self):
        jeu = self.pvp("chacun")
        a, b = jeu.recupJoueurs()
        self.assertEqual(jeu.modeJeu(), "chacun")
        self.assertFalse(any(item.typeItem == TypeItem.CLE for item in jeu.recupItems()))
        self.assertTrue(all(isinstance(e, Rat) for e in jeu.recupEnnemis()) or not jeu.recupEnnemis())
        self.tuer(a, b)
        self.assertEqual(jeu.recupScores(), [1, 0])
        self.assertTrue(b.estMort())
        self.images(int(config.tempsReapparition * 60) + 5)
        self.assertFalse(b.estMort())
        self.assertTrue(b.estInvulnerable())  # protégé juste après être revenu
        for _ in range(config.killsVictoirePvp["chacun"] - 1):
            self.tuer(a, b)
            self.images(int(config.tempsReapparition * 60) + 5)
        self.assertEqual(jeu.resultatPour(0), "finVictoire")
        self.assertEqual(jeu.resultatPour(1), "finDefaite")
        self.assertEqual(jeu.updateJeu(1 / 60), "finVictoire")

    def test_les_tirs_touchent_l_adversaire_sans_tir_allie(self):
        jeu = self.pvp("chacun")
        a, b = jeu.recupJoueurs()
        b.setPosition(a.getPosition() + pygame.Vector2(1.5, 0))
        vie = b.health
        self.appuyer("Tirer")
        self.images(60)
        self.assertLess(b.health, vie)

    def test_deux_contre_deux(self):
        jeu = self.pvp("equipes", 4)
        j1, j2, j3, j4 = jeu.recupJoueurs()
        self.assertEqual([jeu.equipe(j) for j in (j1, j2, j3, j4)], [0, 1, 0, 1])
        vie = j3.health
        jeu._GameController__blesserJoueur(j3, 10, j1) if jeu._GameController__peutBlesserJoueur(j1, j3) else None
        self.assertEqual(j3.health, vie)  # pas de tir sur un coéquipier
        self.assertTrue(jeu._GameController__peutBlesserJoueur(j1, j2))
        self.tuer(j1, j2)
        self.tuer(j3, j4)
        self.assertEqual(jeu.recupScores(), [1, 0, 1, 0])
        jeu.dessiner()

    def test_le_pvp_va_jusqu_au_client(self):
        hote = self.pvp("equipes", 2)
        client = GameController(GameView(self.ecran, [], tailleRenduCase=config.tailleCaseRendu), BusEvenements(), Horloge())
        client.initialiserClient(hote.exporterDebut(), 1)
        self.tuer(*hote.recupJoueurs())
        client.appliquerEtat(hote.exporterEtat())
        self.assertEqual(client.modeJeu(), "equipes")
        self.assertEqual(client.recupScores(), [1, 0])
        client.dessiner()



class TestVisee(AvecJeu):

    def setUp(self):
        self.creer()
        self.salleVide()
        self.joueur = self.jeu.recupJoueur()
        self.jeu._GameController__listItems = []

    def balle(self):
        return self.jeu._GameController__bulletList[-1]

    def test_on_tire_vers_la_fleche_enfoncee_sans_attendre_la_lampe(self):
        self.joueur.directionVue = pygame.Vector2(1, 0)
        with patch("pygame.key.get_pressed", return_value=TouchesEnfoncees(config.touches["Lampe haut"])):
            self.jeu.updateJeu(1 / 60)
            self.appuyer("Tirer")
        self.assertAlmostEqual(self.balle().direction.y, -1, places=3)

    def test_l_aide_a_la_visee_se_cale_sur_le_monstre(self):
        self.joueur.directionVue = pygame.Vector2(1, 0)
        monstre = self.ajouter(MonstreVert, (2.5, 0.6))  # à environ 13° de l'axe
        monstre.etourdir(10)
        self.appuyer("Tirer")
        visee = (monstre.getPosition() - self.joueur.getPosition()).normalize()
        self.assertGreater(self.balle().direction.dot(visee), 0.999)

    def test_pas_d_aide_hors_du_cone(self):
        self.joueur.directionVue = pygame.Vector2(1, 0)
        self.ajouter(MonstreVert, (0.5, 2.5)).etourdir(10)  # sur le côté, hors du cône
        self.appuyer("Tirer")
        self.assertAlmostEqual(self.balle().direction.x, 1, places=3)


class TestUltimes(AvecJeu):

    def preparer(self, classe, nombreJoueurs=1):
        self.creer(nombreJoueurs=nombreJoueurs, classes=[classe] * nombreJoueurs)
        self.salleVide()
        joueur = self.jeu.recupJoueur()
        joueur.ultime = 100
        self.ecouter(evenements.ULTIME, evenements.SIGNAL_JOUEUR, evenements.EXPLOSION)
        return joueur

    def test_la_jauge_se_remplit_en_combattant(self):
        self.creer()
        self.salleVide()
        joueur = self.jeu.recupJoueur()
        rat = self.ajouter(Rat, (1, 0))
        self.jeu._GameController__blesser(joueur, rat, 10)
        self.assertGreater(joueur.ultime, 5)
        self.assertFalse(self.jeu.lancerUltime(joueur))  # pas encore pleine

    def test_chaque_ultime_se_lance(self):
        for classe in config.ordreClasses:
            joueur = self.preparer(classe)
            for decalage in ((1.2, 0), (0, 1.5), (-1.4, 0.3)):
                self.ajouter(MonstreVert, decalage).etourdir(10)
            self.assertTrue(self.jeu.lancerUltime(joueur), classe)
            self.assertEqual(joueur.ultime, 0)
            self.images(90)
            self.jeu.dessiner()

    def test_rage_du_boxeur(self):
        joueur = self.preparer("boxeur")
        self.jeu.lancerUltime(joueur)
        vie = joueur.health
        joueur.subirDegats(40)
        self.assertEqual(vie - joueur.health, 20)

    def test_pluie_de_feu(self):
        joueur = self.preparer("pyromane")
        monstre = self.ajouter(MonstreVert, (1.5, 0))
        monstre.etourdir(10)
        self.jeu.lancerUltime(joueur)
        self.images(150)
        self.assertGreaterEqual(self.noms().count(evenements.EXPLOSION), config.explosionsPluie)
        self.assertLess(monstre.health, monstre.healthMax)

    def test_tir_de_barrage(self):
        joueur = self.preparer("chasseuse")
        self.jeu.lancerUltime(joueur)
        self.assertGreaterEqual(len(self.jeu._GameController__bulletList), config.flechesBarrage)

    def test_assassinat_de_l_ombre(self):
        joueur = self.preparer("ombre")
        monstre = self.ajouter(MonstreVert, (3, 0))
        monstre.etourdir(10)
        self.jeu.lancerUltime(joueur)
        self.assertLess(joueur.getPosition().distance_to(monstre.getPosition()), 0.6)
        self.assertLess(monstre.health, monstre.healthMax)
        self.assertTrue(joueur.estInvisible())

    def test_sanctuaire_de_l_exorciste(self):
        joueur = self.preparer("exorciste")
        monstre = self.ajouter(MonstreVert, (0.8, 0))
        monstre.etourdir(10)
        self.jeu.lancerUltime(joueur)
        self.images(60)
        self.assertGreater(monstre.getPosition().distance_to(joueur.getPosition()), 1.5)
        self.assertTrue(self.jeu.etatRendu()["zones"])

    def test_aura_du_medecin(self):
        joueur = self.preparer("medecin")
        joueur.health = 30
        self.jeu.lancerUltime(joueur)
        self.images(120)
        self.assertGreater(joueur.health, 40)

    def test_revelation_de_la_survivante(self):
        joueur = self.preparer("survivante")
        self.jeu._GameController__listItems = [Items(TypeItem.CLE, joueur.getPosition() + pygame.Vector2(4, 0))]
        self.jeu.lancerUltime(joueur)
        textes = [d["texte"] for nom, d in self.recus if nom == evenements.SIGNAL_JOUEUR]
        self.assertIn("La clé !", textes)
        self.assertIn("Sortie", textes)
        self.assertTrue(self.jeu.etatRendu()["instinct"])

    def test_charme_de_masse(self):
        joueur = self.preparer("darren")
        monstres = [self.ajouter(MonstreVert, (1.5, dy)) for dy in (-1, 0, 1)]
        self.jeu.lancerUltime(joueur)
        self.assertTrue(all(m.estCharme() for m in monstres))

    def test_l_ultime_va_jusqu_au_client(self):
        hote = self.creer(nombreJoueurs=2, classes=["exorciste", "survivante"])
        self.salleVide()
        hote.recupJoueur().ultime = 100
        hote.lancerUltime(hote.recupJoueur())
        client = GameController(GameView(self.ecran, [], tailleRenduCase=config.tailleCaseRendu), BusEvenements(), Horloge())
        client.initialiserClient(hote.exporterDebut(), 1)
        client.appliquerEtat(hote.exporterEtat())
        self.assertTrue(client.etatRendu()["zones"])
        client.dessiner()


if __name__ == "__main__":
    unittest.main()
