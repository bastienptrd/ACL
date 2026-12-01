"""Écrans de l'histoire : préparation de la partie, récits entre les chapitres, journal des mystères"""
import pygame

import config
from model.campagne import Campagne
from moteur.scenes import Scene
from view.histoireView import HistoireView


def recitIntro(campagne: Campagne) -> dict:
    chapitre = config.chapitres[campagne.chapitre]
    return {"titre": f"Chapitre {campagne.chapitre + 1} : {chapitre['titre']}", "lignes": chapitre["intro"], "suivante": "jeu"}


def recitVictoire(campagne: Campagne, chapitreFini: int, histoireTerminee: bool) -> dict:
    """Ce qu'on raconte après un chapitre réussi (ou l'épilogue)"""
    if histoireTerminee:
        titre = "Fin véritable" if len(campagne.runes) >= config.nombreRunes else "Épilogue"
        return {"titre": titre, "lignes": campagne.texteFin(), "suivante": "menu"}
    suivant = config.chapitres[campagne.chapitre]
    lignes = config.chapitres[chapitreFini]["fin"] + ["", f"Chapitre {campagne.chapitre + 1} : {suivant['titre']}"] + suivant["intro"]
    return {"titre": f"Chapitre {chapitreFini + 1} terminé", "lignes": lignes, "suivante": "jeu"}


class ScenePreparation(Scene):
    """Choix de la classe et du chapitre (ou partie libre) avant de jouer"""

    def __init__(self, campagne: Campagne, vue: HistoireView, menuController, portraits: dict = None) -> None:
        super().__init__("preparation")
        self.__campagne, self.__vue, self.__menuController = campagne, vue, menuController
        self.portraits = portraits or {}

    def __commencer(self) -> str:
        if self.__campagne.estHistoire():
            self.__campagne.recit = recitIntro(self.__campagne)
            return "recit"
        return "jeu"

    def gererEvenement(self, event) -> str:
        campagne, vue = self.__campagne, self.__vue
        if (event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE) or vue.boutonRetour.gererEvenement(event):
            return "menu"
        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_LEFT, pygame.K_q):
                campagne.changerClasse(-1)
            elif event.key in (pygame.K_RIGHT, pygame.K_d):
                campagne.changerClasse(1)
            elif event.key in (pygame.K_UP, pygame.K_z):
                campagne.changerChapitre(-1)
            elif event.key in (pygame.K_DOWN, pygame.K_s):
                campagne.changerChapitre(1)
            elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                return self.__commencer()
        if vue.boutonClassePrecedente.gererEvenement(event):
            campagne.changerClasse(-1)
        if vue.boutonClasseSuivante.gererEvenement(event):
            campagne.changerClasse(1)
        if vue.boutonChapitrePrecedent.gererEvenement(event):
            campagne.changerChapitre(-1)
        if vue.boutonChapitreSuivant.gererEvenement(event):
            campagne.changerChapitre(1)
        if vue.boutonCommencer.gererEvenement(event):
            return self.__commencer()
        return self.nom

    def dessiner(self) -> None:
        self.__vue.dessinerPreparation(self.__campagne, self.__menuController.recupererDifficulte(), self.portraits)


class SceneRecit(Scene):
    """Texte de l'histoire entre deux chapitres"""

    def __init__(self, campagne: Campagne, vue: HistoireView) -> None:
        super().__init__("recit")
        self.__campagne, self.__vue = campagne, vue

    def entrer(self, depuis) -> None:
        self.__vue.commencerRecit()
        if not getattr(self.__campagne, "recit", None):
            self.__campagne.recit = recitIntro(self.__campagne) if self.__campagne.estHistoire() else None

    def __recit(self) -> dict:
        return self.__campagne.recit or {"titre": "", "lignes": [], "suivante": "jeu"}

    def gererEvenement(self, event) -> str:
        valider = (event.type == pygame.KEYDOWN and event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE, pygame.K_ESCAPE))
        if (valider and self.__vue.recitTermine()) or self.__vue.boutonContinuer.gererEvenement(event):
            suivante = self.__recit()["suivante"]
            self.__campagne.recit = None
            return suivante
        return self.nom

    def dessiner(self) -> None:
        recit = self.__recit()
        self.__vue.dessinerRecit(recit["titre"], recit["lignes"])


class SceneJournal(Scene):
    """Les pages du journal et les runes trouvées au fil des parties"""

    def __init__(self, campagne: Campagne, vue: HistoireView) -> None:
        super().__init__("journal")
        self.__campagne, self.__vue = campagne, vue

    def gererEvenement(self, event) -> str:
        if (event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE) or self.__vue.boutonRetour.gererEvenement(event):
            return "menu"
        return self.nom

    def dessiner(self) -> None:
        self.__vue.dessinerJournal(self.__campagne)
