import copy
import json
import os

import config

VERSION_SAUVEGARDE = 2  # 2 : déplacement en ZQSD et lampe aux flèches


def donneesParDefaut() -> dict:
    return {
        "version": VERSION_SAUVEGARDE,
        "parametres": {
            "volumeFond": config.volumeFond,
            "volumeClic": config.volumeClic,
            "touches": dict(config.touches),
            "pleinEcran": config.pleinEcran,
            "tailleFenetre": list(config.screenSize),
            "intensiteSecousse": config.intensiteSecousse,
            "derniereAdresse": config.derniereAdresse,
            "pseudo": config.pseudo,
        },
        "progression": {"difficulte": 0},
        "campagne": {},
        "meilleursTemps": {},
        "deblocages": [],
    }


# Dictionnaires dont les clés sont libres (validées ailleurs) : on les reprend tels quels
CLES_LIBRES = ("touches", "meilleursTemps", "campagne")


def fusionner(base: dict, lu: dict) -> dict:
    """Garde la structure de base, avec les valeurs lues quand elles ont le bon type"""
    resultat = copy.deepcopy(base)
    for cle, valeurBase in base.items():
        if cle not in lu:
            continue
        valeur = lu[cle]
        if isinstance(valeurBase, dict):
            if isinstance(valeur, dict):
                resultat[cle] = dict(valeur) if cle in CLES_LIBRES else fusionner(valeurBase, valeur)
        elif isinstance(valeurBase, bool):
            if isinstance(valeur, bool):
                resultat[cle] = valeur
        elif isinstance(valeurBase, (int, float)):
            if isinstance(valeur, (int, float)) and not isinstance(valeur, bool):
                resultat[cle] = valeur
        elif type(valeurBase) is type(valeur):
            resultat[cle] = valeur
    return resultat


class Sauvegarde:
    """
    Sauvegarde JSON : paramètres, progression, meilleurs temps et déblocages.
    Un fichier absent ou abîmé ne fait jamais planter le jeu : on repart des valeurs par défaut.
    """

    def __init__(self, chemin: str = None) -> None:
        self.chemin = chemin or config.cheminSauvegarde
        self.donnees = donneesParDefaut()

    def charger(self) -> bool:
        """
        :return: True si un fichier valide a été lu
        """
        self.donnees = donneesParDefaut()
        try:
            with open(self.chemin, encoding="utf-8") as fichier:
                lu = json.load(fichier)
        except FileNotFoundError:
            return False
        except (OSError, ValueError):
            # Fichier illisible : on le met de côté pour ne pas l'écraser sans prévenir
            try:
                os.replace(self.chemin, self.chemin + ".corrompu")
            except OSError:
                pass
            return False
        if not isinstance(lu, dict):
            return False
        if lu.get("version", 1) < 2 and isinstance(lu.get("parametres"), dict):
            # Anciennes touches : flèches pour se déplacer, qui servent maintenant à la lampe
            lu["parametres"].pop("touches", None)
        self.donnees = fusionner(self.donnees, lu)
        self.donnees["version"] = VERSION_SAUVEGARDE
        return True

    def ecrire(self) -> bool:
        """Écriture atomique : un plantage pendant l'écriture ne détruit pas l'ancienne sauvegarde"""
        try:
            dossier = os.path.dirname(self.chemin)
            if dossier:
                os.makedirs(dossier, exist_ok=True)
            temporaire = self.chemin + ".tmp"
            with open(temporaire, "w", encoding="utf-8") as fichier:
                json.dump(self.donnees, fichier, indent=2, ensure_ascii=False)
            os.replace(temporaire, self.chemin)
            return True
        except OSError:
            return False

    # region Paramètres
    def appliquerParametres(self) -> None:
        """Recopie les paramètres sauvegardés dans config"""
        parametres = self.donnees["parametres"]
        config.volumeFond = min(1, max(0, parametres["volumeFond"]))
        config.volumeClic = min(1, max(0, parametres["volumeClic"]))
        config.intensiteSecousse = min(1, max(0, parametres["intensiteSecousse"]))
        config.pleinEcran = parametres["pleinEcran"]
        config.derniereAdresse = parametres["derniereAdresse"][:40]
        pseudo = parametres.get("pseudo", config.pseudo)
        if isinstance(pseudo, str) and pseudo.strip():
            config.pseudo = pseudo.strip()[:config.longueurMaxPseudo]
        taille = parametres["tailleFenetre"]
        if len(taille) == 2 and all(isinstance(t, int) and t >= config.tailleFenetreMin for t in taille):
            config.tailleFenetre = tuple(taille)
        for action, touche in parametres["touches"].items():
            if action in config.touches and isinstance(touche, int) and not isinstance(touche, bool):
                config.touches[action] = touche

    def memoriserParametres(self) -> None:
        """Recopie les paramètres actuels de config dans la sauvegarde"""
        self.donnees["parametres"].update({
            "volumeFond": config.volumeFond,
            "volumeClic": config.volumeClic,
            "touches": dict(config.touches),
            "pleinEcran": config.pleinEcran,
            "tailleFenetre": list(config.tailleFenetre),
            "intensiteSecousse": config.intensiteSecousse,
            "derniereAdresse": config.derniereAdresse,
            "pseudo": config.pseudo,
        })
    # endregion

    # region Progression
    def recupDifficulte(self) -> int:
        difficulte = self.donnees["progression"].get("difficulte", 0)
        if not isinstance(difficulte, int) or not 0 <= difficulte < len(config.tailleLabyrintheDifficulte):
            return 0
        return difficulte

    def recupCampagne(self) -> dict:
        return self.donnees.get("campagne", {})

    def changerCampagne(self, donnees: dict) -> None:
        self.donnees["campagne"] = dict(donnees)

    def changeDifficulte(self, difficulte: int) -> None:
        self.donnees["progression"]["difficulte"] = difficulte

    def meilleurTemps(self, difficulte: int) -> float | None:
        temps = self.donnees["meilleursTemps"].get(str(difficulte))
        return temps if isinstance(temps, (int, float)) and not isinstance(temps, bool) else None

    def enregistrerTemps(self, difficulte: int, temps: float) -> bool:
        """
        :return: True si c'est un nouveau record
        """
        record = self.meilleurTemps(difficulte)
        if record is None or temps < record:
            self.donnees["meilleursTemps"][str(difficulte)] = round(temps, 2)
            return True
        return False

    def debloquer(self, nom: str) -> bool:
        """
        :return: True si c'est un nouveau déblocage
        """
        if nom in self.donnees["deblocages"]:
            return False
        self.donnees["deblocages"].append(nom)
        return True

    def estDebloque(self, nom: str) -> bool:
        return nom in self.donnees["deblocages"]
    # endregion
