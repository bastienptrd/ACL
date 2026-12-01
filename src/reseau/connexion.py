import queue
import socket
import threading

from reseau.protocole import Lecteur, encoder


class Connexion:
    """
    Une connexion TCP : un fil de réception range les messages dans une file,
    le jeu les récupère à chaque image sans jamais attendre.
    """

    def __init__(self, sock: socket.socket) -> None:
        self.__sock = sock
        self.__sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)  # pas de regroupement : moins de latence
        self.__sock.settimeout(None)
        self.__file: queue.Queue = queue.Queue()
        self.__verrou = threading.Lock()
        self.ouverte = True
        threading.Thread(target=self.__recevoir, daemon=True).start()

    def __recevoir(self) -> None:
        lecteur = Lecteur()
        try:
            while self.ouverte:
                donnees = self.__sock.recv(65536)
                if not donnees:
                    break
                for message in lecteur.ajouter(donnees):
                    self.__file.put(message)
        except (OSError, ValueError):
            pass
        finally:
            self.ouverte = False

    def envoyer(self, message: dict) -> bool:
        if not self.ouverte:
            return False
        try:
            with self.__verrou:
                self.__sock.sendall(encoder(message))
            return True
        except OSError:
            self.ouverte = False
            return False

    def recevoir(self) -> list[dict]:
        """Tous les messages arrivés depuis le dernier appel"""
        messages = []
        while True:
            try:
                messages.append(self.__file.get_nowait())
            except queue.Empty:
                return messages

    def fermer(self) -> None:
        self.ouverte = False
        try:
            self.__sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        self.__sock.close()
