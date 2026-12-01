import pygame

import config


class Collisions:
    def __init__(self, murs=None):
        if murs is None:
            murs = []
        self.murs = murs

    def murs_depuis_grille(self, grille, taille_case):
        self.murs = []
        self.__cases = {}  # case -> rectangle du mur : on ne teste que les murs autour (bien plus rapide)
        self.__taille = taille_case
        for x in range(len(grille)):
            for y in range(len(grille[x])):
                if grille[x][y] == config.caseMur or grille[x][y] == config.caseObstacle:
                    mur = pygame.Rect(x * taille_case[0], y * taille_case[1], taille_case[0], taille_case[1])
                    self.murs.append(mur)
                    self.__cases[(x, y)] = mur
        self.__mursIndexes = self.murs

    def __mursProches(self, rect):
        """Murs des cases que le rectangle recouvre (tous les murs si la liste a été changée à la main)"""
        if getattr(self, "_Collisions__mursIndexes", None) is not self.murs:
            return self.murs
        largeur, hauteur = self.__taille
        return [self.__cases[(x, y)]
                for x in range(rect.left // largeur, (rect.right - 1) // largeur + 1)
                for y in range(rect.top // hauteur, (rect.bottom - 1) // hauteur + 1) if (x, y) in self.__cases]

    def touche_un_mur(self, joueur_rect):
        for mur in self.__mursProches(joueur_rect):
            if joueur_rect.colliderect(mur):
                return True
        return False

    def bullet_touche_mur(self, bullet_rect):
        for mur in self.__mursProches(bullet_rect):
            if bullet_rect.colliderect(mur):
                return True
        return False

    def deplacer(self, joueur_rect, dx, dy):
        joueur_rect.x += dx
        for mur in self.murs:
            if joueur_rect.colliderect(mur):
                if dx > 0:
                    joueur_rect.right = mur.left
                elif dx < 0:
                    joueur_rect.left = mur.right

        joueur_rect.y += dy
        for mur in self.murs:
            if joueur_rect.colliderect(mur):
                if dy > 0:
                    joueur_rect.bottom = mur.top
                elif dy < 0:
                    joueur_rect.top = mur.bottom
