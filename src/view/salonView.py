import pygame

from view.menuView import Bouton, MenuView

COULEUR_OK, COULEUR_ERREUR, COULEUR_INFO = (140, 230, 150), (255, 120, 110), (215, 210, 200)


class SalonView:
    """Écrans du multijoueur : choix (héberger / rejoindre), salon de l'hôte, connexion d'un client"""

    def __init__(self, menuView: MenuView, sonClic) -> None:
        self.__menu = menuView
        self.boutonHeberger = Bouton("Héberger une partie", (0.5, 0.45), (380, 64), 40, None, sonClic)
        self.boutonRejoindre = Bouton("Rejoindre une partie", (0.5, 0.58), (380, 64), 40, None, sonClic)
        self.boutonLancer = Bouton("Lancer la partie", (0.5, 0.86), (340, 60), 40, None, sonClic)
        self.boutonConnexion = Bouton("Se connecter", (0.5, 0.62), (300, 60), 40, None, sonClic)
        self.boutonRetour = Bouton("Retour", (0.88, 0.92), (200, 56), 36, None, sonClic)
        self.__boutons = [self.boutonHeberger, self.boutonRejoindre, self.boutonLancer, self.boutonConnexion, self.boutonRetour]

    def __placer(self) -> None:
        largeur, hauteur = self.__menu.recupScreen().get_size()
        for bouton in self.__boutons:
            bouton.placer(largeur, hauteur)

    def dessinerChoix(self) -> None:
        self.__placer()
        ecran = self.__menu.recupScreen()
        self.__menu.dessinerFondEtTitre("Multijoueur")
        self.__menu.dessinerTexte("Jouez à plusieurs sur le même réseau (Wi-Fi ou partage de connexion)", 0.5, 0.34, 30, COULEUR_INFO)
        self.boutonHeberger.dessiner(ecran)
        self.boutonRejoindre.dessiner(ecran)
        self.boutonRetour.dessiner(ecran)

    def dessinerHote(self, adresses: list[str], port: int, joueurs: list[str], erreur: str, difficulte: str,
                     reglages: list[str] = ()) -> None:
        self.__placer()
        ecran = self.__menu.recupScreen()
        self.__menu.dessinerFondEtTitre("Héberger")
        if erreur:
            self.__menu.dessinerTexte(erreur, 0.5, 0.45, 32, COULEUR_ERREUR)
        else:
            self.__menu.dessinerTexte("Les autres joueurs tapent cette adresse :", 0.5, 0.36, 30, COULEUR_INFO)
            self.__menu.dessinerTexte("   ou   ".join(adresses), 0.5, 0.43, 54, COULEUR_OK)
            self.__menu.dessinerTexte(f"(port {port})  -  difficulté : {difficulte}", 0.5, 0.49, 26, COULEUR_INFO)
            for k, ligne in enumerate(reglages):
                self.__menu.dessinerTexte(ligne, 0.5, 0.54 + k * 0.04, 26, COULEUR_INFO)
            for k, nom in enumerate(joueurs):
                self.__menu.dessinerTexte(nom, 0.5, 0.67 + k * 0.035, 28)
            self.boutonLancer.dessiner(ecran)
        self.boutonRetour.dessiner(ecran)

    def dessinerClient(self, adresse: str, statut: str, erreur: bool, saisieActive: bool) -> None:
        self.__placer()
        ecran = self.__menu.recupScreen()
        self.__menu.dessinerFondEtTitre("Rejoindre")
        self.__menu.dessinerTexte("Adresse de l'hôte (affichée sur son écran) :", 0.5, 0.38, 30, COULEUR_INFO)
        largeur, hauteur = ecran.get_size()
        cadre = pygame.Rect(0, 0, 420, 56)
        cadre.center = (largeur // 2, int(hauteur * 0.48))
        pygame.draw.rect(ecran, (25, 24, 28), cadre, border_radius=8)
        pygame.draw.rect(ecran, (200, 190, 170), cadre, 2, border_radius=8)
        curseur = "|" if saisieActive and pygame.time.get_ticks() // 500 % 2 == 0 else ""
        self.__menu.dessinerTexte(adresse + curseur, 0.5, 0.48, 44)
        if saisieActive:
            self.boutonConnexion.dessiner(ecran)
        if statut:
            self.__menu.dessinerTexte(statut, 0.5, 0.74, 32, COULEUR_ERREUR if erreur else COULEUR_OK)
        self.boutonRetour.dessiner(ecran)

    def dessinerMenuPartie(self, ecran: pygame.Surface) -> None:
        """Menu d'une partie en réseau : le monde continue derrière"""
        voile = pygame.Surface(ecran.get_size(), pygame.SRCALPHA)
        voile.fill((0, 0, 0, 150))
        ecran.blit(voile, (0, 0))
        self.__menu.dessinerTexte("Partie en réseau : le monde continue !", 0.5, 0.4, 44)
        self.__menu.dessinerTexte("Échap : reprendre        Q : quitter la partie", 0.5, 0.5, 34, COULEUR_INFO)
