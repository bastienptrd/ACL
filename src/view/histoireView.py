import math

import pygame

import config
from view.menuView import Bouton, MenuView

COULEUR_INFO, COULEUR_TITRE, COULEUR_MYSTERE = (215, 210, 200), (240, 220, 180), config.couleurFragment


class HistoireView:
    """Écrans de l'histoire : préparation (classe et chapitre), récits entre les chapitres, journal des mystères"""

    def __init__(self, menuView: MenuView, sonClic) -> None:
        self.__menu = menuView
        self.boutonClassePrecedente = Bouton("<", (0.05, 0.55), (50, 60), 50, None, sonClic)
        self.boutonClasseSuivante = Bouton(">", (0.95, 0.55), (50, 60), 50, None, sonClic)
        self.boutonChapitrePrecedent = Bouton("<", (0.22, 0.82), (46, 46), 44, None, sonClic)
        self.boutonChapitreSuivant = Bouton(">", (0.78, 0.82), (46, 46), 44, None, sonClic)
        self.boutonCommencer = Bouton("Commencer", (0.5, 0.94), (280, 54), 42, None, sonClic)
        self.boutonContinuer = Bouton("Continuer", (0.5, 0.9), (300, 62), 44, None, sonClic)
        self.boutonRetour = Bouton("Retour", (0.88, 0.92), (200, 56), 36, None, sonClic)
        self.__boutons = [self.boutonClassePrecedente, self.boutonClasseSuivante, self.boutonChapitrePrecedent,
                          self.boutonChapitreSuivant, self.boutonCommencer, self.boutonContinuer, self.boutonRetour]
        self.__debutRecit = 0

    def __placer(self) -> None:
        largeur, hauteur = self.__menu.recupScreen().get_size()
        for bouton in self.__boutons:
            bouton.placer(largeur, hauteur)

    def dessinerCarteClasse(self, ecran: pygame.Surface, classe: str, centre: tuple[int, int], largeur: int, choisie: bool,
                            image: pygame.Surface = None, hauteurCarte: int = None) -> None:
        """Carte d'une classe : nom, portrait, statistiques, description"""
        infos = config.classes[classe]
        hauteurCarte = hauteurCarte or int(largeur * 1.35)
        cadre = pygame.Rect(0, 0, largeur, hauteurCarte)
        cadre.center = centre
        fond = pygame.Surface(cadre.size, pygame.SRCALPHA)
        fond.fill((20, 18, 24, 230 if choisie else 150))
        ecran.blit(fond, cadre)
        pygame.draw.rect(ecran, infos["couleur"] if choisie else (80, 76, 72), cadre, 3 if choisie else 1, border_radius=8)
        police = pygame.font.SysFont(None, max(20, min(hauteurCarte // 9, largeur // 8)))
        titre = police.render(infos["nom"], True, infos["couleur"] if choisie else (170, 165, 160))
        ecran.blit(titre, titre.get_rect(midtop=(cadre.centerx, cadre.top + 10)))
        cote = min(largeur // 2, hauteurCarte // 3)
        if image is not None:
            portrait = pygame.transform.scale(image, (cote, cote))
            ecran.blit(portrait, portrait.get_rect(midtop=(cadre.centerx, cadre.top + 10 + titre.get_height())))
        if not choisie:
            return
        petite = pygame.font.SysFont(None, max(18, min(hauteurCarte // 13, largeur // 22)))
        y = cadre.top + 16 + titre.get_height() + cote
        armes = ", ".join(config.armes[nom]["nom"] for nom in infos["armes"])
        statistiques = [f"Vie {infos['vie']}   Vitesse {int(infos['vitesse'] * 100)} %   Endurance {infos['endurance']}",
                        f"Arme : {armes}"]
        ultime = config.ultimes.get(classe)
        lignesUltime = [f"Ultime (X) : {ultime['nom']}"] if ultime else []
        for ligne in statistiques + [""] + infos["description"] + lignesUltime:
            image = petite.render(ligne, True, COULEUR_INFO)
            ecran.blit(image, image.get_rect(midtop=(cadre.centerx, y)))
            y += petite.get_linesize()

    def dessinerPreparation(self, campagne, difficulte: int, portraits: dict) -> None:
        self.__placer()
        ecran = self.__menu.recupScreen()
        self.__menu.dessinerFondEtTitre("Préparez-vous")
        largeur, hauteur = ecran.get_size()
        ordre = config.ordreClasses
        choisie = ordre.index(campagne.classe)
        # La classe choisie au centre, ses voisines de chaque côté
        for decalage in (-1, 1, 0):
            classe = ordre[(choisie + decalage) % len(ordre)]
            if decalage == 0:
                taille, hauteurCarte = int(largeur * 0.44), int(hauteur * 0.44)
            else:
                taille, hauteurCarte = int(largeur * 0.14), int(hauteur * 0.26)
            centre = (int(largeur * (0.5 + decalage * 0.33)), int(hauteur * 0.55))
            self.dessinerCarteClasse(ecran, classe, centre, taille, decalage == 0, portraits.get(classe), hauteurCarte)
        self.boutonClassePrecedente.dessiner(ecran)
        self.boutonClasseSuivante.dessiner(ecran)
        self.__menu.dessinerTexte(campagne.nomChoix(), 0.5, 0.82, 38, COULEUR_TITRE)
        if not campagne.estHistoire():
            description = config.cartes[campagne.carteJouee()]["description"]
            self.__menu.dessinerTexte(description, 0.5, 0.853, 24, COULEUR_INFO)
            self.__menu.dessinerTexte(f"Difficulté : {config.nomsDifficulte[difficulte]}", 0.5, 0.883, 22, COULEUR_INFO)
        else:
            self.__menu.dessinerTexte(f"Difficulté : {config.nomsDifficulte[difficulte]}", 0.5, 0.865, 26, COULEUR_INFO)
        self.boutonChapitrePrecedent.dessiner(ecran)
        self.boutonChapitreSuivant.dessiner(ecran)
        self.boutonCommencer.dessiner(ecran)
        self.boutonRetour.dessiner(ecran)

    def commencerRecit(self) -> None:
        self.__debutRecit = pygame.time.get_ticks()

    def recitTermine(self) -> bool:
        return pygame.time.get_ticks() - self.__debutRecit > 1500

    def dessinerRecit(self, titre: str, lignes: list[str]) -> None:
        """Texte qui apparaît ligne après ligne, sur fond noir"""
        self.__placer()
        ecran = self.__menu.recupScreen()
        ecran.fill((4, 3, 6))
        largeur, hauteur = ecran.get_size()
        temps = (pygame.time.get_ticks() - self.__debutRecit) / 1000
        self.__menu.dessinerTexte(titre, 0.5, 0.16, 64, COULEUR_TITRE)
        police = pygame.font.SysFont(None, max(24, hauteur // 24))
        y = int(hauteur * 0.3)
        for k, ligne in enumerate(lignes):
            apparition = min(1.0, max(0.0, temps * 1.4 - k * 0.8))
            if apparition <= 0:
                break
            couleur = COULEUR_MYSTERE if ligne.isupper() else COULEUR_INFO
            image = police.render(ligne, True, couleur)
            image.set_alpha(int(255 * apparition))
            ecran.blit(image, image.get_rect(midtop=(largeur // 2, y)))
            y += police.get_linesize() + 6
        if temps > 1.5:
            self.boutonContinuer.dessiner(ecran)

    def dessinerJournal(self, campagne) -> None:
        self.__placer()
        ecran = self.__menu.recupScreen()
        self.__menu.dessinerFondEtTitre("Journal")
        largeur, hauteur = ecran.get_size()
        temps = pygame.time.get_ticks() / 1000
        # Les runes : celles qu'on a trouvées brillent
        for k in range(config.nombreRunes):
            centre = (int(largeur * (0.3 + 0.1 * k)), int(hauteur * 0.29))
            trouvee = k in campagne.runes
            couleur = COULEUR_MYSTERE if trouvee else (60, 55, 70)
            pygame.draw.circle(ecran, (25, 22, 30), centre, 26)
            pygame.draw.circle(ecran, couleur, centre, 26, 3)
            if trouvee:
                pulsation = 0.6 + 0.4 * math.sin(temps * 2 + k)
                pygame.draw.circle(ecran, [int(c * pulsation) for c in couleur], centre, 10)
            nom = config.nomsRunes[k] if trouvee else "?"
            self.__menu.dessinerTexte(nom, centre[0] / largeur, (centre[1] + 40) / hauteur, 24, couleur)
        police = pygame.font.SysFont(None, max(20, hauteur // 34))
        y = int(hauteur * 0.4)
        for k, texte in enumerate(config.fragments):
            ligne = f"{k + 1}. " + (texte if k in campagne.fragments else "?" * 12)
            image = police.render(ligne, True, COULEUR_INFO if k in campagne.fragments else (90, 85, 80))
            if image.get_width() > largeur * 0.9:
                image = pygame.transform.smoothscale(image, (int(largeur * 0.9), image.get_height()))
            ecran.blit(image, (int(largeur * 0.05), y))
            y += police.get_linesize() + 2
        bilan = f"Pages : {len(campagne.fragments)} / {len(config.fragments)}    Runes : {len(campagne.runes)} / {config.nombreRunes}"
        if campagne.finSecreteVue:
            bilan += "    - La boucle est brisée."
        elif campagne.finVue:
            bilan += "    - Il manque quelque chose..."
        self.__menu.dessinerTexte(bilan, 0.45, 0.93, 28, COULEUR_TITRE)
        self.boutonRetour.dessiner(ecran)
