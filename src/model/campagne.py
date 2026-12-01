import config

LIBRE = -1  # partie libre : un labyrinthe au hasard, hors de l'histoire


class Campagne:
    """
    Ce que le joueur a choisi avant la partie (classe, chapitre ou partie libre, tir allié)
    et ce qu'il a découvert au fil des parties (chapitres atteints, fragments du journal, runes).
    """

    def __init__(self) -> None:
        self.classe = "survivante"
        self.chapitre = 0  # chapitre choisi (LIBRE pour une partie libre)
        self.chapitreMax = 0  # dernier chapitre débloqué
        self.tirAllie = config.tirAllieParDefaut
        self.fragments: set[int] = set()
        self.runes: set[int] = set()
        self.finVue = False  # l'histoire a été terminée au moins une fois
        self.finSecreteVue = False
        self.recit: dict | None = None  # texte à raconter avant la prochaine partie

    # region Choix
    def changerClasse(self, sens: int) -> None:
        ordre = config.ordreClasses
        self.classe = ordre[(ordre.index(self.classe) + sens) % len(ordre)] if self.classe in ordre else ordre[0]

    def choixPossibles(self) -> list[int]:
        """Chapitres débloqués, puis la partie libre"""
        return list(range(self.chapitreMax + 1)) + [LIBRE]

    def changerChapitre(self, sens: int) -> None:
        choix = self.choixPossibles()
        index = choix.index(self.chapitre) if self.chapitre in choix else 0
        self.chapitre = choix[(index + sens) % len(choix)]

    def estHistoire(self) -> bool:
        return self.chapitre != LIBRE

    def chapitreJoue(self) -> int | None:
        """Numéro du chapitre de la partie, ou None en partie libre"""
        return self.chapitre if self.estHistoire() else None

    def nomChoix(self) -> str:
        if not self.estHistoire():
            return "Partie libre"
        return f"Chapitre {self.chapitre + 1} : {config.chapitres[self.chapitre]['titre']}"
    # endregion

    # region Progression
    def victoire(self) -> bool:
        """
        Chapitre réussi : on débloque le suivant et on y passe.
        :return: True si c'était le dernier chapitre (l'histoire est terminée)
        """
        if not self.estHistoire():
            return False
        if self.chapitre + 1 >= len(config.chapitres):
            self.finVue = True
            if len(self.runes) >= config.nombreRunes:
                self.finSecreteVue = True
            return True
        self.chapitre += 1
        self.chapitreMax = max(self.chapitreMax, self.chapitre)
        return False

    def fragmentManquant(self) -> int | None:
        manquants = [k for k in range(len(config.fragments)) if k not in self.fragments]
        return manquants[0] if manquants else None

    def texteFin(self) -> list[str]:
        dernier = config.chapitres[-1]
        if len(self.runes) >= config.nombreRunes:
            return dernier["finSecrete"]
        return dernier["fin"] + ["", f"Runes trouvées : {len(self.runes)} / {config.nombreRunes}. Il manque quelque chose..."]
    # endregion

    # region Sauvegarde
    def exporter(self) -> dict:
        return {"classe": self.classe, "chapitre": self.chapitre, "chapitreMax": self.chapitreMax, "tirAllie": self.tirAllie,
                "fragments": sorted(self.fragments), "runes": sorted(self.runes), "finVue": self.finVue,
                "finSecreteVue": self.finSecreteVue}

    def importer(self, donnees: dict) -> None:
        if not isinstance(donnees, dict):
            return
        if donnees.get("classe") in config.classes:
            self.classe = donnees["classe"]
        nombre = len(config.chapitres)
        maximum = donnees.get("chapitreMax", 0)
        self.chapitreMax = maximum if isinstance(maximum, int) and 0 <= maximum < nombre else 0
        chapitre = donnees.get("chapitre", 0)
        self.chapitre = chapitre if isinstance(chapitre, int) and (chapitre == LIBRE or 0 <= chapitre <= self.chapitreMax) else 0
        self.tirAllie = donnees.get("tirAllie") is True
        self.fragments = {k for k in donnees.get("fragments", []) if isinstance(k, int) and 0 <= k < len(config.fragments)}
        self.runes = {k for k in donnees.get("runes", []) if isinstance(k, int) and 0 <= k < config.nombreRunes}
        self.finVue = donnees.get("finVue") is True
        self.finSecreteVue = donnees.get("finSecreteVue") is True
    # endregion
