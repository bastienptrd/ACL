import random

import pygame

# Bits du masque de voisinage : un mur en haut, à droite, en bas, à gauche
HAUT, DROITE, BAS, GAUCHE = 1, 2, 4, 8


class Tuiles:
    """
    Cases du labyrinthe pré-dessinées à la bonne taille, avec du relief :
    ombre au pied des murs (occlusion ambiante), face avant des murs plus sombre,
    taches au sol (fissures, sang séché, mousse). Rien n'est redessiné à chaque image.
    """

    def __init__(self, sol: pygame.Surface, murs: list[pygame.Surface]) -> None:
        self.__solOriginal = sol
        self.__mursOriginaux = murs
        self.__taille = None
        self.__cache: dict = {}

    def preparer(self, tailleCase: tuple[int, int]) -> None:
        if tailleCase != self.__taille:
            self.__taille = tailleCase
            self.__cache.clear()

    def recupTaille(self):
        return self.__taille

    def sol(self, masque: int) -> pygame.Surface:
        cle = ("sol", masque)
        if cle not in self.__cache:
            surface = pygame.transform.scale(self.__solOriginal, self.__taille).convert()
            largeur, hauteur = self.__taille
            bande = max(2, int(largeur * 0.3))
            etapes = 14
            ombre = pygame.Surface(self.__taille, pygame.SRCALPHA)
            for k in range(etapes):
                alpha = int(150 * (1 - k / etapes) ** 2)
                epaisseur = max(1, bande // etapes)
                position = k * bande // etapes
                couleur = (0, 0, 0, alpha)
                if masque & HAUT:
                    ombre.fill(couleur, (0, position, largeur, epaisseur), special_flags=pygame.BLEND_RGBA_MAX)
                if masque & BAS:
                    ombre.fill(couleur, (0, hauteur - position - epaisseur, largeur, epaisseur), special_flags=pygame.BLEND_RGBA_MAX)
                if masque & GAUCHE:
                    ombre.fill(couleur, (position, 0, epaisseur, hauteur), special_flags=pygame.BLEND_RGBA_MAX)
                if masque & DROITE:
                    ombre.fill(couleur, (largeur - position - epaisseur, 0, epaisseur, hauteur), special_flags=pygame.BLEND_RGBA_MAX)
            surface.blit(ombre, (0, 0))
            self.__cache[cle] = surface
        return self.__cache[cle]

    def mur(self, variante: int, faceVisible: bool) -> pygame.Surface:
        """
        :param faceVisible: la case du dessous est un sol : on voit la face avant du mur (relief)
        """
        cle = ("mur", variante, faceVisible)
        if cle not in self.__cache:
            original = self.__mursOriginaux[variante % len(self.__mursOriginaux)]
            surface = pygame.transform.scale(original, self.__taille).convert()
            largeur, hauteur = self.__taille
            # Le dessus du mur est un peu plus sombre que le sol éclairé
            surface.fill((200, 200, 200), special_flags=pygame.BLEND_MULT)
            if faceVisible:
                face = int(hauteur * 0.32)
                surface.fill((120, 110, 105), (0, hauteur - face, largeur, face), special_flags=pygame.BLEND_MULT)
                # Arête claire en haut de la face, trait sombre au pied
                surface.fill((40, 38, 36), (0, hauteur - face, largeur, max(1, hauteur // 64)), special_flags=pygame.BLEND_ADD)
                surface.fill((0, 0, 0), (0, hauteur - max(2, hauteur // 48), largeur, max(2, hauteur // 48)))
            self.__cache[cle] = surface
        return self.__cache[cle]

    def tache(self, type: str, graine: int) -> pygame.Surface:
        cle = ("tache", type, graine)
        if cle not in self.__cache:
            aleatoire = random.Random(graine)
            largeur, hauteur = self.__taille
            surface = pygame.Surface(self.__taille, pygame.SRCALPHA)
            if type == "fissure":
                x, y = aleatoire.uniform(0.2, 0.8) * largeur, aleatoire.uniform(0.2, 0.8) * hauteur
                for _ in range(aleatoire.randint(2, 4)):
                    px, py = x, y
                    direction = pygame.Vector2(1, 0).rotate(aleatoire.uniform(0, 360))
                    for _ in range(aleatoire.randint(3, 6)):
                        direction = direction.rotate(aleatoire.uniform(-40, 40))
                        nx, ny = px + direction.x * largeur * 0.08, py + direction.y * hauteur * 0.08
                        pygame.draw.line(surface, (12, 10, 10, 210), (px, py), (nx, ny), max(1, largeur // 96))
                        px, py = nx, ny
            elif type == "sang":
                cx, cy = aleatoire.uniform(0.3, 0.7) * largeur, aleatoire.uniform(0.3, 0.7) * hauteur
                for _ in range(aleatoire.randint(4, 8)):
                    rx, ry = aleatoire.uniform(0.04, 0.16) * largeur, aleatoire.uniform(0.03, 0.1) * hauteur
                    ox, oy = aleatoire.uniform(-0.12, 0.12) * largeur, aleatoire.uniform(-0.12, 0.12) * hauteur
                    pygame.draw.ellipse(surface, (70, 6, 8, 150), (cx + ox - rx, cy + oy - ry, 2 * rx, 2 * ry))
                for _ in range(aleatoire.randint(3, 7)):
                    r = aleatoire.uniform(0.008, 0.02) * largeur
                    pygame.draw.circle(surface, (80, 8, 8, 170), (aleatoire.uniform(0.15, 0.85) * largeur, aleatoire.uniform(0.15, 0.85) * hauteur), r)
            else:  # mousse
                for _ in range(aleatoire.randint(6, 12)):
                    r = aleatoire.uniform(0.02, 0.06) * largeur
                    couleur = (30 + aleatoire.randint(0, 20), 70 + aleatoire.randint(0, 30), 25, 140)
                    pygame.draw.circle(surface, couleur, (aleatoire.uniform(0.1, 0.9) * largeur, aleatoire.uniform(0.6, 0.95) * hauteur), r)
            self.__cache[cle] = surface
        return self.__cache[cle]
