import math
import random

import config


class Lampe:
    """
    Comportement de la lampe : elle vit (léger frémissement), scintille quand la pile est faible
    et se coupe par moments, de plus en plus souvent à mesure que la pile se vide.
    """

    def __init__(self, graine: int = None) -> None:
        self.__aleatoire = random.Random(graine)
        self.__temps = 0.0
        self.__tempsCoupure = 0.0
        self.__intensite = 1.0

    def mettreAJour(self, dt: float, charge: float) -> float:
        """
        :param charge: charge de la pile entre 0 et 1
        :return: intensité de la lampe entre 0 et 1
        """
        self.__temps += dt
        charge = min(1.0, max(0.0, charge))
        if charge <= 0:
            self.__intensite = 0.0
            return self.__intensite

        if self.__tempsCoupure > 0:
            self.__tempsCoupure -= dt
            self.__intensite = config.intensiteLampeCoupee
            return self.__intensite

        base = 0.45 + 0.55 * charge
        t = self.__temps
        if charge < config.seuilLampeFaible:
            faiblesse = 1 - charge / config.seuilLampeFaible  # 0 au seuil, 1 pile vide
            if self.__aleatoire.random() < config.frequenceCoupuresMax * faiblesse * dt:
                self.__tempsCoupure = self.__aleatoire.uniform(config.dureeCoupureMin, config.dureeCoupureMax)
                self.__intensite = config.intensiteLampeCoupee
                return self.__intensite
            # Scintillement irrégulier (produit de sinus de fréquences sans rapport + bruit)
            onde = abs(math.sin(t * 23.0) * math.sin(t * 7.3 + 1.7))
            base *= 1 - config.amplitudeScintillement * faiblesse * (0.6 * onde + 0.4 * self.__aleatoire.random())
        else:
            base *= 1 - 0.035 * (math.sin(t * 9.1) * math.sin(t * 3.3) + 1) / 2
        self.__intensite = max(0.0, min(1.0, base))
        return self.__intensite

    def forcerCoupure(self, duree: float) -> None:
        """La lampe s'éteint pendant ce temps, quelle que soit sa pile (panne générale)"""
        self.__tempsCoupure = max(self.__tempsCoupure, duree)
        self.__intensite = config.intensiteLampeCoupee

    def definirIntensite(self, intensite: float) -> None:
        """Réseau : le client affiche l'intensité calculée par l'hôte"""
        self.__intensite = float(intensite)
        self.__tempsCoupure = 0.0

    def intensite(self) -> float:
        return self.__intensite

    def estCoupee(self) -> bool:
        return self.__tempsCoupure > 0 or self.__intensite <= config.intensiteLampeCoupee
