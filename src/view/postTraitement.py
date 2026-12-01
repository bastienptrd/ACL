import math
import random

import pygame

import config

TAILLE_GRAIN = 256


def creerGrain(aleatoire: random.Random) -> pygame.Surface:
    """Tuile de bruit (grain de pellicule), soustraite à l'image : opaque, donc rapide à appliquer"""
    nombre = TAILLE_GRAIN * TAILLE_GRAIN
    bruit = bytes(b * config.opaciteGrain // 255 for b in aleatoire.randbytes(nombre))
    donnees = bytearray(nombre * 3)
    donnees[0::3] = bruit
    donnees[1::3] = bruit
    donnees[2::3] = bruit
    return pygame.image.frombuffer(bytes(donnees), (TAILLE_GRAIN, TAILLE_GRAIN), "RGB").convert()


def forceVignette(x: float, y: float) -> float:
    """0 au centre de l'écran, 1 dans les coins (x et y entre -1 et 1)"""
    distance = math.sqrt(x * x * 0.8 + y * y)
    return min(1.0, max(0.0, (distance - 0.35) / 0.75)) ** 1.6


def creerVignetteMultiplicative(taille: tuple[int, int], opacite: int) -> pygame.Surface:
    """
    Vignette à multiplier avec la carte de lumière (blanc au centre, sombre aux bords) :
    elle ne coûte presque rien car appliquée en basse résolution, avant l'agrandissement.
    """
    largeur, hauteur = taille
    surface = pygame.Surface(taille)
    for x in range(largeur):
        for y in range(hauteur):
            valeur = int(255 * (1 - forceVignette((x + 0.5) / largeur * 2 - 1, (y + 0.5) / hauteur * 2 - 1) * opacite / 255))
            surface.set_at((x, y), (valeur, valeur, valeur))
    return surface


class PostTraitement:
    """
    Effets plein écran appliqués à la fin : désaturation et aberration chromatique quand on est
    mal en point, vignette qui se resserre avec les blessures, pulsation rouge du cœur, grain.
    """

    def __init__(self, graine: int = None) -> None:
        self.__aleatoire = random.Random(graine)
        self.__grains = [creerGrain(self.__aleatoire) for _ in range(3)]
        self.__taille = None
        self.__vignettes: dict = {}
        self.__pulsations: dict = {}
        self.__image = 0
        # Surfaces de travail en demi-résolution (désaturation, aberration), réutilisées à chaque image
        self.__petite = None
        self.__filtreRouge = None
        self.__grande = None

    def __preparer(self, taille) -> None:
        if taille != self.__taille:
            self.__taille = taille
            demi = (max(1, taille[0] // 2), max(1, taille[1] // 2))
            self.__petite = pygame.Surface(demi)
            self.__filtreRouge = pygame.Surface(demi)
            self.__filtreRouge.fill((150, 0, 0))
            self.__grande = pygame.Surface(taille)

    @staticmethod
    def forcePulsation(vie: float, temps: float) -> float:
        """Battement rouge (0 à 1) quand la vie est très basse, au rythme du cœur"""
        if vie >= config.seuilPulsationVie:
            return 0.0
        battement = max(0.0, math.sin(temps * math.tau * 1.6)) ** 4
        return battement * (1 - vie / config.seuilPulsationVie)

    def pulsation(self, tailleCarte: tuple[int, int], vie: float, temps: float) -> pygame.Surface | None:
        """
        Bords de l'écran qui virent au rouge à chaque battement de cœur. Comme la vignette, à multiplier
        avec la carte de lumière (basse résolution) : quasiment gratuit. 6 niveaux mis en cache.
        """
        niveau = round(self.forcePulsation(vie, temps) * 6)
        if niveau == 0:
            return None
        cle = (tuple(tailleCarte), niveau)
        if cle not in self.__pulsations:
            if len(self.__pulsations) > 24:
                self.__pulsations.clear()
            largeur, hauteur = max(8, tailleCarte[0] // 16), max(8, tailleCarte[1] // 16)
            petite = pygame.Surface((largeur, hauteur))
            for x in range(largeur):
                for y in range(hauteur):
                    force = forceVignette((x + 0.5) / largeur * 2 - 1, (y + 0.5) / hauteur * 2 - 1) * niveau / 6
                    autre = int(255 * (1 - 0.85 * min(1.0, force * 1.6)))
                    petite.set_at((x, y), (255, autre, autre))
            self.__pulsations[cle] = pygame.transform.smoothscale(petite, tailleCarte)
        return self.__pulsations[cle]

    def vignette(self, tailleCarte: tuple[int, int], vie: float) -> pygame.Surface:
        """
        Vignette à multiplier avec la carte de lumière : plus on est blessé, plus elle se resserre.
        Calculée pour 8 niveaux de vie, à la taille (réduite) de la carte de lumière.
        """
        niveau = round(min(1.0, max(0.0, 1 - vie)) * 8)
        cle = (tuple(tailleCarte), niveau)
        if cle not in self.__vignettes:
            if len(self.__vignettes) > 32:
                self.__vignettes.clear()
            # Calcul petit (rapide) puis agrandi à la taille de la carte
            petite = (max(8, tailleCarte[0] // 16), max(8, tailleCarte[1] // 16))
            opacite = config.opaciteVignette + (config.opaciteVignetteBlesse - config.opaciteVignette) * niveau / 8
            self.__vignettes[cle] = pygame.transform.smoothscale(creerVignetteMultiplicative(petite, int(opacite)), tailleCarte)
        return self.__vignettes[cle]

    @staticmethod
    def forceDesaturation(vie: float) -> float:
        if vie >= config.seuilDesaturation:
            return 0.0
        return (1 - vie / config.seuilDesaturation) * config.desaturationMax

    @staticmethod
    def forceAberration(vie: float, aberrationCoup: float) -> float:
        permanente = 0.0
        if vie < config.seuilAberrationVie:
            permanente = 0.5 * (1 - vie / config.seuilAberrationVie)
        return min(1.0, max(permanente, aberrationCoup))

    def appliquer(self, ecran: pygame.Surface, vie: float, temps: float, aberrationCoup: float = 0.0) -> None:
        """
        :param vie: proportion de vie restante (0 à 1)
        :param aberrationCoup: entre 0 et 1, juste après un coup reçu
        """
        taille = ecran.get_size()
        self.__preparer(taille)

        # La désaturation, la vignette, la pulsation rouge et le voile rouge sont appliqués avec l'éclairage,
        # en basse résolution (voir GameView). Ici, il ne reste que des opérations rapides (simples blits).
        decalage = int(config.decalageAberration * self.forceAberration(vie, aberrationCoup))
        if decalage >= 1:
            # Fantôme rouge décalé (calculé en demi-résolution) : les contours se dédoublent
            pygame.transform.scale(ecran, self.__petite.get_size(), self.__petite)
            self.__petite.blit(self.__filtreRouge, (0, 0), special_flags=pygame.BLEND_MULT)
            pygame.transform.scale(self.__petite, taille, self.__grande)
            ecran.blit(self.__grande, (decalage, 0), special_flags=pygame.BLEND_ADD)

        # Grain : une tuile différente à chaque image, décalée au hasard
        self.__image += 1
        grain = self.__grains[self.__image % len(self.__grains)]
        decalX, decalY = self.__aleatoire.randrange(TAILLE_GRAIN), self.__aleatoire.randrange(TAILLE_GRAIN)
        for x in range(-decalX, taille[0], TAILLE_GRAIN):
            for y in range(-decalY, taille[1], TAILLE_GRAIN):
                ecran.blit(grain, (x, y), special_flags=pygame.BLEND_RGB_SUB)
