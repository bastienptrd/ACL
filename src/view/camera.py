import math
import random

import pygame

import config


class Camera:
    """
    Caméra qui suit une cible avec lissage (indépendant du nombre d'images par seconde),
    une légère anticipation dans le sens du mouvement et des secousses paramétrables.
    """

    def __init__(self, position: pygame.Vector2 = (0, 0), lissage: float = None, anticipation: float = None,
                 graine: int = None) -> None:
        self.__position = pygame.Vector2(position)
        self.__lissage = config.lissageCamera if lissage is None else lissage
        self.__anticipation = config.anticipationCamera if anticipation is None else anticipation
        self.__trauma = 0.0  # entre 0 et 1, l'amplitude de la secousse est proportionnelle à son carré
        self.__decalage = pygame.Vector2()
        # Générateur à part : la graine du labyrinthe ne doit pas rendre les secousses prévisibles
        self.__aleatoire = random.Random(graine)

    def placer(self, position: pygame.Vector2) -> None:
        """Place la caméra immédiatement (début de partie)"""
        self.__position = pygame.Vector2(position)
        self.__trauma = 0.0
        self.__decalage = pygame.Vector2()

    def suivre(self, cible: pygame.Vector2, mouvement: pygame.Vector2, dt: float) -> None:
        """
        :param cible: position à suivre (en cases)
        :param mouvement: direction du déplacement de la cible (vecteur nul à l'arrêt)
        :param dt: temps écoulé (en secondes)
        """
        objectif = pygame.Vector2(cible)
        if pygame.Vector2(mouvement).length_squared() > 0:
            objectif += pygame.Vector2(mouvement).normalize() * self.__anticipation
        facteur = 1 - math.exp(-self.__lissage * dt)
        self.__position += (objectif - self.__position) * facteur

        self.__trauma = max(0.0, self.__trauma - config.attenuationSecousse * dt)
        amplitude = self.__trauma ** 2 * config.amplitudeSecousse * config.intensiteSecousse
        self.__decalage = pygame.Vector2(self.__aleatoire.uniform(-1, 1), self.__aleatoire.uniform(-1, 1)) * amplitude

    def secouer(self, quantite: float) -> None:
        self.__trauma = min(1.0, self.__trauma + quantite)

    def recupTrauma(self) -> float:
        return self.__trauma

    def recupPositionLissee(self) -> pygame.Vector2:
        """Position sans la secousse"""
        return pygame.Vector2(self.__position)

    def recupPosition(self) -> pygame.Vector2:
        """Position à utiliser pour le rendu (secousse comprise)"""
        return self.__position + self.__decalage
