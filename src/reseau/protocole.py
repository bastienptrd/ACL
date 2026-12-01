"""
Format des messages entre l'hôte et les clients : un objet JSON par ligne, sur une connexion TCP.
"""
import json

# Doit être identique chez l'hôte et les clients (sinon les messages ne correspondent plus)
VERSION = "3.4.0"


def encoder(message: dict) -> bytes:
    return json.dumps(message, separators=(",", ":"), ensure_ascii=False).encode("utf-8") + b"\n"


class Lecteur:
    """Reconstitue les messages : TCP peut couper ou regrouper les lignes n'importe où"""

    def __init__(self, tailleMax: int = 4_000_000) -> None:
        self.__tampon = b""
        self.__tailleMax = tailleMax

    def ajouter(self, donnees: bytes) -> list[dict]:
        self.__tampon += donnees
        if len(self.__tampon) > self.__tailleMax:
            raise ValueError("message trop long")
        messages = []
        while b"\n" in self.__tampon:
            ligne, self.__tampon = self.__tampon.split(b"\n", 1)
            if not ligne.strip():
                continue
            message = json.loads(ligne.decode("utf-8"))
            if isinstance(message, dict) and "t" in message:
                messages.append(message)
        return messages
