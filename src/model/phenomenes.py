import random

import config

PANNE, LUNE_DE_SANG, VERTIGE, BRUME, SEISME, HORDE, AUBAINE = (
    "panne", "luneDeSang", "vertige", "brume", "seisme", "horde", "aubaine")


class Phenomenes:
    """
    Événements étranges qui frappent tout le labyrinthe de temps en temps (panne de toutes les lampes,
    lune de sang, séisme...). Ce module choisit quand et lesquels : leurs effets sont appliqués par le jeu.
    """

    def __init__(self, difficulte: int = 0, graine: int = None) -> None:
        self.__aleatoire = random.Random(graine)
        self.__difficulte = difficulte
        self.__avantProchain = float(config.delaiPremierPhenomene[difficulte])
        self.__actif: str | None = None
        self.__restant = 0.0
        self.__duree = 0.0
        self.__precedent: str | None = None

    def mettreAJour(self, dt: float) -> str | None:
        """
        :return: nom du phénomène qui commence à cette image, ou None
        """
        if self.__actif is not None:
            self.__restant -= dt
            if self.__restant <= 0:
                self.__actif = None
            return None
        self.__avantProchain -= dt
        if self.__avantProchain > 0:
            return None
        minimum, maximum = config.intervallePhenomene[self.__difficulte]
        self.__avantProchain = self.__aleatoire.uniform(minimum, maximum)
        # Jamais deux fois le même de suite
        choix = {nom: poids for nom, poids in config.poidsPhenomenes.items() if nom != self.__precedent}
        nom = self.__aleatoire.choices(list(choix), weights=list(choix.values()))[0]
        self.declencher(nom)
        return nom

    def reporter(self, secondes: float) -> None:
        """Le prochain phénomène attendra au moins ce temps (répit accordé par le directeur)"""
        self.__avantProchain = max(self.__avantProchain, float(secondes))

    def declencher(self, nom: str) -> None:
        self.__actif = nom
        self.__precedent = nom
        self.__duree = float(config.dureesPhenomenes[nom])
        self.__restant = self.__duree

    def definir(self, nom: str | None, restant: float, duree: float) -> None:
        """Réseau : le client reprend le phénomène en cours chez l'hôte"""
        self.__actif = nom
        self.__restant = float(restant)
        self.__duree = float(duree)

    def actif(self) -> str | None:
        return self.__actif

    def restant(self) -> float:
        return self.__restant if self.__actif else 0.0

    def duree(self) -> float:
        return self.__duree

    def progression(self) -> float:
        """0 au début du phénomène, 1 à la fin"""
        if not self.__actif or self.__duree <= 0:
            return 1.0
        return 1 - max(0.0, self.__restant) / self.__duree

    def avantProchain(self) -> float:
        return self.__avantProchain

    # region Effets en cours
    def facteurVitesseMonstres(self) -> float:
        return config.vitesseLuneDeSang if self.__actif == LUNE_DE_SANG else 1.0

    def facteurPortee(self) -> float:
        return config.porteeBrume if self.__actif == BRUME else 1.0

    def commandesInversees(self) -> bool:
        return self.__actif == VERTIGE
    # endregion
