import math

import pygame


class Particule:
    __slots__ = ("x", "y", "vx", "vy", "vie", "vieMax", "taille", "couleur", "emissive", "frottement", "gravite")

    def __init__(self, x, y, vx, vy, vie, taille, couleur, emissive, frottement, gravite):
        self.x, self.y, self.vx, self.vy = x, y, vx, vy
        self.vie = self.vieMax = vie
        self.taille, self.couleur, self.emissive = taille, couleur, emissive
        self.frottement, self.gravite = frottement, gravite


class SystemeParticules:
    """
    Particules en coordonnées du labyrinthe (cases).
    Les particules émissives brillent dans le noir (dessinées après l'éclairage),
    les autres ne se voient que dans la lumière (poussière, douilles, sang).
    """

    def __init__(self, maximum: int = 600) -> None:
        self.__maximum = maximum
        self.__particules: list[Particule] = []

    def emettre(self, x, y, vx, vy, vie, taille, couleur, emissive=False, frottement=0.0, gravite=0.0) -> None:
        if len(self.__particules) >= self.__maximum:
            self.__particules.pop(0)  # on sacrifie la plus ancienne
        self.__particules.append(Particule(x, y, vx, vy, vie, taille, couleur, emissive, frottement, gravite))

    def mettreAJour(self, dt: float) -> None:
        vivantes = []
        for p in self.__particules:
            p.vie -= dt
            if p.vie <= 0:
                continue
            if p.frottement:
                amorti = math.exp(-p.frottement * dt)
                p.vx *= amorti
                p.vy *= amorti
            p.vy += p.gravite * dt
            p.x += p.vx * dt
            p.y += p.vy * dt
            vivantes.append(p)
        self.__particules = vivantes

    def nombre(self) -> int:
        return len(self.__particules)

    def recupParticules(self) -> list[Particule]:
        return self.__particules

    def vider(self) -> None:
        self.__particules = []

    def dessiner(self, ecran: pygame.Surface, convertir, tailleCase: float, emissive: bool) -> None:
        largeur, hauteur = ecran.get_size()
        for p in self.__particules:
            if p.emissive != emissive:
                continue
            x, y = convertir((p.x, p.y))
            if not (-8 < x < largeur + 8 and -8 < y < hauteur + 8):
                continue
            ratio = p.vie / p.vieMax
            if emissive:
                cote = max(1, int(p.taille * tailleCase * (0.5 + 0.5 * ratio)))
                couleur = (int(p.couleur[0] * ratio), int(p.couleur[1] * ratio), int(p.couleur[2] * ratio))
                ecran.fill(couleur, (x - cote // 2, y - cote // 2, cote, cote), special_flags=pygame.BLEND_ADD)
            else:
                cote = max(1, int(p.taille * tailleCase * min(1.0, ratio * 2)))
                ecran.fill(p.couleur, (x - cote // 2, y - cote // 2, cote, cote))
