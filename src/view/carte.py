"""
Carte du labyrinthe (touche M maintenue) : un parchemin où se dessinent seulement les couloirs
déjà explorés. Le monde continue pendant qu'on la consulte : on la lit vite, ou dans un coin sûr.
"""
import math
import random

import pygame

import config
from model.Items import TypeItem
from model.visibilite import estBloquant

PAPIER, PAPIER_SOMBRE, ENCRE, BROUILLARD = (214, 196, 156), (170, 150, 112), (58, 40, 28), (44, 36, 30)


class Carte:
    def __init__(self) -> None:
        self.__fond: pygame.Surface | None = None
        self.__cle = None  # (taille, cases vues, grille) : on ne redessine le fond que s'il a changé
        self.__police = None
        self.__policeTitre = None
        self.ouverture = 0.0  # 0 fermée, 1 ouverte (animation)

    def mettreAJour(self, dt: float, visible: bool) -> None:
        cible = 1.0 if visible else 0.0
        vitesse = dt / config.dureeOuvertureCarte
        self.ouverture = min(cible, self.ouverture + vitesse) if cible > self.ouverture else max(cible, self.ouverture - vitesse)

    def __geometrie(self, ecran: pygame.Surface, grille) -> tuple[pygame.Rect, float]:
        largeur, hauteur = ecran.get_size()
        colonnes, lignes = len(grille), len(grille[0])
        case = min(largeur * 0.62 / colonnes, hauteur * 0.66 / lignes)
        zone = pygame.Rect(0, 0, int(case * colonnes), int(case * lignes))
        zone.center = (largeur // 2, int(hauteur * 0.52))
        return zone, case

    def __construireFond(self, zone: pygame.Rect, case: float, grille, memoire) -> pygame.Surface:
        """Parchemin, couloirs connus à l'encre, le reste dans un brouillard de taches"""
        marge = int(case * 0.9)
        fond = pygame.Surface((zone.w + 2 * marge, zone.h + 2 * marge), pygame.SRCALPHA)
        aleatoire = random.Random(len(grille) * 31 + len(grille[0]))
        papier = fond.get_rect()
        pygame.draw.rect(fond, PAPIER_SOMBRE, papier, border_radius=int(case * 0.4))
        pygame.draw.rect(fond, PAPIER, papier.inflate(-marge * 0.35, -marge * 0.35), border_radius=int(case * 0.3))
        for _ in range(140):  # grain et taches du vieux papier
            point = (aleatoire.uniform(0, papier.w), aleatoire.uniform(0, papier.h))
            teinte = aleatoire.choice((PAPIER_SOMBRE, (196, 176, 136), (226, 210, 172)))
            pygame.draw.circle(fond, teinte, point, aleatoire.uniform(1, case * 0.35))
        for i, colonne in enumerate(grille):
            for j, valeur in enumerate(colonne):
                rect = pygame.Rect(marge + int(i * case), marge + int(j * case), math.ceil(case), math.ceil(case))
                if not memoire.estVue(i, j):
                    bruit = aleatoire.randint(-5, 5)
                    pygame.draw.rect(fond, [c + bruit for c in BROUILLARD], rect)
                elif estBloquant(valeur):
                    pygame.draw.rect(fond, ENCRE, rect)
                    # hachures à la plume
                    for k in range(3):
                        y = rect.y + (k + 0.5) * rect.h / 3
                        pygame.draw.line(fond, (90, 64, 44), (rect.x + 2, y), (rect.right - 2, y), 1)
        return fond

    def dessiner(self, ecran: pygame.Surface, grille, memoire, joueurs: list, indexLocal: int, signaux: list,
                 sortie, items: list, temps: float, titre: str) -> None:
        if self.ouverture <= 0 or not grille or memoire is None:
            return
        zone, case = self.__geometrie(ecran, grille)
        cle = (zone.size, memoire.proportionVue(), id(grille), sum(map(sum, grille)))
        if cle != self.__cle:
            self.__cle = cle
            self.__fond = self.__construireFond(zone, case, grille, memoire)
        if self.__police is None:
            self.__police = pygame.font.SysFont(None, 26)
            self.__policeTitre = pygame.font.SysFont(None, 46)

        # Voile sur le jeu, puis le parchemin qui se déroule (il s'ouvre depuis le centre)
        ouverture = 1 - (1 - self.ouverture) ** 3
        voile = pygame.Surface(ecran.get_size(), pygame.SRCALPHA)
        voile.fill((0, 0, 0, int(205 * ouverture)))
        ecran.blit(voile, (0, 0))
        fond = self.__fond
        hauteurVisible = max(2, int(fond.get_height() * ouverture))
        marge = (fond.get_width() - zone.w) // 2
        position = (zone.x - marge, zone.centery - hauteurVisible // 2)
        ecran.blit(fond, position, pygame.Rect(0, (fond.get_height() - hauteurVisible) // 2, fond.get_width(), hauteurVisible))
        if ouverture < 0.95:
            return

        def versEcran(point) -> tuple[int, int]:
            return int(zone.x + point[0] * case), int(zone.y + point[1] * case)

        # Sortie et clé, si on les a déjà vues
        if sortie is not None and memoire.estVue(int(sortie[0]), int(sortie[1])):
            centre = versEcran(sortie)
            pygame.draw.circle(ecran, (40, 120, 60), centre, int(case * 0.32))
            pygame.draw.circle(ecran, ENCRE, centre, int(case * 0.32), 2)
            texte = self.__police.render("Sortie", True, (30, 90, 45))
            ecran.blit(texte, texte.get_rect(midtop=(centre[0], centre[1] + case * 0.35)))
        for item in items:
            position = item.getPosition()
            if not memoire.estVue(int(position.x), int(position.y)):
                continue
            centre = versEcran(position)
            if item.typeItem == TypeItem.CLE:
                pygame.draw.circle(ecran, (220, 170, 40), centre, int(case * 0.2))
                pygame.draw.circle(ecran, ENCRE, centre, int(case * 0.2), 2)
                texte = self.__police.render("Clé", True, (150, 100, 10))
                ecran.blit(texte, texte.get_rect(midtop=(centre[0], centre[1] + case * 0.22)))
            elif item.typeItem in (TypeItem.FRAGMENT, TypeItem.RUNE):
                pygame.draw.circle(ecran, (120, 60, 160), centre, max(3, int(case * 0.12)))
            else:
                pygame.draw.circle(ecran, (120, 90, 60), centre, max(2, int(case * 0.08)))

        # Signaux de l'équipe
        for joueur, position, genre, texte, restant in signaux:
            centre = versEcran(position)
            couleur = (200, 40, 30) if genre == "monstre" else (40, 60, 160)
            taille = case * 0.18
            pygame.draw.polygon(ecran, couleur, [(centre[0], centre[1] - taille), (centre[0] + taille * 0.7, centre[1]),
                                                 (centre[0], centre[1] + taille), (centre[0] - taille * 0.7, centre[1])])

        # Joueurs : une flèche dans le sens du regard, le joueur local pulse
        for index, joueur in enumerate(joueurs):
            centre = pygame.Vector2(versEcran(joueur.getPosition()))
            couleur = (110, 100, 100) if joueur.estMort() else config.couleursJoueurs[index % len(config.couleursJoueurs)]
            couleur = [int(c * 0.75) for c in couleur]
            direction = pygame.Vector2(joueur.directionVue) if joueur.directionVue.length_squared() else pygame.Vector2(1, 0)
            direction = direction.normalize() * case * 0.45
            if index == indexLocal:
                rayon = case * (0.5 + 0.1 * math.sin(temps * 6))
                pygame.draw.circle(ecran, ENCRE, centre, int(rayon), 3)
                pygame.draw.circle(ecran, couleur, centre, int(rayon), 1)
            pointe = [centre + direction, centre + direction.rotate(140) * 0.7, centre + direction.rotate(-140) * 0.7]
            pygame.draw.polygon(ecran, couleur, pointe)
            pygame.draw.polygon(ecran, ENCRE, pointe, 2)
            if len(joueurs) > 1:
                texte = self.__police.render(f"J{index + 1}", True, ENCRE)
                ecran.blit(texte, texte.get_rect(midbottom=(centre.x, centre.y - case * 0.35)))

        # Titre et légende
        haut = zone.y - int(case * 0.9)
        image = self.__policeTitre.render(titre, True, (235, 222, 190))
        ecran.blit(image, image.get_rect(midbottom=(zone.centerx, haut - 8)))
        explore = int(memoire.proportionVue() * 100)
        legende = self.__police.render(f"Exploré : {explore} %     Le monde continue pendant que vous lisez la carte...",
                                       True, (215, 205, 180))
        ecran.blit(legende, legende.get_rect(midtop=(zone.centerx, zone.bottom + int(case * 0.9) + 8)))
