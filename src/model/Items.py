from enum import Enum

import pygame

import config
import sprites
from model.Entite import Entite


class TypeItem(Enum):
    BANDAGE = "bandage"
    PILE = "pile"
    MUNITION = "munition"
    FUSEE = "fusee"
    LEURRE = "leurre"
    CLE = "cle"
    ARME = "arme"
    FRAGMENT = "fragment"
    RUNE = "rune"


class Items(Entite):
    def __init__(self, typeItem: TypeItem, position: pygame.Vector2, variante=None) -> None:
        """
        :param variante: précise l'objet : nom de l'arme, numéro du fragment ou de la rune
        """
        self.typeItem = typeItem
        self.variante = variante
        self.__tempsSurItem = 0.0
        self.tempsAnimation = 0.0  # temps de jeu écoulé, sert à l'oscillation à l'écran
    #image selon le type d'objet
        if typeItem == TypeItem.BANDAGE:
            image = config.bandage_img_path
        elif typeItem == TypeItem.PILE:
            image = config.torche_img_path
        elif typeItem == TypeItem.MUNITION:
            image = config.munition_img_path
        else:
            image = None  # dessiné par le code (voir sprites.py)
        self.tempsRamassage = config.tempsRamassageParType.get(typeItem.value, config.tempsRamassageItem)

        super().__init__( "Item",position,image,
                         pygame.rect.Rect( 0, 0, config.tailleCollisionItem[0] * config.tailleCaseRendu[0],
                                        config.tailleCollisionItem[1] * config.tailleCaseRendu[1]
            )
         )

    def generate_image(self):
        if self.image_path is None:
            if self.typeItem == TypeItem.ARME:
                return sprites.imageArme(self.variante)
            return sprites.imageObjet(self.typeItem.value)
        return super().generate_image()

    def mettreAJour(self, dt: float, joueurSurItem: bool) -> bool:
        self.tempsAnimation += dt
        if joueurSurItem:
            self.__tempsSurItem += dt
        else:
            self.__tempsSurItem = 0
        return self.__tempsSurItem >= self.tempsRamassage

    def definirProgression(self, progression: float) -> None:
        """Réseau : le client affiche la jauge de ramassage calculée par l'hôte"""
        self.__tempsSurItem = progression * self.tempsRamassage

    def progression(self) -> float:
        """
        Calcule la progression du ramassage de l'objet.

        Returns:
            float : valeur comprise entre 0 et 1.
                    0 signifie que le ramassage commence,
                    1 signifie que l'objet peut être récupéré.
        """
        return min(1.0, self.__tempsSurItem / self.tempsRamassage)
