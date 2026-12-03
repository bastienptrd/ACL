import socket
import threading

import config
from reseau.connexion import Connexion
from reseau.protocole import VERSION

CONNEXION, ATTENTE, ACCEPTE, REFUSE, ERREUR, PERDU = "connexion", "attente", "accepte", "refuse", "erreur", "perdu"


class Client:
    """Se connecte à un hôte (en arrière-plan : le jeu ne se fige pas pendant la tentative)"""

    def __init__(self, adresse: str, port: int = None, nom: str = "Joueur") -> None:
        self.adresse = adresse.strip()
        self.port = config.portReseau if port is None else port
        if self.adresse.count(":") == 1:  # « 192.168.1.12:50505 » : port précisé
            hote, _, texte = self.adresse.partition(":")
            if texte.isdigit():
                self.adresse, self.port = hote, int(texte)
        self.nom = nom
        self.etat = CONNEXION
        self.raison = ""
        self.index = None
        self.__connexion: Connexion | None = None
        threading.Thread(target=self.__connecter, daemon=True).start()

    def __connecter(self) -> None:
        try:
            sock = socket.create_connection((self.adresse, self.port), timeout=config.delaiConnexion)
        except OSError as erreur:
            self.etat = ERREUR
            self.raison = f"Impossible de joindre {self.adresse} ({erreur.strerror or erreur})."
            return
        self.__connexion = Connexion(sock)
        self.__connexion.envoyer({"t": "bonjour", "version": VERSION, "nom": self.nom})
        self.etat = ATTENTE

    def recevoir(self) -> list[dict]:
        """Messages de jeu reçus ; gère l'accueil (bienvenue / refus) et la perte de connexion"""
        if self.__connexion is None:
            return []
        messages = []
        for message in self.__connexion.recevoir():
            if message["t"] == "bienvenue":
                self.index = message["index"]
                self.etat = ACCEPTE
            elif message["t"] == "refus":
                self.etat = REFUSE
                self.raison = message.get("raison", "Refusé par l'hôte.")
            else:
                messages.append(message)
        if not self.__connexion.ouverte and self.etat in (ATTENTE, ACCEPTE):
            self.etat = PERDU
            self.raison = "La connexion avec l'hôte a été perdue."
        return messages

    def silence(self) -> float:
        """Secondes sans nouvelles de l'hôte"""
        return 0.0 if self.__connexion is None else self.__connexion.silence()

    def envoyer(self, message: dict) -> bool:
        return self.__connexion is not None and self.__connexion.envoyer(message)

    def fermer(self) -> None:
        if self.__connexion is not None:
            self.__connexion.fermer()
