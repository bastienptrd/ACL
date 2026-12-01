"""
Images dessinées par le code (pixel art 32x32 agrandi 2 fois) pour ce qui n'a pas encore d'image :
nouveaux monstres et nouveaux objets. Chaque image n'est dessinée qu'une fois (cache).
Elles mériteraient d'être remplacées un jour par de vrais dessins.
"""
import math

import pygame

__cache: dict = {}
BASE = 32


def __nouvelle() -> pygame.Surface:
    return pygame.Surface((BASE, BASE), pygame.SRCALPHA)


def __agrandir(surface: pygame.Surface) -> pygame.Surface:
    return pygame.transform.scale(surface, (BASE * 2, BASE * 2))


def __rodeur(image: int) -> pygame.Surface:
    s = __nouvelle()
    corps, ombre = (22, 20, 28), (10, 9, 14)
    balancement = (-1, 0, 1)[image]
    # Longues jambes fines
    pygame.draw.line(s, ombre, (14, 22), (13 - balancement, 31), 2)
    pygame.draw.line(s, ombre, (18, 22), (19 + balancement, 31), 2)
    # Corps voûté
    pygame.draw.ellipse(s, corps, (11, 10, 10, 14))
    # Bras démesurés qui pendent jusqu'au sol, doigts crochus
    pygame.draw.line(s, corps, (12, 13), (6 + balancement, 28), 2)
    pygame.draw.line(s, corps, (20, 13), (26 - balancement, 28), 2)
    for doigt in (-1, 0, 1):
        pygame.draw.line(s, ombre, (6 + balancement, 28), (5 + balancement + doigt, 31), 1)
        pygame.draw.line(s, ombre, (26 - balancement, 28), (27 - balancement + doigt, 31), 1)
    # Tête penchée, trop petite
    pygame.draw.ellipse(s, corps, (12, 4, 8, 9))
    pygame.draw.ellipse(s, (60, 10, 10), (13, 8, 2, 2))
    pygame.draw.ellipse(s, (60, 10, 10), (17, 8, 2, 2))
    return __agrandir(s)


def __hurleur(image: int) -> pygame.Surface:
    s = __nouvelle()
    peau, plis, bouche = (178, 182, 160), (120, 125, 105), (25, 5, 8)
    ouverture = (5, 7, 9)[image]
    # Corps rampant
    pygame.draw.ellipse(s, plis, (6, 20, 20, 10))
    for x in (7, 12, 19, 24):
        pygame.draw.line(s, plis, (x, 27), (x - 2, 31), 2)
    # Énorme tête gonflée
    pygame.draw.ellipse(s, peau, (5, 2, 22, 22))
    pygame.draw.arc(s, plis, (7, 4, 18, 18), 0.3, 2.8, 1)
    # Bouche béante qui s'ouvre et se ferme
    pygame.draw.ellipse(s, bouche, (16 - ouverture // 2 - 2, 12, ouverture + 4, ouverture + 2))
    for dent in range(3):
        pygame.draw.line(s, (220, 215, 190), (13 + dent * 3, 12), (14 + dent * 3, 14), 1)
    # Petits yeux enfoncés
    pygame.draw.circle(s, (40, 30, 10), (11, 9), 2)
    pygame.draw.circle(s, (40, 30, 10), (21, 9), 2)
    return __agrandir(s)


def __araignee(image: int) -> pygame.Surface:
    s = __nouvelle()
    noir, reflet = (18, 14, 16), (70, 50, 60)
    decalage = (-1, 1, 0)[image]
    centre = (16, 17)
    # Huit pattes articulées qui alternent
    for cote in (-1, 1):
        for k in range(4):
            angle = math.radians(-60 + k * 40)
            pas = decalage if k % 2 == 0 else -decalage
            genouX = centre[0] + cote * (5 + 3 * math.cos(angle))
            genouY = centre[1] - 3 + k * 2 + pas
            piedX = centre[0] + cote * (11 + 2 * math.cos(angle))
            piedY = centre[1] + 1 + (k - 1.5) * 4 + pas
            pygame.draw.line(s, noir, centre, (genouX, genouY), 1)
            pygame.draw.line(s, noir, (genouX, genouY), (piedX, piedY), 1)
    pygame.draw.ellipse(s, noir, (12, 15, 9, 9))  # abdomen
    pygame.draw.ellipse(s, reflet, (14, 17, 3, 2))
    pygame.draw.ellipse(s, noir, (13, 11, 7, 6))  # tête
    return __agrandir(s)


def __mimique(image: int) -> pygame.Surface:
    s = __nouvelle()
    bois, sombre, chair = (120, 75, 40), (70, 42, 22), (150, 20, 35)
    ouverture = (3, 6, 9)[image]
    # Coffre dont le couvercle est une mâchoire
    pygame.draw.rect(s, bois, (5, 16, 22, 13), border_radius=2)
    pygame.draw.rect(s, sombre, (5, 16, 22, 13), 1, border_radius=2)
    pygame.draw.rect(s, (40, 10, 15), (6, 16 - ouverture, 20, ouverture + 2))  # gueule
    pygame.draw.rect(s, bois, (5, 9 - ouverture, 22, 7), border_radius=2)  # couvercle relevé
    pygame.draw.rect(s, sombre, (5, 9 - ouverture, 22, 7), 1, border_radius=2)
    for x in range(7, 26, 3):  # rangées de dents
        pygame.draw.polygon(s, (235, 230, 210), [(x, 16 - ouverture), (x + 1, 19 - ouverture), (x + 2, 16 - ouverture)])
        pygame.draw.polygon(s, (235, 230, 210), [(x, 17), (x + 1, 14), (x + 2, 17)])
    # Langue qui pend
    pygame.draw.line(s, chair, (16, 17), (18 + ouverture // 3, 26), 3)
    pygame.draw.rect(s, (200, 170, 60), (14, 21, 4, 4))  # serrure
    # Petites pattes griffues
    for x in (7, 13, 19, 25):
        pygame.draw.line(s, sombre, (x, 29), (x - 1, 31), 1)
    return __agrandir(s)


def __fouisseur(image: int) -> pygame.Surface:
    s = __nouvelle()
    peau, plis, griffe = (110, 85, 70), (70, 52, 42), (230, 220, 200)
    tremblement = (-1, 0, 1)[image]
    # Gros ver ridé qui sort de terre
    pygame.draw.ellipse(s, (45, 33, 24), (3, 24, 26, 8))  # trou
    pygame.draw.ellipse(s, peau, (9 + tremblement, 6, 14, 22))
    for y in (12, 16, 20, 24):
        pygame.draw.arc(s, plis, (9 + tremblement, y - 3, 14, 6), math.pi, math.tau, 1)
    # Bouche ronde garnie de crocs
    pygame.draw.circle(s, (35, 8, 10), (16 + tremblement, 10), 4)
    for k in range(6):
        angle = k * math.tau / 6
        pygame.draw.line(s, griffe, (16 + tremblement + math.cos(angle) * 4, 10 + math.sin(angle) * 4),
                         (16 + tremblement + math.cos(angle) * 2, 10 + math.sin(angle) * 2), 1)
    # Griffes de taupe de chaque côté
    for cote in (-1, 1):
        base = (16 + cote * 7 + tremblement, 20)
        pygame.draw.line(s, peau, base, (base[0] + cote * 5, base[1] + 3), 3)
        for doigt in (-1, 0, 1):
            pygame.draw.line(s, griffe, (base[0] + cote * 5, base[1] + 3), (base[0] + cote * 7, base[1] + 4 + doigt * 2), 1)
    return __agrandir(s)


def __feuFollet(image: int) -> pygame.Surface:
    s = __nouvelle()
    # Presque rien : une flamme pâle (sa lueur est dessinée par-dessus, dans le noir)
    hauteur = (11, 13, 12)[image]
    pygame.draw.ellipse(s, (120, 190, 255, 140), (12, 30 - hauteur - 8, 8, hauteur + 4))
    pygame.draw.ellipse(s, (220, 240, 255, 200), (14, 30 - hauteur - 2, 4, hauteur - 2))
    return __agrandir(s)


def __fusee() -> pygame.Surface:
    s = __nouvelle()
    pygame.draw.rect(s, (190, 30, 25), (13, 8, 6, 18), border_radius=2)
    pygame.draw.rect(s, (240, 220, 200), (13, 14, 6, 3))
    pygame.draw.rect(s, (90, 20, 15), (13, 24, 6, 3))
    pygame.draw.polygon(s, (255, 190, 80), [(14, 8), (16, 3), (18, 8)])
    return __agrandir(s)


def __leurre() -> pygame.Surface:
    s = __nouvelle()
    pygame.draw.rect(s, (110, 65, 35), (7, 13, 18, 12), border_radius=2)
    pygame.draw.rect(s, (150, 95, 55), (7, 11, 18, 4), border_radius=2)
    pygame.draw.circle(s, (220, 180, 70), (16, 19), 3)
    pygame.draw.line(s, (220, 180, 70), (25, 18), (29, 18), 2)  # manivelle
    pygame.draw.line(s, (220, 180, 70), (29, 18), (29, 14), 2)
    return __agrandir(s)


def __cle() -> pygame.Surface:
    s = __nouvelle()
    or_, sombre = (235, 195, 70), (150, 110, 30)
    pygame.draw.circle(s, or_, (10, 16), 6, 3)
    pygame.draw.line(s, or_, (15, 16), (28, 16), 3)
    pygame.draw.line(s, or_, (24, 16), (24, 21), 2)
    pygame.draw.line(s, or_, (27, 16), (27, 20), 2)
    pygame.draw.circle(s, sombre, (10, 16), 2)
    return __agrandir(s)


__dessins = {"Rodeur": __rodeur, "Hurleur": __hurleur, "Araignee": __araignee, "Mimique": __mimique,
             "Fouisseur": __fouisseur, "FeuFollet": __feuFollet}
__objets = {"fusee": __fusee, "leurre": __leurre, "cle": __cle}


def imagesMonstre(nom: str) -> list[pygame.Surface]:
    """Les 3 images d'animation d'un monstre dessiné par le code"""
    cle = ("monstre", nom)
    if cle not in __cache:
        __cache[cle] = [__dessins[nom](i) for i in range(3)]
    return __cache[cle]


def imageObjet(nom: str) -> pygame.Surface:
    cle = ("objet", nom)
    if cle not in __cache:
        __cache[cle] = __objets[nom]()
    return __cache[cle]
