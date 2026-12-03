import os
import socket
import sys
import time
import unittest

import pygame

# Permet d'importer les modules du dossier src
sys.path.insert(0, os.path.abspath("src"))

import config
from controller.gameController import CLIENT, HOTE, GameController
from model.Items import Items, TypeItem
from moteur import evenements
from moteur.evenements import BusEvenements
from moteur.horloge import Horloge
from reseau import client as etatsClient
from reseau.client import Client
from reseau.connexion import Connexion
from reseau.hote import Hote, adressesLocales
from reseau.protocole import VERSION, Lecteur, encoder
from reseau.synchro import Interpolateur, RelaisEvenements, deserialiser, republier, serialiser
from view.gameView import GameView


def attendre(condition, delai=3.0):
    """Attend qu'une condition soit vraie (les échanges réseau prennent quelques millisecondes)"""
    fin = time.perf_counter() + delai
    while time.perf_counter() < fin:
        if condition():
            return True
        time.sleep(0.005)
    return False


def paireTCP():
    """Deux sockets TCP reliées en local"""
    with socket.socket() as serveur:
        serveur.bind(("127.0.0.1", 0))
        serveur.listen()
        a = socket.create_connection(serveur.getsockname())
        b, _ = serveur.accept()
    return a, b


class TestConnexionLente(unittest.TestCase):

    def test_un_reseau_bloque_ne_fige_pas_le_jeu(self):
        """L'autre ne lit plus rien (wifi saturé) : envoyer ne bloque pas, les états périmés sont remplacés"""
        a, b = paireTCP()
        connexion = Connexion(a)
        try:
            gros = "x" * 50_000
            debut = time.perf_counter()
            for i in range(600):  # 30 Mo d'états : bien plus que ce que le système peut garder en attente
                self.assertTrue(connexion.envoyer({"t": "etat", "n": i, "d": gros}))
            self.assertLess(time.perf_counter() - debut, 1.0)
            self.assertTrue(connexion.ouverte)
            # Le lecteur se réveille : il finit par recevoir le dernier état
            b.setblocking(True)
            lecteur, recus = Lecteur(), []
            fin = time.perf_counter() + 10
            while time.perf_counter() < fin and not any(m["n"] == 599 for m in recus):
                b.settimeout(3)
                try:
                    recus += lecteur.ajouter(b.recv(1 << 20))
                except socket.timeout:
                    break
            self.assertEqual(recus[-1]["n"], 599)
        finally:
            connexion.fermer()
            b.close()

    def test_les_messages_ordinaires_ne_sont_jamais_perdus(self):
        a, b = paireTCP()
        connexion = Connexion(a)
        try:
            for i in range(50):
                connexion.envoyer({"t": "evts", "n": i})
            lecteur, recus = Lecteur(), []
            b.settimeout(2)
            while len(recus) < 50:
                recus += lecteur.ajouter(b.recv(65536))
            self.assertEqual([m["n"] for m in recus], list(range(50)))
        finally:
            connexion.fermer()
            b.close()


class TestProtocole(unittest.TestCase):

    def test_messages_coupes_et_regroupes(self):
        lecteur = Lecteur()
        donnees = encoder({"t": "a", "x": 1}) + encoder({"t": "b", "texte": "é"})

        self.assertEqual(lecteur.ajouter(donnees[:5]), [])
        self.assertEqual(lecteur.ajouter(donnees[5:]), [{"t": "a", "x": 1}, {"t": "b", "texte": "é"}])

    def test_message_trop_long(self):
        with self.assertRaises(ValueError):
            Lecteur(tailleMax=10).ajouter(b"x" * 20)

    def test_adresses_locales(self):
        self.assertGreater(len(adressesLocales()), 0)


class TestInterpolation(unittest.TestCase):

    def etat(self, x):
        return {"j": [[x, 0, "autre"]], "e": [[x * 2, 1]], "i": [], "b": [], "o": []}

    def test_entre_deux_etats(self):
        interpolateur = Interpolateur(retard=0.1)
        interpolateur.ajouter(self.etat(0), temps=1.0)
        interpolateur.ajouter(self.etat(10), temps=1.1)
        etat = interpolateur.etat(maintenant=1.15)

        self.assertAlmostEqual(etat["j"][0][0], 5)
        self.assertAlmostEqual(etat["e"][0][0], 10)
        self.assertEqual(etat["j"][0][2], "autre")

    def test_sans_etat_puis_dernier_connu(self):
        interpolateur = Interpolateur(retard=0.1)
        self.assertIsNone(interpolateur.etat())
        interpolateur.ajouter(self.etat(3), temps=1.0)

        self.assertEqual(interpolateur.etat(maintenant=5)["j"][0][0], 3)


class AvecDeuxJeux(unittest.TestCase):
    """Un hôte et un client dans le même programme, reliés par une vraie connexion TCP locale"""

    @classmethod
    def setUpClass(cls):
        pygame.init()
        cls.ecran = pygame.display.set_mode(config.screenSize)

    def creerJeu(self):
        bus = BusEvenements()
        vue = GameView(self.ecran, [], tailleRenduCase=config.tailleCaseRendu)
        vue.abonner(bus)
        return bus, GameController(vue, bus, Horloge())

    def setUp(self):
        self.hote = Hote(port=0)
        self.client = None

    def tearDown(self):
        if self.client:
            self.client.fermer()
        self.hote.fermer()

    def connecter(self, version=VERSION):
        self.client = Client("127.0.0.1", self.hote.port)
        if version != VERSION:
            self.client._Client__connecter = None
        attendre(lambda: self.client.etat != etatsClient.CONNEXION)
        attendre(lambda: (self.hote.mettreAJour() or True) and (self.client.recevoir() or True) and self.client.etat != etatsClient.ATTENTE)
        return self.client


class TestConnexion(AvecDeuxJeux):

    def test_accueil(self):
        client = self.connecter()

        self.assertEqual(client.etat, etatsClient.ACCEPTE)
        self.assertEqual(client.index, 1)
        self.assertEqual(len(self.hote.joueurs()), 1)

    def test_refus_si_partie_en_cours(self):
        self.hote.partieEnCours = True
        client = self.connecter()

        self.assertEqual(client.etat, etatsClient.REFUSE)
        self.assertIn("en cours", client.raison)

    def test_refus_si_version_differente(self):
        import reseau.client as module
        ancienne = module.VERSION
        module.VERSION = "0.0.1"
        try:
            client = self.connecter()
        finally:
            module.VERSION = ancienne
        self.assertEqual(client.etat, etatsClient.REFUSE)
        self.assertIn("Version", client.raison)

    def test_adresse_injoignable(self):
        client = Client("127.0.0.1", 1)  # aucun serveur sur ce port
        attendre(lambda: client.etat != etatsClient.CONNEXION)

        self.assertEqual(client.etat, etatsClient.ERREUR)

    def test_depart_d_un_joueur(self):
        self.connecter()
        self.client.fermer()
        departs = []
        attendre(lambda: departs.extend(m for _, m in self.hote.mettreAJour() if m["t"] == "depart") or departs)

        self.assertEqual(departs, [{"t": "depart"}])

    def test_un_joueur_muet_en_partie_est_considere_parti(self):
        """Wifi coupé sans fermeture propre : au bout de delaiSilence sans nouvelles, il est déconnecté"""
        self.connecter()
        ancien, config.delaiSilence = config.delaiSilence, 0.2
        try:
            self.hote.partieEnCours = True
            departs = []
            attendre(lambda: departs.extend(m for _, m in self.hote.mettreAJour() if m["t"] == "depart") or departs)
            self.assertEqual(departs, [{"t": "depart"}])
            self.assertEqual(self.client.silence() < 5, True)
        finally:
            config.delaiSilence = ancien


class TestPartieEnReseau(AvecDeuxJeux):

    def setUp(self):
        super().setUp()
        self.connecter()
        self.busHote, self.jeuHote = self.creerJeu()
        self.busClient, self.jeuClient = self.creerJeu()
        self.relais = RelaisEvenements(self.busHote, self.jeuHote)
        self.interpolateur = Interpolateur(0)

        self.jeuHote.initialiserVariable(1, graine=8, nombreJoueurs=2, mode=HOTE)
        self.hote.envoyer(1, dict(self.jeuHote.exporterDebut(), index=1))
        debut = self.recevoirClient("debut")
        self.jeuClient.initialiserClient(debut, debut["index"])

    def recevoirClient(self, type):
        trouve = []

        def lire():
            for message in self.client.recevoir():
                if message["t"] == "evts":
                    republier(self.busClient, self.jeuClient, message["l"])
                elif message["t"] == "etat":
                    self.interpolateur.ajouter(message)
                if message["t"] == type:
                    trouve.append(message)
            return trouve
        self.assertTrue(attendre(lire), f"message {type} jamais reçu")
        return trouve[-1]

    def imageHote(self):
        """Une image de jeu côté hôte : messages des clients, simulation, envoi de l'état et des événements"""
        for index, message in self.hote.mettreAJour():
            if message["t"] == "joueur":
                self.jeuHote.recevoirJoueurDistant(index, message)
        self.jeuHote.updateJeu(1 / 60)
        evenementsNotes = self.relais.extraire()
        if evenementsNotes:
            self.hote.diffuser({"t": "evts", "l": evenementsNotes})
        self.hote.diffuser(self.jeuHote.exporterEtat())

    def test_meme_labyrinthe_et_memes_monstres(self):
        self.assertEqual(self.jeuClient.recupLabyrinthe().grille, self.jeuHote.recupLabyrinthe().grille)
        self.assertEqual([e.name for e in self.jeuClient.recupEnnemis()], [e.name for e in self.jeuHote.recupEnnemis()])
        self.assertEqual(self.jeuClient.recupMode(), CLIENT)
        self.assertEqual(len(self.jeuClient.recupJoueurs()), 2)
        self.assertIs(self.jeuClient.recupJoueur(), self.jeuClient.recupJoueurs()[1])

    def test_le_client_recoit_le_monde(self):
        monstre = self.jeuHote.recupEnnemis()[0]
        self.imageHote()
        self.recevoirClient("etat")
        self.jeuClient.appliquerEtat(self.interpolateur.etat())

        self.assertEqual(self.jeuClient.recupEnnemis()[0].getPosition(), pygame.Vector2(round(monstre.getPosition().x, 3), round(monstre.getPosition().y, 3)))
        types = sorted(item.typeItem.value for item in self.jeuClient.recupItems())
        self.assertEqual(types, sorted(item.typeItem.value for item in self.jeuHote.recupItems()))
        self.jeuClient.updateClient(1 / 60)
        self.jeuClient.dessiner()

    def test_le_client_deplace_son_personnage_chez_l_hote(self):
        joueurClient = self.jeuClient.recupJoueur()
        joueurClient.setPosition(joueurClient.getPosition() + pygame.Vector2(0.2, 0))
        self.client.envoyer(self.jeuClient.etatPourHote())
        attendre(lambda: (self.imageHote() or True) and self.jeuHote.recupJoueurs()[1].getPosition().distance_to(joueurClient.getPosition()) < 1e-3)

        self.assertAlmostEqual(self.jeuHote.recupJoueurs()[1].getPosition().x, joueurClient.getPosition().x, places=3)

    def test_le_tir_du_client_est_execute_par_l_hote(self):
        self.jeuClient.gererEvenement(pygame.event.Event(pygame.KEYDOWN, key=config.touches["Tirer"]))
        self.client.envoyer(self.jeuClient.etatPourHote())
        joueurHote = self.jeuHote.recupJoueurs()[1]
        attendre(lambda: (self.imageHote() or True) and joueurHote.munition_barillet < config.barrilet_capacity)

        self.assertEqual(joueurHote.munition_barillet, config.barrilet_capacity - 1)
        self.assertEqual(self.jeuHote.recupJoueurs()[0].munition_barillet, config.barrilet_capacity)

    def test_le_signal_du_client_arrive_chez_tout_le_monde(self):
        recus = []
        self.busClient.abonner(evenements.SIGNAL_JOUEUR, lambda joueur, texte, **_: recus.append(joueur))
        self.jeuClient.gererEvenement(pygame.event.Event(pygame.KEYDOWN, key=config.touches["Signaler"]))
        self.client.envoyer(self.jeuClient.etatPourHote())
        attendre(lambda: (self.imageHote() or True) and bool(self.recevoirClient("evts")) and bool(recus))

        self.assertIs(recus[0], self.jeuClient.recupJoueurs()[1])  # J2 a signalé, et tout le monde le voit

    def test_la_roulade_du_client_le_protege_chez_l_hote(self):
        self.jeuClient.recupJoueur().commencerRoulade(pygame.Vector2(1, 0))
        self.client.envoyer(self.jeuClient.etatPourHote())
        joueurHote = self.jeuHote.recupJoueurs()[1]
        attendre(lambda: (self.imageHote() or True) and joueurHote.enRoulade())
        self.assertTrue(joueurHote.estInvulnerable())

    def test_les_evenements_de_l_hote_sont_rejoues(self):
        recus = []
        self.busClient.abonner(evenements.TIR, lambda joueur, direction, **_: recus.append(joueur))
        self.jeuHote.gererEvenement(pygame.event.Event(pygame.KEYDOWN, key=config.touches["Tirer"]))
        self.imageHote()
        self.recevoirClient("evts")

        self.assertIs(recus[0], self.jeuClient.recupJoueurs()[0])  # le tireur est J1, retrouvé chez le client

    def test_la_cle_est_a_toute_l_equipe(self):
        cle = next(item for item in self.jeuHote.recupItems() if item.typeItem == TypeItem.CLE)
        for ennemi in self.jeuHote.recupEnnemis():
            ennemi.setPosition(pygame.Vector2(-50, -50))
        self.jeuHote.recupJoueurs()[1].setPosition(cle.getPosition())
        for _ in range(30):
            self.jeuHote.updateJeu(1 / 60)

        self.assertTrue(all(joueur.aCle for joueur in self.jeuHote.recupJoueurs()))

    def test_defaite_seulement_quand_tous_sont_tombes(self):
        joueurs = self.jeuHote.recupJoueurs()
        joueurs[0].health = 0
        self.assertEqual(self.jeuHote.updateJeu(1 / 60), "jeu")

        joueurs[1].health = 0
        self.assertEqual(self.jeuHote.updateJeu(1 / 60), "finDefaite")

    def test_les_phenomenes_arrivent_chez_le_client(self):
        nombreMonstres = len(self.jeuHote.recupEnnemis())
        self.jeuHote.declencherPhenomene("horde")
        self.jeuHote.declencherPhenomene("seisme")
        self.jeuHote.declencherPhenomene("luneDeSang")
        self.imageHote()
        self.recevoirClient("etat")
        self.jeuClient.appliquerEtat(self.interpolateur.etat())

        self.assertEqual(len(self.jeuClient.recupEnnemis()), nombreMonstres + config.araigneesParNid)
        self.assertEqual([e.name for e in self.jeuClient.recupEnnemis()], [e.name for e in self.jeuHote.recupEnnemis()])
        self.assertEqual(self.jeuClient.recupLabyrinthe().grille, self.jeuHote.recupLabyrinthe().grille)
        self.assertEqual(self.jeuClient.recupPhenomenes().actif(), "luneDeSang")
        self.jeuClient.updateClient(1 / 60)
        self.jeuClient.dessiner()

    def test_classes_armes_et_chapitre_chez_le_client(self):
        self.jeuHote.initialiserVariable(1, graine=8, nombreJoueurs=2, mode=HOTE, classes=["boxeur", "darren"], chapitre=2,
                                         tirAllie=True)
        self.hote.envoyer(1, dict(self.jeuHote.exporterDebut(), index=1))
        debut = self.recevoirClient("debut")
        self.jeuClient.initialiserClient(debut, debut["index"])
        self.assertEqual([j.classe for j in self.jeuClient.recupJoueurs()], ["boxeur", "darren"])
        self.assertEqual((self.jeuClient.recupChapitre(), self.jeuClient.tirAllie()), (2, True))

        darren = self.jeuHote.recupJoueurs()[1]
        darren.appliquerItem(Items(TypeItem.ARME, pygame.Vector2(), "arbalete"))
        self.imageHote()
        self.recevoirClient("etat")
        self.jeuClient.appliquerEtat(self.interpolateur.etat())
        self.assertEqual(self.jeuClient.recupJoueur().armeActuelle, "arbalete")
        self.jeuClient.updateClient(1 / 60)
        self.jeuClient.dessiner()

    def test_deconnexion_d_un_joueur(self):
        self.jeuHote.deconnecterJoueur(1)

        self.assertTrue(self.jeuHote.recupJoueurs()[1].estMort())


class TestSerialisation(AvecDeuxJeux):

    def test_aller_retour(self):
        _, jeu = self.creerJeu()
        jeu.initialiserVariable(0, graine=3, nombreJoueurs=2, mode=HOTE)
        donnees = {"joueur": jeu.recupJoueurs()[1], "ennemi": jeu.recupEnnemis()[2],
                   "position": pygame.Vector2(1.23456, 2), "typeItem": TypeItem.CLE, "texte": "salut"}
        retour = deserialiser(serialiser(donnees, jeu), jeu)

        self.assertIs(retour["joueur"], jeu.recupJoueurs()[1])
        self.assertIs(retour["ennemi"], jeu.recupEnnemis()[2])
        self.assertEqual(retour["position"], pygame.Vector2(1.235, 2))
        self.assertEqual(retour["typeItem"], TypeItem.CLE)
        self.assertEqual(retour["texte"], "salut")


if __name__ == "__main__":
    unittest.main()


class TestScenesMultijoueur(unittest.TestCase):
    """Le parcours complet, par les vrais écrans : salon de l'hôte, connexion du client, partie, victoire"""

    @classmethod
    def setUpClass(cls):
        pygame.init()
        cls.ecran = pygame.display.set_mode(config.screenSize)

    def creerOrdinateur(self):
        from controller.menuController import MenuController
        from controller.reseauController import SceneJeuReseau, SceneMultijoueur, SceneSalonClient, SceneSalonHote, Session
        from controller.scenesJeu import SceneMenu
        from moteur.scenes import GestionnaireScenes
        from view.menuView import MenuView
        from view.salonView import SalonView
        bus, horloge = BusEvenements(), Horloge()
        vue = GameView(self.ecran, [], tailleRenduCase=config.tailleCaseRendu)
        vue.abonner(bus)
        jeu = GameController(vue, bus, horloge)
        menuController = MenuController(MenuView(self.ecran, None), None)
        session = Session(bus, jeu, menuController)
        salon = SalonView(MenuView(self.ecran, None), None)
        scenes = GestionnaireScenes()
        for nom in ("menu", "finVictoire", "finDefaite"):
            scenes.enregistrer(SceneMenu(nom, menuController, session.redirection))
        for scene in (SceneMultijoueur(session, salon), SceneSalonHote(session, salon),
                      SceneSalonClient(session, salon), SceneJeuReseau(session, salon, horloge)):
            scenes.enregistrer(scene)
        return scenes, session, jeu

    def setUp(self):
        self.ancienPort = config.portReseau
        config.portReseau = 0  # port choisi par le système : pas de conflit
        self.scenesHote, self.sessionHote, self.jeuHote = self.creerOrdinateur()
        self.scenesClient, self.sessionClient, self.jeuClient = self.creerOrdinateur()

    def tearDown(self):
        config.portReseau = self.ancienPort
        self.sessionHote.fermer()
        self.sessionClient.fermer()

    def image(self):
        for scenes in (self.scenesHote, self.scenesClient):
            scenes.mettreAJour(1 / 60)
            scenes.dessiner()

    def test_partie_complete(self):
        self.scenesHote.changer("salonHote")
        port = self.sessionHote.hote.port

        # Le client tape l'adresse puis Entrée
        self.scenesClient.changer("salonClient")
        salon = self.scenesClient._GestionnaireScenes__scenes["salonClient"]
        salon.adresse = ""
        for caractere in f"127.0.0.1:{port}":
            self.scenesClient.gererEvenement(pygame.event.Event(pygame.KEYDOWN, key=0, unicode=caractere))
        self.scenesClient.gererEvenement(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN, unicode="\r"))
        self.assertTrue(attendre(lambda: (self.image() or True) and len(self.sessionHote.hote.joueurs()) == 1))
        self.assertTrue(attendre(lambda: (self.image() or True) and self.sessionClient.client.etat == etatsClient.ACCEPTE))

        # L'hôte lance : le client bascule tout seul dans la partie
        self.scenesHote.changer("jeuReseau")
        self.assertTrue(attendre(lambda: (self.image() or True) and self.scenesClient.nomCourant() == "jeuReseau"))
        self.assertEqual(self.jeuClient.recupLabyrinthe().grille, self.jeuHote.recupLabyrinthe().grille)
        self.assertEqual(len(self.jeuHote.recupJoueurs()), 2)
        for _ in range(20):
            self.image()

        # L'hôte gagne : tout le monde voit l'écran de victoire
        joueur = self.jeuHote.recupJoueur()
        joueur.aCle = True
        joueur.setPosition(self.jeuHote.recupFin().getPosition())
        self.assertTrue(attendre(lambda: (self.image() or True) and self.scenesClient.nomCourant() == "finVictoire"))
        self.assertEqual(self.scenesHote.nomCourant(), "finVictoire")

        # « Rejouer » : nouvelle partie ensemble, la connexion est gardée
        self.assertEqual(self.sessionHote.redirection("jeu"), "jeuReseau")
        self.assertEqual(self.sessionClient.redirection("jeu"), "salonClient")

    def test_l_hote_ferme_la_partie(self):
        self.scenesHote.changer("salonHote")
        self.scenesClient.changer("salonClient")
        self.sessionClient.rejoindre(f"127.0.0.1:{self.sessionHote.hote.port}")
        self.assertTrue(attendre(lambda: (self.image() or True) and self.sessionClient.client.etat == etatsClient.ACCEPTE))
        self.scenesHote.changer("jeuReseau")
        self.assertTrue(attendre(lambda: (self.image() or True) and self.scenesClient.nomCourant() == "jeuReseau"))

        self.scenesHote.changer("multijoueur")  # l'hôte quitte : la session se ferme
        self.assertTrue(attendre(lambda: (self.image() or True) and self.scenesClient.nomCourant() == "salonClient"))
        self.assertIn("hôte", self.sessionClient.client.raison)
