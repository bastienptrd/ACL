import pygame

import config
from model.Ennemi import Ennemi
from model.Entite import Entite


class Bullet(Entite):
    def __init__(self, position: pygame.Vector2, direction: pygame.Vector2, arme: str = "revolver",
                 proprietaire=None, degats: int = None) -> None:
        """
        :param arme: arme qui a tiré (dégâts, vitesse, portée, effets)
        :param proprietaire: joueur qui a tiré (une balle ne touche jamais son tireur)
        """
        super().__init__("Bullet", position, config.bulette_img_path,
                         pygame.rect.Rect(0, 0, config.tailleCollisionBullet[0] * config.tailleCaseRendu[0],
                                          config.tailleCollisionBullet[1] * config.tailleCaseRendu[1]))
        infos = config.armes.get(arme, config.armes["revolver"])
        self.arme = arme
        self.proprietaire = proprietaire
        self.damage = degats if degats is not None else (config.bullet_damage if arme == "revolver" else infos["degats"])
        self.direction = pygame.Vector2(direction)  # copie : la balle garde sa direction de tir
        self.speed = config.vitesseBullet if arme == "revolver" else infos["vitesse"]
        self.portee = infos["portee"]
        self.percant = infos.get("percant", False)  # traverse les monstres (arbalète, flammes)
        self.effet = infos.get("effet")
        self.dureeEffet = infos.get("dureeEffet", 0)
        self.couleur = infos["couleur"]
        self.distance = 0.0
        self.touches: set[int] = set()  # ce qu'une balle perçante a déjà touché

    def deplacer(self, dt: float) -> None:
        self.setPosition(self.getPosition() + self.direction * self.speed * dt)
        self.distance += self.speed * dt

    def estEpuisee(self) -> bool:
        """True quand la balle a dépassé la portée de son arme"""
        return self.distance >= self.portee

    def toucheEnnemi(self, other: Ennemi) -> bool:
        if id(other) in self.touches:
            return False
        return self.collisionRect.colliderect(other.collisionRect)
