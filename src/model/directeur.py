"""
Le directeur : il observe la tension de la partie et règle le rythme, comme un maître du jeu invisible.
- Quand les joueurs sont submergés (beaucoup de dégâts, des monstres aux trousses), il leur accorde un répit.
- Quand tout est trop calme depuis trop longtemps, il lance une traque : un monstre les a flairés.
Les joueurs ne le voient jamais ; ils sentent seulement que le labyrinthe « respire ».
"""
import config

MONTEE, REPIT = "montee", "repit"
ACTION_REPIT, ACTION_FIN_REPIT, ACTION_TRAQUE = "repit", "finRepit", "traque"


class Directeur:
    def __init__(self, difficulte: int = 0) -> None:
        self.__difficulte = difficulte
        self.tension = 0.0  # de 0 (calme plat) à 100 (panique)
        self.phase = MONTEE
        self.__tempsPhase = 0.0
        self.__tempsCalme = 0.0

    def blessure(self, degats: float) -> None:
        """Des joueurs ont perdu de la vie"""
        self.tension = min(100.0, self.tension + degats * config.tensionParDegat)

    def enRepit(self) -> bool:
        return self.phase == REPIT

    def mettreAJour(self, dt: float, poursuivants: int, vieMinimale: float) -> list[str]:
        """
        :param poursuivants: monstres qui traquent les joueurs de près
        :param vieMinimale: vie (0 à 1) du joueur debout le plus mal en point
        :return: actions à appliquer par le jeu (répit, fin du répit, traque)
        """
        actions = []
        self.tension += poursuivants * config.tensionParPoursuivant * dt
        if vieMinimale < config.vieBasseDirecteur:
            self.tension += config.tensionVieBasse * dt
        if poursuivants == 0:
            self.tension -= config.decroissanceTension * dt
        self.tension = max(0.0, min(100.0, self.tension))

        if self.phase == REPIT:
            self.__tempsPhase -= dt
            if self.__tempsPhase <= 0:
                self.phase = MONTEE
                self.tension = min(self.tension, config.seuilCalmeDirecteur)
                actions.append(ACTION_FIN_REPIT)
            return actions

        if self.tension >= config.seuilPicDirecteur[self.__difficulte]:
            self.phase = REPIT
            self.__tempsPhase = config.dureeRepit[self.__difficulte]
            self.__tempsCalme = 0.0
            actions.append(ACTION_REPIT)
            return actions

        if self.tension < config.seuilCalmeDirecteur:
            self.__tempsCalme += dt
            if self.__tempsCalme >= config.delaiEnnui[self.__difficulte]:
                self.__tempsCalme = 0.0
                actions.append(ACTION_TRAQUE)
        else:
            self.__tempsCalme = 0.0
        return actions
