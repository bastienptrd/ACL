import config


class Horloge:
    """
    Horloge de jeu : elle n'avance que quand on lui donne du temps, peut être mise en pause
    et borne les gros sauts (fenêtre déplacée, chargement...) pour éviter que les entités
    traversent les murs. Remplace time.time() dans la logique : le jeu devient testable.
    """

    def __init__(self, dtMax: float = None) -> None:
        self.__dtMax = config.dtMax if dtMax is None else dtMax
        self.__temps = 0.0
        self.__enPause = False

    def avancer(self, dtReel: float) -> float:
        """
        :param dtReel: temps réel écoulé depuis la dernière image (en secondes)
        :return: temps de jeu à simuler (0 en pause, jamais plus que dtMax)
        """
        if self.__enPause or dtReel <= 0:
            return 0.0
        dt = min(dtReel, self.__dtMax)
        self.__temps += dt
        return dt

    def mettreEnPause(self) -> None:
        self.__enPause = True

    def reprendre(self) -> None:
        self.__enPause = False

    def estEnPause(self) -> bool:
        return self.__enPause

    def maintenant(self) -> float:
        """Temps de jeu écoulé depuis la dernière réinitialisation (en secondes)"""
        return self.__temps

    def reinitialiser(self) -> None:
        self.__temps = 0.0
        self.__enPause = False
