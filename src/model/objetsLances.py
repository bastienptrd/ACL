import pygame

import config
from model.visibilite import estBloquant


class ObjetLance:
    """Fusée éclairante ou leurre sonore : il glisse au sol, s'arrête contre les murs, puis agit un moment"""

    def __init__(self, type: str, position: pygame.Vector2, direction: pygame.Vector2) -> None:
        self.type = type
        self.position = pygame.Vector2(position)
        self.vitesse = pygame.Vector2(direction).normalize() * config.vitesseLancer if direction.length_squared() else pygame.Vector2()
        self.duree = config.dureeFusee if type == "fusee" else config.dureeLeurre
        self.tempsRestant = self.duree
        self.tempsAvantBruit = 0.0
        self.polygone = []  # zone éclairée (fusée), recalculée tant qu'elle bouge

    def estEnMouvement(self) -> bool:
        return self.vitesse.length_squared() > 1e-4

    def estActif(self) -> bool:
        return self.tempsRestant > 0

    def mettreAJour(self, dt: float, grille: list[list[int]]) -> bool:
        """
        :return: True si le leurre émet un bruit à cette image
        """
        self.tempsRestant -= dt
        if self.estEnMouvement():
            # Axe par axe : l'objet rebondit mollement sur les murs
            for axe in (0, 1):
                deplacement = pygame.Vector2()
                deplacement[axe] = self.vitesse[axe] * dt
                nouvelle = self.position + deplacement
                if estBloquant(grille[int(nouvelle.x)][int(nouvelle.y)]):
                    self.vitesse[axe] *= -0.3
                else:
                    self.position = nouvelle
            self.vitesse *= max(0.0, 1 - config.frottementLancer * dt)
            if self.vitesse.length() < 0.15:
                self.vitesse = pygame.Vector2()
        if self.type == "leurre" and self.estActif():
            self.tempsAvantBruit -= dt
            if self.tempsAvantBruit <= 0:
                self.tempsAvantBruit = config.intervalleBruitLeurre
                return True
        return False

    def intensite(self) -> float:
        """La fusée faiblit sur ses dernières secondes"""
        return max(0.0, min(1.0, self.tempsRestant / 2.5))
