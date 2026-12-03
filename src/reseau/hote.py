import socket
import threading

import config
from reseau.connexion import Connexion
from reseau.protocole import VERSION


def adressesLocales() -> list[str]:
    """Adresses IP de cet ordinateur sur le réseau local (celles à donner aux autres joueurs)"""
    adresses = []
    try:
        # Aucune donnée n'est envoyée : on demande juste quelle interface servirait à sortir
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sonde:
            sonde.connect(("10.255.255.255", 1))
            adresses.append(sonde.getsockname()[0])
    except OSError:
        pass
    try:
        for adresse in socket.gethostbyname_ex(socket.gethostname())[2]:
            if adresse not in adresses and not adresse.startswith("127."):
                adresses.append(adresse)
    except OSError:
        pass
    return adresses or ["127.0.0.1"]


class ClientDistant:
    def __init__(self, connexion: Connexion) -> None:
        self.connexion = connexion
        self.index = None  # numéro du joueur (1, 2, 3) une fois accepté
        self.nom = "?"


class Hote:
    """
    Accueille les joueurs (jusqu'à joueursMax en comptant l'hôte), vérifie qu'ils ont la même version,
    puis relaie leurs messages au jeu et diffuse l'état du monde.
    """

    def __init__(self, port: int = None, joueursMax: int = None) -> None:
        self.port = config.portReseau if port is None else port
        self.__joueursMax = joueursMax or config.joueursMax
        self.__clients: list[ClientDistant] = []
        self.__verrou = threading.Lock()
        self.partieEnCours = False
        self.__serveur = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.__serveur.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.__serveur.bind(("", self.port))
        self.port = self.__serveur.getsockname()[1]  # utile si on a demandé le port 0 (choisi par le système)
        self.__serveur.listen()
        self.ouvert = True
        threading.Thread(target=self.__accepter, daemon=True).start()

    def __accepter(self) -> None:
        while self.ouvert:
            try:
                sock, _ = self.__serveur.accept()
            except OSError:
                return
            with self.__verrou:
                self.__clients.append(ClientDistant(Connexion(sock)))

    def joueurs(self) -> list[ClientDistant]:
        """Clients acceptés, par numéro de joueur"""
        with self.__verrou:
            return sorted((c for c in self.__clients if c.index is not None), key=lambda c: c.index)

    def __indexLibre(self) -> int | None:
        pris = {client.index for client in self.__clients if client.index is not None}
        for index in range(1, self.__joueursMax):
            if index not in pris:
                return index
        return None

    def mettreAJour(self) -> list[tuple[int, dict]]:
        """
        Traite les nouveaux arrivants et les départs.
        :return: messages de jeu reçus : (numéro du joueur, message). Un départ donne (numéro, {"t": "depart"}).
        """
        recus = []
        with self.__verrou:
            clients = list(self.__clients)
        for client in clients:
            for message in client.connexion.recevoir():
                if message["t"] == "bonjour" and client.index is None:
                    self.__accueillir(client, message)
                elif client.index is not None:
                    recus.append((client.index, message))
            if self.partieEnCours and client.index is not None and client.connexion.silence() > config.delaiSilence:
                client.connexion.fermer()  # plus aucune nouvelle pendant la partie : wifi coupé
            if not client.connexion.ouverte:
                with self.__verrou:
                    if client in self.__clients:
                        self.__clients.remove(client)
                if client.index is not None:
                    recus.append((client.index, {"t": "depart"}))
        return recus

    def __accueillir(self, client: ClientDistant, message: dict) -> None:
        raison = None
        if message.get("version") != VERSION:
            raison = f"Version différente de l'hôte ({message.get('version')} contre {VERSION})."
        elif self.partieEnCours:
            raison = "Une partie est déjà en cours."
        else:
            with self.__verrou:
                index = self.__indexLibre()
            if index is None:
                raison = "La partie est complète."
        if raison:
            client.connexion.envoyer({"t": "refus", "raison": raison})
            client.connexion.fermer()
            return
        client.index = index
        client.nom = str(message.get("nom", f"J{index + 1}"))[:16]
        client.connexion.envoyer({"t": "bienvenue", "index": index, "version": VERSION})

    def diffuser(self, message: dict) -> None:
        for client in self.joueurs():
            client.connexion.envoyer(message)

    def envoyer(self, index: int, message: dict) -> None:
        for client in self.joueurs():
            if client.index == index:
                client.connexion.envoyer(message)

    def fermer(self) -> None:
        self.ouvert = False
        try:
            self.__serveur.close()
        except OSError:
            pass
        with self.__verrou:
            for client in self.__clients:
                client.connexion.fermer()
            self.__clients = []
