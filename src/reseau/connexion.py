import queue
import socket
import threading
import time
from collections import deque

import config
from reseau.protocole import Lecteur, encoder

# Messages qu'on peut remplacer par le plus récent s'ils n'ont pas encore pu partir : seul le dernier compte
REMPLACABLES = ("etat",)


class Connexion:
    """
    Une connexion TCP : un fil de réception range les messages dans une file,
    un fil d'envoi expédie ceux du jeu. Le jeu ne bloque jamais, même si le réseau rame :
    les états du monde en retard sont remplacés par le plus récent au lieu de s'accumuler.
    """

    def __init__(self, sock: socket.socket) -> None:
        self.__sock = sock
        self.__sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)  # pas de regroupement : moins de latence
        try:
            # Détecte un ordinateur disparu (wifi coupé) au lieu d'attendre indéfiniment
            self.__sock.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
        except OSError:
            pass
        self.__sock.settimeout(None)
        self.__file: queue.Queue = queue.Queue()
        self.__aEnvoyer: deque = deque()  # [type, octets]
        self.__octetsEnAttente = 0
        self.__enCours = False  # un paquet est en train de partir
        self.__condition = threading.Condition()
        self.dernierMessage = time.monotonic()
        self.ouverte = True
        threading.Thread(target=self.__recevoir, daemon=True).start()
        threading.Thread(target=self.__expedier, daemon=True).start()

    def __recevoir(self) -> None:
        lecteur = Lecteur()
        try:
            while self.ouverte:
                donnees = self.__sock.recv(65536)
                if not donnees:
                    break
                self.dernierMessage = time.monotonic()
                for message in lecteur.ajouter(donnees):
                    self.__file.put(message)
        except (OSError, ValueError):
            pass
        finally:
            self.__fermerEnvois()

    def __expedier(self) -> None:
        try:
            while True:
                with self.__condition:
                    while self.ouverte and not self.__aEnvoyer:
                        self.__condition.wait()
                    if not self.ouverte:
                        return
                    # On envoie tout ce qui attend en un seul paquet
                    paquet = b"".join(octets for _, octets in self.__aEnvoyer)
                    self.__aEnvoyer.clear()
                    self.__octetsEnAttente = 0
                    self.__enCours = True
                self.__sock.sendall(paquet)
                with self.__condition:
                    self.__enCours = False
                    self.__condition.notify_all()
        except OSError:
            self.__fermerEnvois()

    def __fermerEnvois(self) -> None:
        with self.__condition:
            self.ouverte = False
            self.__condition.notify_all()

    def envoyer(self, message: dict) -> bool:
        """Met le message en file d'envoi (ne bloque jamais)"""
        if not self.ouverte:
            return False
        type, octets = message.get("t"), encoder(message)
        with self.__condition:
            if type in REMPLACABLES:
                for attente in self.__aEnvoyer:
                    if attente[0] == type:
                        # L'état précédent n'est pas encore parti : il est périmé, on le remplace
                        self.__octetsEnAttente += len(octets) - len(attente[1])
                        attente[1] = octets
                        self.__condition.notify_all()
                        return True
            self.__aEnvoyer.append([type, octets])
            self.__octetsEnAttente += len(octets)
            trop = self.__octetsEnAttente > config.tailleMaxEnvoisEnAttente
            self.__condition.notify_all()
        if trop:
            # L'autre ordinateur ne lit plus rien depuis longtemps : on abandonne
            self.fermer()
            return False
        return True

    def silence(self) -> float:
        """Secondes depuis la dernière donnée reçue"""
        return time.monotonic() - self.dernierMessage

    def recevoir(self) -> list[dict]:
        """Tous les messages arrivés depuis le dernier appel"""
        messages = []
        while True:
            try:
                messages.append(self.__file.get_nowait())
            except queue.Empty:
                return messages

    def fermer(self) -> None:
        """Ferme la connexion, après avoir laissé un instant partir ce qui restait (un message d'adieu par exemple)"""
        with self.__condition:
            self.__condition.wait_for(lambda: not self.ouverte or (not self.__aEnvoyer and not self.__enCours),
                                      timeout=config.delaiDerniersEnvois)
        self.__fermerEnvois()
        try:
            self.__sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        self.__sock.close()
