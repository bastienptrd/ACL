import pygame

import config

__cacheDegrades: dict = {}
__cacheDegradesBlancs: dict = {}


def degradeBlanc(rayon: float, exposant: float = 1.35) -> pygame.Surface:
    """
    Disque lumineux blanc (la couleur et l'intensité sont appliquées au moment de dessiner).
    Mis en cache par rayon arrondi à 8 pixels : quelques textures seulement, jamais recréées en jeu.
    """
    rayon = max(8, int(rayon) // 8 * 8)
    cle = (rayon, exposant)
    surface = __cacheDegradesBlancs.get(cle)
    if surface is None:
        if len(__cacheDegradesBlancs) > 64:
            __cacheDegradesBlancs.clear()
        # Le dégradé est dessiné une fois en petit, puis agrandi en douceur à la taille voulue :
        # créer une nouvelle taille (portée de la lampe qui change) ne coûte qu'un agrandissement
        modele = __cacheDegradesBlancs.get(("modele", exposant))
        if modele is None:
            petit = 64
            modele = pygame.Surface((2 * petit, 2 * petit))
            modele.fill((0, 0, 0))
            for i in range(petit):
                f = (i + 1) / petit
                valeur = int(255 * f ** exposant)
                pygame.draw.circle(modele, (valeur, valeur, valeur), (petit, petit), max(1, petit * (1 - i / petit)))
            __cacheDegradesBlancs[("modele", exposant)] = modele
        surface = pygame.transform.smoothscale(modele, (2 * rayon, 2 * rayon))
        __cacheDegradesBlancs[cle] = surface
    return surface


def __couleurIntensite(couleur, intensite: float) -> tuple[int, int, int]:
    intensite = min(1.0, max(0.0, intensite))
    return int(couleur[0] * intensite), int(couleur[1] * intensite), int(couleur[2] * intensite)


couleurIntensite = __couleurIntensite


def degrade(rayon: int, couleur: tuple[int, int, int], intensite: float = 1.0, exposant: float = 1.35) -> pygame.Surface:
    """
    Disque lumineux : couleur au centre, noir au bord (décroissance douce).
    :param exposant: forme de la décroissance (petit : lumière qui porte loin, grand : lumière concentrée)
    Mis en cache (rayon arrondi, intensité sur 16 niveaux) : on ne le dessine qu'une fois.
    """
    rayon = max(2, int(rayon) // 4 * 4)
    niveau = max(0, min(16, round(intensite * 16)))
    cle = (rayon, couleur, niveau, exposant)
    surface = __cacheDegrades.get(cle)
    if surface is None:
        if len(__cacheDegrades) > 400:
            __cacheDegrades.clear()
        surface = pygame.Surface((2 * rayon, 2 * rayon))
        surface.fill((0, 0, 0))
        etapes = min(rayon, 48)
        force = niveau / 16
        for i in range(etapes):
            f = (i + 1) / etapes  # 0 au bord, 1 au centre
            lumiere = f ** exposant * force
            pygame.draw.circle(surface, [int(c * lumiere) for c in couleur], (rayon, rayon),
                               max(1, rayon * (1 - i / etapes)))
        __cacheDegrades[cle] = surface
    return surface


def desaturer(couleur, force: float) -> tuple[int, int, int]:
    """
    Rapproche une couleur de son gris (force entre 0 et 1, arrondie à 8 niveaux
    pour que les dégradés mis en cache restent peu nombreux)
    """
    force = round(min(1.0, max(0.0, force)) * 8) / 8
    gris = 0.3 * couleur[0] + 0.59 * couleur[1] + 0.11 * couleur[2]
    return tuple(int(c + (gris - c) * force) for c in couleur)


class Eclairage:
    """
    Carte de lumière : on part du noir ambiant, on ajoute chaque source (couleurs additionnées),
    puis on multiplie l'image du jeu par cette carte. Calculée en basse résolution puis agrandie
    en douceur : les bords des ombres sont naturellement flous.
    """

    def __init__(self, echelle: float = None) -> None:
        self.__echelle = config.echelleLumiere if echelle is None else echelle
        self.__carte = None
        self.__agrandie = None
        self.__masques: dict = {}
        self.__teintes: dict = {}

    def recupCarte(self) -> pygame.Surface:
        return self.__carte

    def commencer(self, tailleEcran: tuple[int, int], couleurAmbiante=None) -> None:
        taille = (max(1, int(tailleEcran[0] * self.__echelle)), max(1, int(tailleEcran[1] * self.__echelle)))
        if self.__carte is None or self.__carte.get_size() != taille:
            self.__carte = pygame.Surface(taille)
            self.__agrandie = pygame.Surface(tailleEcran)
            self.__masques.clear()
        elif self.__agrandie.get_size() != tuple(tailleEcran):
            self.__agrandie = pygame.Surface(tailleEcran)
        self.__carte.fill(couleurAmbiante or config.couleurAmbiante)

    def __reduire(self, point) -> tuple[float, float]:
        return point[0] * self.__echelle, point[1] * self.__echelle

    def __visible(self, centre, rayon) -> bool:
        largeur, hauteur = self.__carte.get_size()
        return -rayon < centre[0] < largeur + rayon and -rayon < centre[1] < hauteur + rayon

    def ajouterRadiale(self, centreEcran, rayonEcran: float, couleur, intensite: float = 1.0) -> None:
        """Lumière sans ombre (petites sources, halo)"""
        centre = self.__reduire(centreEcran)
        rayon = rayonEcran * self.__echelle
        if intensite <= 0 or not self.__visible(centre, rayon):
            return
        texture = degradeBlanc(rayon)
        calque = self.__calque(texture.get_size())
        calque.fill(couleurIntensite(couleur, intensite))
        calque.blit(texture, (0, 0), special_flags=pygame.BLEND_MULT)
        demi = texture.get_width() // 2
        self.__carte.blit(calque, (int(centre[0]) - demi, int(centre[1]) - demi), special_flags=pygame.BLEND_ADD)

    def __calque(self, taille) -> pygame.Surface:
        """Surface de travail réutilisée (une par taille de texture)"""
        calque = self.__masques.get(taille)
        if calque is None:
            calque = pygame.Surface(taille)
            self.__masques[taille] = calque
        return calque

    def ajouterMasquee(self, centreEcran, polygoneEcran, rayonEcran: float, couleur, intensite: float = 1.0,
                       exposant: float = 1.35) -> None:
        """Lumière limitée au polygone de visibilité (ombres portées par les murs)"""
        centre = self.__reduire(centreEcran)
        rayon = rayonEcran * self.__echelle
        if intensite <= 0 or len(polygoneEcran) < 3 or not self.__visible(centre, rayon):
            return
        texture = degradeBlanc(rayon, exposant)
        taille = texture.get_size()
        masque = self.__calque(taille)
        masque.fill((0, 0, 0))
        demi = taille[0] // 2
        origineX, origineY = int(centre[0]) - demi, int(centre[1]) - demi
        points = [(x * self.__echelle - origineX, y * self.__echelle - origineY) for x, y in polygoneEcran]
        # Le polygone porte la couleur et l'intensité, la texture blanche donne la décroissance
        pygame.draw.polygon(masque, couleurIntensite(couleur, intensite), points)
        masque.blit(texture, (0, 0), special_flags=pygame.BLEND_MULT)
        self.__carte.blit(masque, (origineX, origineY), special_flags=pygame.BLEND_ADD)

    def ajouterRectangle(self, rectEcran: pygame.Rect, couleur) -> None:
        """Éclaire faiblement une zone (cases déjà explorées)"""
        rect = pygame.Rect(int(rectEcran.x * self.__echelle), int(rectEcran.y * self.__echelle),
                           max(1, int(rectEcran.w * self.__echelle) + 1), max(1, int(rectEcran.h * self.__echelle) + 1))
        self.__carte.fill(couleur, rect, special_flags=pygame.BLEND_MAX)

    def teinter(self, couleur) -> None:
        """
        Multiplie toute la carte par une couleur (voile rouge, image qui se glace...).
        Un blit d'une surface unie est bien plus rapide qu'un fill avec mélange.
        """
        couleur = tuple(int(c) for c in couleur)
        if couleur == (255, 255, 255):
            return
        surface = self.__teintes.get(couleur)
        if surface is None or surface.get_size() != self.__carte.get_size():
            if len(self.__teintes) > 64:
                self.__teintes.clear()
            surface = pygame.Surface(self.__carte.get_size())
            surface.fill(couleur)
            self.__teintes[couleur] = surface
        self.__carte.blit(surface, (0, 0), special_flags=pygame.BLEND_MULT)

    def appliquer(self, ecran: pygame.Surface, *filtres: pygame.Surface | None) -> None:
        """
        :param filtres: surfaces de la taille de la carte (vignette, pulsation...), multipliées avant
                        l'agrandissement : en basse résolution, elles ne coûtent presque rien
        """
        for filtre in filtres:
            if filtre is not None:
                self.__carte.blit(filtre, (0, 0), special_flags=pygame.BLEND_MULT)
        pygame.transform.smoothscale(self.__carte, ecran.get_size(), self.__agrandie)
        ecran.blit(self.__agrandie, (0, 0), special_flags=pygame.BLEND_MULT)


def ajouterLueur(ecran: pygame.Surface, centre, rayon: float, couleur, intensite: float = 1.0) -> None:
    """Lueur additive en pleine résolution, par-dessus l'éclairage (yeux, flammes, étincelles)"""
    if intensite <= 0 or rayon < 1:
        return
    texture = degrade(rayon, couleur, intensite)
    demi = texture.get_width() // 2
    ecran.blit(texture, (int(centre[0]) - demi, int(centre[1]) - demi), special_flags=pygame.BLEND_ADD)
