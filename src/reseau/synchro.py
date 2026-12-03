"""
Synchronisation d'une partie en réseau :
- les événements de l'hôte (tirs, cris, objets ramassés...) sont rejoués sur le bus des clients :
  leurs sons, particules et secousses marchent sans rien changer ;
- les états reçus sont interpolés pour que le mouvement reste fluide entre deux envois.
"""
import time
from collections import deque

import pygame

from model.Ennemi import Ennemi
from model.Items import TypeItem
from model.objetsLances import ObjetLance
from model.Player import Player
from moteur import evenements

EVENEMENTS_RELAYES = (
    evenements.TIR, evenements.DERNIER_TIR, evenements.TIR_VIDE, evenements.RECHARGE_DEBUT, evenements.RECHARGE_FIN,
    evenements.IMPACT_MUR, evenements.ENNEMI_TOUCHE, evenements.ENNEMI_MORT, evenements.JOUEUR_BLESSE,
    evenements.OBJET_RAMASSE, evenements.FLASH, evenements.POUVOIR_INDISPONIBLE, evenements.FUSEE_LANCEE,
    evenements.LEURRE_LANCE, evenements.LEURRE_JOUE, evenements.CRI, evenements.SORTIE_SCELLEE,
    evenements.SORTIE_OUVERTE, evenements.BRUIT, evenements.MESSAGE, evenements.JOUEUR_TOMBE,
    evenements.SIGNAL_MONSTRE, evenements.LAMPE_VOLEE, evenements.PHENOMENE, evenements.MUR_EFFONDRE,
    evenements.POUVOIR, evenements.ARME_CHANGEE, evenements.COUP_POING, evenements.BULLE, evenements.MONSTRE_CHARME,
    evenements.JOUEUR_REANIME, evenements.FRAGMENT_TROUVE, evenements.RUNE_TROUVEE, evenements.COMBAT_MONSTRES, evenements.SIGNAL_JOUEUR,
    evenements.ROULADE, evenements.ESQUIVE, evenements.SERIE,
    evenements.EXPLOSION, evenements.ARC_ELECTRIQUE, evenements.TELEPORTATION, evenements.EBOULEMENT, evenements.ULTIME,
)


def serialiser(valeur, jeu):
    """Remplace les objets du jeu par des références que l'autre ordinateur sait retrouver"""
    if isinstance(valeur, Player):
        return {"__j": jeu.recupJoueurs().index(valeur)} if valeur in jeu.recupJoueurs() else None
    if isinstance(valeur, Ennemi):
        return {"__e": jeu.recupEnnemis().index(valeur)} if valeur in jeu.recupEnnemis() else None
    if isinstance(valeur, pygame.Vector2):
        return {"__v": [round(valeur.x, 3), round(valeur.y, 3)]}
    if isinstance(valeur, TypeItem):
        return {"__i": valeur.value}
    if isinstance(valeur, ObjetLance):
        return {"__o": getattr(valeur, "id", None)}
    if isinstance(valeur, (str, int, float, bool)) or valeur is None:
        return valeur
    if isinstance(valeur, dict):
        return {cle: serialiser(v, jeu) for cle, v in valeur.items()}
    return None


def deserialiser(valeur, jeu):
    if isinstance(valeur, dict):
        if "__j" in valeur:
            joueurs = jeu.recupJoueurs()
            return joueurs[valeur["__j"]] if 0 <= valeur["__j"] < len(joueurs) else None
        if "__e" in valeur:
            ennemis = jeu.recupEnnemis()
            return ennemis[valeur["__e"]] if 0 <= valeur["__e"] < len(ennemis) else None
        if "__v" in valeur:
            return pygame.Vector2(valeur["__v"])
        if "__i" in valeur:
            return TypeItem(valeur["__i"])
        if "__o" in valeur:
            return next((o for o in jeu.recupObjets() if getattr(o, "id", None) == valeur["__o"]), None)
        return {cle: deserialiser(v, jeu) for cle, v in valeur.items()}
    return valeur


class RelaisEvenements:
    """Côté hôte : note les événements du jeu pour les envoyer aux clients"""

    def __init__(self, bus, jeu) -> None:
        self.__jeu = jeu
        self.__enAttente = []
        for nom in EVENEMENTS_RELAYES:
            bus.abonner(nom, lambda nom=nom, **donnees: self.__noter(nom, donnees))

    def __noter(self, nom: str, donnees: dict) -> None:
        self.__enAttente.append([nom, serialiser(donnees, self.__jeu)])

    def extraire(self) -> list:
        evenementsNotes, self.__enAttente = self.__enAttente, []
        return evenementsNotes

    def vider(self) -> None:
        self.__enAttente = []


def republier(bus, jeu, liste: list) -> None:
    """Côté client : rejoue les événements de l'hôte sur le bus local"""
    for nom, donnees in liste:
        if nom not in EVENEMENTS_RELAYES:
            continue
        donnees = deserialiser(donnees, jeu)
        if any(valeur is None for cle, valeur in donnees.items() if cle in ("joueur", "ennemi", "source")):
            continue  # référence inconnue (monstre ou joueur pas encore créé) : on ignore
        bus.publier(nom, **donnees)


def __melanger(a: list, b: list, alpha: float) -> list:
    """Interpole les deux premières valeurs (x, y) de chaque ligne, garde le reste du plus récent"""
    if len(a) != len(b):
        return b
    resultat = []
    for ligneA, ligneB in zip(a, b):
        ligne = list(ligneB)
        ligne[0] = ligneA[0] + (ligneB[0] - ligneA[0]) * alpha
        ligne[1] = ligneA[1] + (ligneB[1] - ligneA[1]) * alpha
        resultat.append(ligne)
    return resultat


melanger = __melanger


class Interpolateur:
    """
    Garde les derniers états reçus et fournit l'état « un peu dans le passé » (retard),
    obtenu en mélangeant les deux états qui l'encadrent : le mouvement reste fluide même si
    les paquets arrivent irrégulièrement.
    """

    def __init__(self, retard: float) -> None:
        self.__retard = retard
        self.__etats: deque = deque(maxlen=10)

    def ajouter(self, etat: dict, temps: float = None) -> None:
        self.__etats.append((time.perf_counter() if temps is None else temps, etat))

    def vider(self) -> None:
        self.__etats.clear()

    def etat(self, maintenant: float = None) -> dict | None:
        if not self.__etats:
            return None
        cible = (time.perf_counter() if maintenant is None else maintenant) - self.__retard
        precedent = None
        for temps, etat in self.__etats:
            if temps >= cible:
                if precedent is None:
                    return etat
                tempsA, etatA = precedent
                alpha = (cible - tempsA) / (temps - tempsA) if temps > tempsA else 1.0
                melange = dict(etat)
                melange["j"] = melanger(etatA["j"], etat["j"], alpha)
                melange["e"] = melanger(etatA["e"], etat["e"], alpha)
                return melange
            precedent = (temps, etat)
        return self.__etats[-1][1]
