"""
Parties en réseau : la session (hôte ou client) et les scènes du multijoueur.
L'hôte simule le monde et l'envoie ; chaque client déplace son propre personnage et affiche le monde reçu.
"""
import time

import pygame

import config
from controller.gameController import CLIENT, HOTE, GameController
from controller.menuController import MenuController
from controller.scenesJeu import lignesFinPartie
from model.campagne import Campagne
from moteur.horloge import Horloge
from moteur.scenes import Scene
from reseau import client as etatsClient
from reseau.client import Client
from reseau.hote import Hote, adressesLocales
from reseau.synchro import Interpolateur, RelaisEvenements, republier
from view.salonView import SalonView

FINS = ("finVictoire", "finDefaite")


class Session:
    """La connexion en cours (hôte ou client), partagée par les scènes du multijoueur"""

    def __init__(self, bus, jeu: GameController, menuController: MenuController, campagne: Campagne = None) -> None:
        self.bus = bus
        self.campagne = campagne or Campagne()
        self.jeu = jeu
        self.menuController = menuController
        self.hote: Hote | None = None
        self.client: Client | None = None
        self.debutEnAttente: dict | None = None  # client : partie reçue, à lancer en entrant dans la scène de jeu
        self.interpolateur = Interpolateur(config.retardInterpolation)
        self.relais = RelaisEvenements(bus, jeu)
        self.erreur = ""

    def estActive(self) -> bool:
        return self.hote is not None or self.client is not None

    def ouvrirHote(self) -> bool:
        self.fermer()
        try:
            self.hote = Hote()
            self.erreur = ""
            return True
        except OSError as erreur:
            self.erreur = f"Impossible d'ouvrir le port {config.portReseau} ({erreur.strerror or erreur})."
            return False

    def rejoindre(self, adresse: str) -> None:
        self.fermer()
        self.client = Client(adresse, nom=config.pseudo)

    def fermer(self) -> None:
        if self.hote is not None:
            self.hote.diffuser({"t": "fermeture"})
            self.hote.fermer()
        if self.client is not None:
            self.client.fermer()
        self.hote = self.client = None
        self.debutEnAttente = None
        self.interpolateur.vider()

    def redirection(self, nom: str) -> str:
        """Choix des écrans de fin en réseau : rejouer ensemble, ou quitter la session"""
        if not self.estActive():
            return nom
        if nom == "jeu":
            return "jeuReseau" if self.hote is not None else "salonClient"
        if nom == "menu":
            self.fermer()
        return nom


class SceneMultijoueur(Scene):
    def __init__(self, session: Session, vue: SalonView) -> None:
        super().__init__("multijoueur")
        self.__session, self.__vue = session, vue

    def gererEvenement(self, event) -> str:
        if (event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE) or self.__vue.boutonRetour.gererEvenement(event):
            return "menu"
        if self.__vue.boutonHeberger.gererEvenement(event):
            return "salonHote"
        if self.__vue.boutonRejoindre.gererEvenement(event):
            return "salonClient"
        if event.type == pygame.KEYDOWN:
            # Le pseudo se tape directement sur cet écran
            if event.key == pygame.K_BACKSPACE:
                config.pseudo = config.pseudo[:-1]
            elif event.unicode and (event.unicode.isalnum() or event.unicode in " -_.'") and len(config.pseudo) < config.longueurMaxPseudo:
                config.pseudo += event.unicode
        return self.nom

    def quitter(self, vers) -> None:
        config.pseudo = config.pseudo.strip() or "Joueur"

    def dessiner(self) -> None:
        self.__vue.dessinerChoix(config.pseudo)


class SceneSalonHote(Scene):
    """Salle d'attente de l'hôte : son adresse, les joueurs connectés, le bouton pour lancer"""

    def __init__(self, session: Session, vue: SalonView) -> None:
        super().__init__("salonHote")
        self.__session, self.__vue = session, vue
        self.__adresses = []

    def entrer(self, depuis) -> None:
        if self.__session.hote is None:
            self.__session.ouvrirHote()
        self.__adresses = adressesLocales()

    def gererEvenement(self, event) -> str:
        if (event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE) or self.__vue.boutonRetour.gererEvenement(event):
            self.__session.fermer()
            return "multijoueur"
        campagne = self.__session.campagne
        if event.type == pygame.KEYDOWN:
            # Classe de l'hôte, chapitre (ou partie libre) et tir allié
            if event.key in (pygame.K_LEFT, pygame.K_RIGHT):
                campagne.changerClasse(1 if event.key == pygame.K_RIGHT else -1)
            elif event.key in (pygame.K_UP, pygame.K_DOWN):
                campagne.changerChapitre(1 if event.key == pygame.K_DOWN else -1)
            elif event.key == pygame.K_t:
                campagne.tirAllie = not campagne.tirAllie
            elif event.key == pygame.K_m:
                campagne.changerMode()
        if self.__session.hote is not None and self.__vue.boutonLancer.gererEvenement(event):
            return "jeuReseau"
        return self.nom

    def mettreAJour(self, dt) -> str:
        hote = self.__session.hote
        if hote is not None:
            # Accueille les nouveaux arrivants, et note la classe choisie par chacun
            for index, message in hote.mettreAJour():
                if message.get("t") == "classe" and message.get("classe") in config.classes:
                    for client in hote.joueurs():
                        if client.index == index:
                            client.classe = message["classe"]
        return self.nom

    def dessiner(self) -> None:
        hote = self.__session.hote
        campagne = self.__session.campagne
        joueurs = [f"J1 : {config.pseudo} (vous) - {config.classes[campagne.classe]['nom']}"] + (
            [f"J{c.index + 1} : {c.nom} - {config.classes[getattr(c, 'classe', 'survivante')]['nom']}" for c in hote.joueurs()] if hote else [])
        difficulte = config.nomsDifficulte[self.__session.menuController.recupererDifficulte()]
        reglages = [f"{campagne.nomChoix()}  (flèches haut / bas)", f"Votre classe : {config.classes[campagne.classe]['nom']}  (gauche / droite)",
                    f"Tir allié : {'OUI - attention aux traîtres' if campagne.tirAllie else 'non'}  (T)",
                    f"Mode : {config.nomsModes[campagne.mode]}  (M)" + ("  - sur la carte choisie, ou l'arène" if campagne.mode != "coop" else "")]
        self.__vue.dessinerHote(self.__adresses, hote.port if hote else config.portReseau, joueurs,
                                self.__session.erreur, difficulte, reglages)


class SceneSalonClient(Scene):
    """Saisie de l'adresse de l'hôte, connexion, puis attente du lancement de la partie"""

    def __init__(self, session: Session, vue: SalonView) -> None:
        super().__init__("salonClient")
        self.__session, self.__vue = session, vue
        self.adresse = config.derniereAdresse

    def __connecte(self) -> bool:
        client = self.__session.client
        return client is not None and client.etat in (etatsClient.CONNEXION, etatsClient.ATTENTE, etatsClient.ACCEPTE)

    def gererEvenement(self, event) -> str:
        if (event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE) or self.__vue.boutonRetour.gererEvenement(event):
            self.__session.fermer()
            return "multijoueur"
        if self.__connecte():
            client = self.__session.client
            if event.type == pygame.KEYDOWN and event.key in (pygame.K_LEFT, pygame.K_RIGHT):
                self.__session.campagne.changerClasse(1 if event.key == pygame.K_RIGHT else -1)
                if client.etat == etatsClient.ACCEPTE:
                    client.envoyer({"t": "classe", "classe": self.__session.campagne.classe})
            return self.nom
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_BACKSPACE:
                self.adresse = self.adresse[:-1]
            elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                self.__connecter()
            elif event.unicode and (event.unicode.isalnum() or event.unicode in ".-:") and len(self.adresse) < 40:
                self.adresse += event.unicode
        if self.__vue.boutonConnexion.gererEvenement(event):
            self.__connecter()
        return self.nom

    def __connecter(self) -> None:
        if self.adresse.strip():
            config.derniereAdresse = self.adresse.strip()
            self.__session.rejoindre(self.adresse)

    def mettreAJour(self, dt) -> str:
        client = self.__session.client
        if client is None:
            return self.nom
        if client.etat == etatsClient.ACCEPTE and not getattr(client, "classeEnvoyee", False):
            client.classeEnvoyee = True  # l'hôte apprend notre classe dès qu'il nous accepte
            client.envoyer({"t": "classe", "classe": self.__session.campagne.classe})
        for message in client.recevoir():
            if message["t"] == "debut":
                self.__session.debutEnAttente = message
                return "jeuReseau"
            if message["t"] == "fermeture":
                client.etat, client.raison = etatsClient.PERDU, "L'hôte a fermé la partie."
        return self.nom

    def dessiner(self) -> None:
        client = self.__session.client
        statut, erreur = "", False
        if client is not None:
            statut = {
                etatsClient.CONNEXION: f"Connexion à {client.adresse}...",
                etatsClient.ATTENTE: "Connecté, en attente de l'hôte...",
                etatsClient.ACCEPTE: f"Vous êtes J{(client.index or 0) + 1}, {config.classes[self.__session.campagne.classe]['nom']} "
                                     f"(gauche / droite pour changer). En attente de l'hôte...",
            }.get(client.etat, client.raison)
            erreur = client.etat in (etatsClient.REFUSE, etatsClient.ERREUR, etatsClient.PERDU)
        self.__vue.dessinerClient(self.adresse, statut, erreur, not self.__connecte())


class SceneJeuReseau(Scene):
    """La partie en réseau, côté hôte comme côté client"""

    def __init__(self, session: Session, vue: SalonView, horloge: Horloge) -> None:
        super().__init__("jeuReseau")
        self.__session, self.__vue, self.__horloge = session, vue, horloge
        self.__menuOuvert = False
        self.__tempsAvantEnvoi = 0.0
        self.__tempsAvantPing = 0.0
        self.__ping: float | None = None

    def entrer(self, depuis) -> None:
        session, jeu = self.__session, self.__session.jeu
        self.__menuOuvert = False
        jeu.entreesLocalesActives = True
        session.relais.vider()
        session.interpolateur.vider()
        if session.hote is not None:
            # Nouvelle partie : les joueurs connectés sont renumérotés J2, J3... dans l'ordre d'arrivée
            clients = session.hote.joueurs()
            for numero, client in enumerate(clients, start=1):
                client.index = numero
            campagne = session.campagne
            classes = [campagne.classe] + [getattr(client, "classe", "survivante") for client in clients]
            jeu.initialiserVariable(session.menuController.recupererDifficulte(), nombreJoueurs=1 + len(clients), mode=HOTE,
                                    classes=classes, chapitre=campagne.chapitreJoue(), tirAllie=campagne.tirAllie,
                                    carte=campagne.carteJouee(), modeJeu=campagne.mode)
            jeu.definirNoms([config.pseudo] + [client.nom for client in clients])
            debut = jeu.exporterDebut()
            for client in clients:
                session.hote.envoyer(client.index, dict(debut, index=client.index))
            session.hote.partieEnCours = True
            for client in clients:
                client.connexion.dernierMessage = time.monotonic()  # le silence du salon ne compte pas
            session.relais.vider()
        elif session.debutEnAttente is not None:
            debut, session.debutEnAttente = session.debutEnAttente, None
            jeu.initialiserClient(debut, debut.get("index", session.client.index or 1))
        self.__horloge.reprendre()

    def quitter(self, vers) -> None:
        if self.__session.hote is not None:
            self.__session.hote.partieEnCours = False
        # Retour au salon après une coupure : on garde le client (fermé) pour afficher la raison
        if vers not in FINS and vers != "salonClient":
            self.__session.fermer()

    def gererEvenement(self, event) -> str:
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self.__menuOuvert = not self.__menuOuvert
            self.__session.jeu.entreesLocalesActives = not self.__menuOuvert
            return self.nom
        if self.__menuOuvert:
            if event.type == pygame.KEYDOWN and event.key == pygame.K_q:
                return "multijoueur"
            return self.nom
        self.__session.jeu.gererEvenement(event)
        return self.nom

    def mettreAJour(self, dt) -> str:
        dtJeu = self.__horloge.avancer(dt)
        self.__tempsAvantEnvoi -= dtJeu
        envoyer = self.__tempsAvantEnvoi <= 0
        if envoyer:
            self.__tempsAvantEnvoi = 1 / config.frequenceEnvoi
        if self.__session.hote is not None:
            return self.__hote(dtJeu, envoyer)
        if self.__session.client is not None:
            return self.__client(dtJeu, envoyer)
        return "menu"

    def __hote(self, dt, envoyer: bool) -> str:
        session, jeu = self.__session, self.__session.jeu
        for index, message in session.hote.mettreAJour():
            if message["t"] == "joueur":
                jeu.recevoirJoueurDistant(index, message)
            elif message["t"] == "depart":
                jeu.deconnecterJoueur(index)
            elif message["t"] == "ping":
                session.hote.envoyer(index, {"t": "pong", "h": message.get("h", 0)})
        resultat = jeu.updateJeu(dt)
        evenementsNotes = session.relais.extraire()
        if evenementsNotes:
            session.hote.diffuser({"t": "evts", "l": evenementsNotes})
        if envoyer or resultat in FINS:
            session.hote.diffuser(jeu.exporterEtat())
        if resultat in FINS:
            if jeu.modeJeu() != "coop":
                # PvP : chacun apprend s'il a gagné ou perdu
                for client in session.hote.joueurs():
                    session.hote.envoyer(client.index, {"t": "fin", "resultat": jeu.resultatPour(client.index), "stats": jeu.recupStatistiques()})
            else:
                session.hote.diffuser({"t": "fin", "resultat": resultat, "stats": jeu.recupStatistiques()})
        return "jeuReseau" if resultat == "jeu" else resultat

    def __client(self, dt, envoyer: bool) -> str:
        session, jeu, client = self.__session, self.__session.jeu, self.__session.client
        for message in client.recevoir():
            if message["t"] == "etat":
                session.interpolateur.ajouter(message)
            elif message["t"] == "evts":
                republier(session.bus, jeu, message["l"])
            elif message["t"] == "fin":
                session.menuController.changerLignesFin(lignesFinPartie(message.get("stats", {}), None, False))
                return message["resultat"]
            elif message["t"] == "pong":
                aller = time.perf_counter() - float(message.get("h", 0))
                if 0 <= aller < 10:
                    self.__ping = aller if self.__ping is None else self.__ping * 0.7 + aller * 0.3
            elif message["t"] == "fermeture":
                client.etat, client.raison = etatsClient.PERDU, "L'hôte a fermé la partie."
        if client.etat == etatsClient.ACCEPTE and client.silence() > config.delaiSilence:
            client.fermer()
            client.etat, client.raison = etatsClient.PERDU, "Plus de nouvelles de l'hôte (wifi coupé ou jeu de l'hôte bloqué)."
        if client.etat in (etatsClient.PERDU, etatsClient.ERREUR, etatsClient.REFUSE):
            return "salonClient"
        etat = session.interpolateur.etat()
        if etat is not None:
            jeu.appliquerEtat(etat)
        jeu.updateClient(dt)
        if envoyer:
            client.envoyer(jeu.etatPourHote())
        self.__tempsAvantPing -= dt
        if self.__tempsAvantPing <= 0:
            self.__tempsAvantPing = config.intervallePing
            client.envoyer({"t": "ping", "h": time.perf_counter()})
        return "jeuReseau"

    def dessiner(self) -> None:
        self.__session.jeu.dessiner()
        session, ecran = self.__session, pygame.display.get_surface()
        if session.client is not None:
            self.__vue.dessinerQualiteReseau(ecran, self.__ping, session.client.silence())
        elif session.hote is not None:
            # L'hôte voit la connexion du joueur le plus en difficulté
            silences = [client.connexion.silence() for client in session.hote.joueurs()]
            if silences:
                self.__vue.dessinerQualiteReseau(ecran, None if max(silences) > 0.5 else 0.0, max(silences), "Réseau")
        if self.__menuOuvert:
            self.__vue.dessinerMenuPartie(pygame.display.get_surface())
