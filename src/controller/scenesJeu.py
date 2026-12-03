import sons
from controller.gameController import GameController
from controller.menuController import MenuController
from model.campagne import Campagne
from moteur.horloge import Horloge
from moteur.scenes import Scene

# Écrans gérés entièrement par le MenuController
ECRANS_MENU = ("menu", "parametre", "audio", "commande", "finVictoire", "finDefaite")


def formaterTemps(secondes: float) -> str:
    """125.37 -> "2:05.3" """
    minutes, reste = divmod(max(0.0, secondes), 60)
    return f"{int(minutes)}:{reste:04.1f}"


def lignesFinPartie(statistiques: dict, record: float | None, nouveauRecord: bool) -> list[str]:
    """Lignes de statistiques affichées sur les écrans de fin"""
    tirs = statistiques.get("tirs", 0)
    precision = round(100 * statistiques.get("touches", 0) / tirs) if tirs else 0
    lignes = [f"Temps : {formaterTemps(statistiques.get('temps', 0))}"]
    if nouveauRecord:
        lignes[0] += "  -  Nouveau record !"
    elif record is not None:
        lignes[0] += f"  -  Record : {formaterTemps(record)}"
    lignes.append(f"Monstres tués : {statistiques.get('monstresTues', 0)}   Précision : {precision} %"
                  f"   Objets : {statistiques.get('objets', 0)}")
    if statistiques.get("graine") is not None:
        lignes.append(f"Graine du labyrinthe : {statistiques['graine']}")
    return lignes


class SceneMenu(Scene):
    """Un écran de menu (principal, paramètres, fin de partie...)"""

    def __init__(self, nom: str, menuController: MenuController, redirection=None) -> None:
        """
        :param redirection: fonction(nom de scène) -> nom de scène, pour détourner un choix (ex : rejouer en réseau)
        """
        super().__init__(nom)
        self.__menuController = menuController
        self.__redirection = redirection

    def gererEvenement(self, event) -> str:
        suivante = self.__menuController.gererEvenement(event, self.nom)
        if self.__redirection is not None and suivante != self.nom:
            suivante = self.__redirection(suivante)
        return suivante

    def dessiner(self) -> None:
        self.__menuController.dessiner(self.nom)


class SceneJeu(Scene):
    """La partie en cours"""

    def __init__(self, gameController: GameController, menuController: MenuController, horloge: Horloge,
                 campagne: Campagne = None) -> None:
        super().__init__("jeu")
        self.__gameController = gameController
        self.__menuController = menuController
        self.__horloge = horloge
        self.__campagne = campagne or Campagne()

    def entrer(self, depuis: str | None) -> None:
        if depuis == "pause":
            sons.reprendre()
        else:
            # Depuis le menu ou un écran de fin : nouvelle partie
            self.__gameController.initialiserVariable(self.__menuController.recupererDifficulte(),
                                                      classes=[self.__campagne.classe], chapitre=self.__campagne.chapitreJoue(),
                                                      carte=self.__campagne.carteJouee())
        self.__horloge.reprendre()

    def quitter(self, vers: str) -> None:
        if vers == "pause":
            self.__horloge.mettreEnPause()
            sons.mettreEnPause()  # les sons de la partie reprendront là où ils étaient

    def gererEvenement(self, event) -> str:
        return self.__gameController.gererEvenement(event)

    def mettreAJour(self, dt: float) -> str:
        return self.__gameController.updateJeu(self.__horloge.avancer(dt))

    def dessiner(self) -> None:
        self.__gameController.dessiner()


class ScenePause(Scene):
    """Menu pause dessiné par-dessus la partie figée"""

    fondu = False

    def __init__(self, gameController: GameController, menuController: MenuController) -> None:
        super().__init__("pause")
        self.__gameController = gameController
        self.__menuController = menuController

    def quitter(self, vers: str) -> None:
        if vers != "jeu":
            sons.couperTout()  # on abandonne la partie : ses sons ne reprendront pas

    def gererEvenement(self, event) -> str:
        return self.__menuController.gererEvenement(event, self.nom)

    def dessiner(self) -> None:
        self.__gameController.dessiner()
        self.__menuController.dessiner(self.nom)
