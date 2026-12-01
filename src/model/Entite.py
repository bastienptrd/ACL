import pygame

import config

# Images déjà chargées, par chemin : chaque balle ou monstre partage la même surface
__cacheImages: dict[str, pygame.Surface] = {}


def chargerImage(chemin: str) -> pygame.Surface:
    if chemin not in __cacheImages:
        __cacheImages[chemin] = pygame.image.load(chemin).convert_alpha()
    return __cacheImages[chemin]


class Entite:
    def __init__(self, name: str, position: pygame.Vector2, image_path: str,
                 collisionRect: pygame.rect.Rect):
        self.name = name
        self.__position = pygame.Vector2(position)
        self.image_path = image_path
        self.__image = self.generate_image()
        self.collisionRect = collisionRect

        # Assure de placer les collionsRest aux bons endroits
        self.setPosition(self.__position)

    def generate_image(self) -> pygame.surface.Surface:
        return chargerImage(self.image_path)
    def recupererImage(self) -> pygame.surface.Surface:
        return self.__image

    def setPosition(self, position: pygame.Vector2) -> None:
        """
        Mets à jour les position de tous les éléments de charactère
        :param position: nouvelle position
        """
        self.__position = pygame.Vector2(position)
        self.collisionRect.centerx = int(self.__position.x * config.tailleCaseRendu[0])
        self.collisionRect.centery = int(self.__position.y * config.tailleCaseRendu[1])

    def getPosition(self) -> pygame.Vector2:
        # Renvoie une copie : un Vector2 est modifiable, on évite de changer la position par erreur
        return pygame.Vector2(self.__position)

    def toucheEntite(self, other: "Entite") -> bool:
        """
        :param other: Deuxième character
        :return: Bolléen relatif à la collision de leurs rectangles de collision
        """
        return self.collisionRect.colliderect(other.collisionRect)
