import config

QUITTER = "quitter"


class Scene:
    """
    Un écran du jeu (menu, partie, pause, fin...).
    gererEvenement et mettreAJour renvoient le nom de la scène suivante (le sien pour rester).
    """

    # False : pas de fondu au noir quand on entre dans cette scène ou qu'on en sort (ex : pause)
    fondu = True

    def __init__(self, nom: str) -> None:
        self.nom = nom

    def entrer(self, depuis: str | None) -> None:
        pass

    def quitter(self, vers: str) -> None:
        pass

    def gererEvenement(self, event) -> str:
        return self.nom

    def mettreAJour(self, dt: float) -> str:
        return self.nom

    def dessiner(self) -> None:
        pass


class GestionnaireScenes:
    """
    Machine à états des scènes : une seule scène active, des transitions explicites
    (quitter l'ancienne, entrer dans la nouvelle) et un fondu au noir entre deux écrans.
    """

    def __init__(self, dureeFondu: float = None) -> None:
        self.__scenes: dict[str, Scene] = {}
        self.__courante: Scene | None = None
        self.__enCours = True
        self.__dureeFondu = config.dureeFonduScene if dureeFondu is None else dureeFondu
        self.__fondu = 0.0
        self.__observateurs = []

    def enregistrer(self, scene: Scene) -> None:
        self.__scenes[scene.nom] = scene

    def observer(self, fonction) -> None:
        """fonction(ancienne, nouvelle) est appelée à chaque changement de scène"""
        self.__observateurs.append(fonction)

    def nomCourant(self) -> str | None:
        return self.__courante.nom if self.__courante else None

    def estEnCours(self) -> bool:
        return self.__enCours

    def changer(self, nom: str) -> None:
        if self.__courante is not None and nom == self.__courante.nom:
            return
        if nom == QUITTER:
            self.__enCours = False
            return
        if nom not in self.__scenes:
            raise KeyError(f"Scène inconnue : {nom}")

        ancienne = self.__courante
        nomAncienne = ancienne.nom if ancienne else None
        if ancienne is not None:
            ancienne.quitter(nom)
        self.__courante = self.__scenes[nom]
        self.__courante.entrer(nomAncienne)
        if self.__courante.fondu and (ancienne is None or ancienne.fondu):
            self.__fondu = self.__dureeFondu
        for fonction in self.__observateurs:
            fonction(nomAncienne, nom)

    def gererEvenement(self, event) -> None:
        if self.__courante is not None:
            self.changer(self.__courante.gererEvenement(event))

    def mettreAJour(self, dt: float) -> None:
        self.__fondu = max(0.0, self.__fondu - dt)
        if self.__courante is not None:
            self.changer(self.__courante.mettreAJour(dt))

    def dessiner(self) -> None:
        if self.__courante is not None:
            self.__courante.dessiner()

    def opaciteFondu(self) -> int:
        """Opacité (0-255) du voile noir de transition à dessiner par-dessus la scène"""
        if self.__dureeFondu <= 0:
            return 0
        return int(255 * self.__fondu / self.__dureeFondu)
