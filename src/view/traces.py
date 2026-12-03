"""
Traces laissées dans le labyrinthe : sang, impacts, brûlures, empreintes de pas.
Elles restent au sol (dessinées avant l'éclairage : on ne les découvre qu'en les éclairant)
et racontent ce qui s'est passé : un couloir couvert de sang vert, c'est qu'on s'y est battu.
"""
import math
import random

import pygame

import config

SANG, IMPACT, EMPREINTE, BRULURE = "sang", "impact", "empreinte", "brulure"


class Trace:
    __slots__ = ("genre", "position", "image", "taille", "vie", "dureeVie", "angle", "rendu")

    def __init__(self, genre, position, image, taille, dureeVie, angle=0.0):
        self.genre = genre
        self.position = pygame.Vector2(position)
        self.image = image  # surface de référence (taille indépendante de l'écran)
        self.taille = taille  # en cases
        self.vie = dureeVie
        self.dureeVie = dureeVie
        self.angle = angle
        self.rendu = None  # (taille en pixels, surface tournée et mise à l'échelle)


def _tache(rayon: int, couleur, aleatoire: random.Random, gouttes: int) -> pygame.Surface:
    """Une flaque irrégulière entourée de gouttelettes"""
    taille = rayon * 4
    surface = pygame.Surface((taille, taille), pygame.SRCALPHA)
    centre = pygame.Vector2(taille / 2, taille / 2)
    sombre = [int(c * 0.65) for c in couleur]
    for _ in range(7):
        decalage = pygame.Vector2(aleatoire.uniform(-0.5, 0.5), aleatoire.uniform(-0.5, 0.5)) * rayon
        pygame.draw.circle(surface, (*sombre, 210), centre + decalage, int(rayon * aleatoire.uniform(0.45, 0.8)))
    pygame.draw.circle(surface, (*couleur, 200), centre, int(rayon * 0.55))
    for _ in range(gouttes):
        angle = aleatoire.uniform(0, math.tau)
        distance = rayon * aleatoire.uniform(0.9, 1.9)
        point = centre + pygame.Vector2(math.cos(angle), math.sin(angle)) * distance
        pygame.draw.circle(surface, (*sombre, 200), point, max(1, int(rayon * aleatoire.uniform(0.06, 0.16))))
    return surface


def _impact(rayon: int, aleatoire: random.Random) -> pygame.Surface:
    taille = rayon * 4
    surface = pygame.Surface((taille, taille), pygame.SRCALPHA)
    centre = (taille // 2, taille // 2)
    for _ in range(6):
        angle = aleatoire.uniform(0, math.tau)
        bout = (centre[0] + math.cos(angle) * rayon * 1.6, centre[1] + math.sin(angle) * rayon * 1.6)
        pygame.draw.line(surface, (20, 18, 16, 150), centre, bout, 1)
    pygame.draw.circle(surface, (15, 12, 10, 220), centre, max(1, rayon // 2))
    return surface


def _brulure(rayon: int, aleatoire: random.Random) -> pygame.Surface:
    taille = rayon * 4
    surface = pygame.Surface((taille, taille), pygame.SRCALPHA)
    centre = pygame.Vector2(taille / 2, taille / 2)
    for i in range(10):
        decalage = pygame.Vector2(aleatoire.uniform(-1, 1), aleatoire.uniform(-1, 1)) * rayon * 0.7
        pygame.draw.circle(surface, (12, 10, 8, 60 + i * 8), centre + decalage, int(rayon * aleatoire.uniform(0.4, 0.9)))
    return surface


def _empreinte(rayon: int, couleur) -> pygame.Surface:
    surface = pygame.Surface((rayon * 2, rayon * 3), pygame.SRCALPHA)
    pygame.draw.ellipse(surface, (*couleur, 170), (0, 0, rayon * 2, int(rayon * 1.9)))
    pygame.draw.ellipse(surface, (*couleur, 170), (int(rayon * 0.3), int(rayon * 2.0), int(rayon * 1.4), rayon))
    return surface


class Traces:
    """Les traces au sol, avec un nombre maximum (les plus anciennes s'effacent)"""

    def __init__(self) -> None:
        self.__traces: list[Trace] = []
        self.__aleatoire = random.Random(3)
        self.__pas: dict = {}  # id(joueur) -> [pas ensanglantés restants, couleur, distance depuis le dernier pas, pied]
        self.__dernieresPositions: dict = {}

    def vider(self) -> None:
        self.__traces = []
        self.__pas = {}
        self.__dernieresPositions = {}

    def nombre(self) -> int:
        return len(self.__traces)

    def recupTraces(self) -> list[Trace]:
        return self.__traces

    def __ajouter(self, trace: Trace) -> None:
        self.__traces.append(trace)
        if len(self.__traces) > config.tracesMax:
            # On retire les traces les plus anciennes
            self.__traces.pop(0)

    # region Création
    def sang(self, position, couleur, taille: float = 0.18, direction=None) -> None:
        """Éclaboussure : projetée un peu plus loin dans le sens du coup"""
        if couleur is None:
            return
        position = pygame.Vector2(position)
        if direction is not None and pygame.Vector2(direction).length_squared() > 0:
            position += pygame.Vector2(direction).normalize() * self.__aleatoire.uniform(0.05, 0.25)
        image = _tache(24, couleur, self.__aleatoire, self.__aleatoire.randint(3, 8))
        self.__ajouter(Trace(SANG, position, image, taille * self.__aleatoire.uniform(0.8, 1.3), config.dureeTraces,
                             self.__aleatoire.uniform(0, 360)))

    def impact(self, position) -> None:
        self.__ajouter(Trace(IMPACT, position, _impact(10, self.__aleatoire), 0.12, config.dureeTraces * 0.5,
                             self.__aleatoire.uniform(0, 360)))

    def brulure(self, position) -> None:
        self.__ajouter(Trace(BRULURE, position, _brulure(20, self.__aleatoire), 0.35, config.dureeTraces,
                             self.__aleatoire.uniform(0, 360)))

    # endregion

    def mettreAJour(self, dt: float, joueurs=()) -> None:
        for trace in self.__traces:
            trace.vie -= dt
        if any(trace.vie <= 0 for trace in self.__traces):
            self.__traces = [trace for trace in self.__traces if trace.vie > 0]
        self.__marcher(joueurs)

    def __marcher(self, joueurs) -> None:
        """Qui marche dans le sang laisse des empreintes sur quelques pas"""
        for joueur in joueurs:
            if joueur.estMort():
                continue
            position = joueur.getPosition()
            cle = id(joueur)
            avant = self.__dernieresPositions.get(cle)
            self.__dernieresPositions[cle] = position
            if avant is None:
                continue
            pas = self.__pas.get(cle)
            for trace in self.__traces:
                if trace.genre == SANG and trace.position.distance_squared_to(position) < (trace.taille * 0.5) ** 2:
                    couleur = trace.image.get_at((trace.image.get_width() // 2, trace.image.get_height() // 2))
                    pas = [config.pasEnsanglantes, (couleur.r, couleur.g, couleur.b), 0.0, 1]
                    self.__pas[cle] = pas
                    break
            if not pas or pas[0] <= 0:
                continue
            deplacement = position - avant
            pas[2] += deplacement.length()
            if pas[2] < config.longueurPas or deplacement.length_squared() == 0:
                continue
            pas[2] = 0.0
            pas[0] -= 1
            pas[3] = -pas[3]
            cote = deplacement.normalize().rotate(90) * 0.05 * pas[3]
            angle = -math.degrees(math.atan2(deplacement.y, deplacement.x)) - 90
            couleur = [int(c * (0.4 + 0.6 * pas[0] / config.pasEnsanglantes)) for c in pas[1]]
            self.__ajouter(Trace(EMPREINTE, position + cote, _empreinte(6, couleur), 0.07, config.dureeTraces * 0.6, angle))

    def dessiner(self, ecran: pygame.Surface, convertir, tailleCase: float) -> None:
        largeur, hauteur = ecran.get_size()
        for trace in self.__traces:
            centre = convertir(trace.position)
            pixels = max(2, int(trace.taille * tailleCase * (2.0 if trace.genre in (SANG, IMPACT, BRULURE) else 1.0)))
            if not (-pixels <= centre[0] <= largeur + pixels and -pixels <= centre[1] <= hauteur + pixels):
                continue
            if trace.rendu is None or trace.rendu[0] != pixels:
                largeurImage, hauteurImage = trace.image.get_size()
                echelle = pixels / max(largeurImage, hauteurImage)
                trace.rendu = (pixels, pygame.transform.rotozoom(trace.image, trace.angle, echelle))
            image = trace.rendu[1]
            opacite = min(1.0, trace.vie / config.fonduTraces)
            if opacite < 1.0:
                image = image.copy()
                image.set_alpha(int(255 * opacite))
            ecran.blit(image, image.get_rect(center=centre))
