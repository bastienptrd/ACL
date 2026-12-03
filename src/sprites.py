"""
Images dessinées par le code (pixel art 32x32 agrandi 2 fois) pour ce qui n'a pas encore d'image :
nouveaux monstres et nouveaux objets. Chaque image n'est dessinée qu'une fois (cache).
Elles mériteraient d'être remplacées un jour par de vrais dessins.
"""
import math

import pygame

import config

__cache: dict = {}
BASE = 32


def __nouvelle() -> pygame.Surface:
    return pygame.Surface((BASE, BASE), pygame.SRCALPHA)


def __contour(surface: pygame.Surface, couleur=(12, 10, 14)) -> pygame.Surface:
    """Contour sombre d'un pixel autour de la silhouette : le style du pack de textures"""
    masque = pygame.mask.from_surface(surface)
    resultat = surface.copy()
    largeur, hauteur = surface.get_size()
    for x, y in masque.outline():
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = x + dx, y + dy
            if 0 <= nx < largeur and 0 <= ny < hauteur and not masque.get_at((nx, ny)):
                resultat.set_at((nx, ny), couleur)
    return resultat


def __agrandir(surface: pygame.Surface) -> pygame.Surface:
    if config.packTextures:
        surface = __contour(surface)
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


def __rat(image: int) -> pygame.Surface:
    s = __nouvelle()
    poil, rose = (95, 85, 80), (220, 150, 150)
    pas = (-1, 1, 0)[image]
    pygame.draw.ellipse(s, poil, (8, 16, 14, 9))  # corps
    pygame.draw.polygon(s, poil, [(21, 17), (27, 20), (21, 23)])  # museau
    pygame.draw.circle(s, rose, (27, 20), 1)
    pygame.draw.circle(s, poil, (19, 15), 2)  # oreille
    pygame.draw.line(s, rose, (8, 21), (2, 18 + pas), 1)  # queue
    pygame.draw.line(s, rose, (2, 18 + pas), (0, 22), 1)
    for x in (11, 18):
        pygame.draw.line(s, (60, 52, 48), (x, 24), (x + pas, 27), 1)
    return __agrandir(s)


def __goule(image: int) -> pygame.Surface:
    s = __nouvelle()
    peau, sombre, sang = (120, 135, 105), (70, 80, 60), (110, 15, 20)
    pas = (-1, 0, 1)[image]
    # À quatre pattes, l'échine saillante
    pygame.draw.ellipse(s, peau, (6, 12, 20, 12))
    for x in range(9, 24, 3):
        pygame.draw.circle(s, sombre, (x, 13), 1)
    for x, d in ((8, pas), (13, -pas), (19, pas), (24, -pas)):
        pygame.draw.line(s, sombre, (x, 22), (x + d, 30), 2)
    # Tête basse et longue mâchoire
    pygame.draw.ellipse(s, peau, (20, 9, 10, 10))
    pygame.draw.line(s, sang, (23, 17), (30, 16), 2)
    for k in range(3):
        pygame.draw.line(s, (230, 225, 200), (24 + 2 * k, 16), (24 + 2 * k, 18), 1)
    return __agrandir(s)


def __gardien(image: int) -> pygame.Surface:
    s = __nouvelle()
    armure, chair, chaine = (60, 50, 70), (120, 70, 110), (150, 150, 160)
    souffle = (0, 1, 0)[image]
    pygame.draw.rect(s, armure, (7, 10 - souffle, 18, 18), border_radius=4)  # torse cuirassé
    pygame.draw.rect(s, chair, (10, 13 - souffle, 12, 8))
    for x in (4, 25):  # bras énormes
        pygame.draw.rect(s, armure, (x, 12, 4, 13), border_radius=2)
        pygame.draw.circle(s, chair, (x + 2, 27), 3)
    pygame.draw.line(s, chaine, (6, 27), (3, 31), 1)
    pygame.draw.line(s, chaine, (26, 27), (29, 31), 1)
    pygame.draw.rect(s, armure, (11, 28, 4, 4))
    pygame.draw.rect(s, armure, (17, 28, 4, 4))
    # Heaume à cornes
    pygame.draw.rect(s, (40, 34, 48), (11, 2 - souffle, 10, 9), border_radius=2)
    pygame.draw.polygon(s, (200, 190, 170), [(11, 4), (6, 0), (10, 6)])
    pygame.draw.polygon(s, (200, 190, 170), [(21, 4), (26, 0), (22, 6)])
    pygame.draw.line(s, (255, 60, 255), (13, 6 - souffle), (19, 6 - souffle), 1)  # fente des yeux
    return __agrandir(s)


def __etranger(image: int) -> pygame.Surface:
    s = __nouvelle()
    cape = (25, 22, 30)
    ondule = (0, 1, 0)[image]
    pygame.draw.polygon(s, cape, [(16, 3), (24, 12), (26, 31 - ondule), (6, 31 + ondule - 1), (8, 12)])
    pygame.draw.ellipse(s, (8, 6, 10), (12, 6, 8, 8))  # capuche vide
    return __agrandir(s)


def __fragment() -> pygame.Surface:
    s = __nouvelle()
    pygame.draw.polygon(s, (215, 200, 165), [(8, 7), (24, 6), (25, 25), (9, 26), (11, 17)])
    for y in (11, 15, 19, 22):
        pygame.draw.line(s, (120, 100, 80), (12, y), (22, y), 1)
    return __agrandir(s)


def __rune() -> pygame.Surface:
    s = __nouvelle()
    pygame.draw.ellipse(s, (90, 80, 110), (7, 9, 18, 15))
    pygame.draw.lines(s, (220, 180, 255), False, [(12, 13), (16, 19), (20, 13), (16, 16)], 2)
    return __agrandir(s)


def __arme(nom: str) -> pygame.Surface:
    s = __nouvelle()
    metal, bois, sombre = (150, 150, 160), (120, 80, 45), (50, 50, 55)
    if nom == "fusilPompe":
        pygame.draw.rect(s, metal, (4, 14, 20, 3))
        pygame.draw.rect(s, sombre, (8, 17, 10, 2))
        pygame.draw.polygon(s, bois, [(22, 13), (29, 16), (29, 20), (22, 18)])
    elif nom == "mitraillette":
        pygame.draw.rect(s, sombre, (6, 13, 18, 5))
        pygame.draw.rect(s, metal, (3, 14, 4, 2))
        pygame.draw.rect(s, sombre, (13, 18, 3, 7))
        pygame.draw.rect(s, sombre, (20, 17, 3, 5))
    elif nom == "arbalete":
        pygame.draw.rect(s, bois, (8, 15, 18, 3))
        pygame.draw.arc(s, metal, (4, 6, 10, 20), -1.4, 1.4, 2)
        pygame.draw.line(s, (220, 220, 220), (8, 7), (8, 25), 1)
    elif nom == "taser":
        pygame.draw.rect(s, (230, 200, 40), (9, 13, 13, 6), border_radius=2)
        pygame.draw.rect(s, sombre, (16, 19, 4, 6))
        pygame.draw.line(s, (120, 200, 255), (8, 14), (5, 12), 1)
        pygame.draw.line(s, (120, 200, 255), (8, 17), (5, 19), 1)
    elif nom == "lanceFlammes":
        pygame.draw.rect(s, (180, 40, 30), (14, 10, 8, 14), border_radius=3)
        pygame.draw.rect(s, metal, (4, 15, 12, 3))
        pygame.draw.circle(s, (255, 140, 40), (4, 16), 2)
    elif nom == "revolver" or nom not in config.armes:
        pygame.draw.rect(s, metal, (7, 14, 14, 3))
        pygame.draw.circle(s, sombre, (19, 16), 3)
        pygame.draw.polygon(s, bois, [(20, 17), (25, 17), (26, 24), (22, 24)])
    else:
        # Arsenal étendu : silhouette selon la portée, couleur de l'arme, gemme de la couleur de sa rareté
        infos = config.armes[nom]
        couleur = infos["couleur"]
        corps = [int(c * 0.55) for c in couleur]
        longueur = max(10, min(24, int(infos["portee"] * 1.6)))
        debut = 26 - longueur
        pygame.draw.rect(s, corps, (debut, 13, longueur, 5), border_radius=2)
        pygame.draw.rect(s, couleur, (debut - 3, 14, 4, 3))
        pygame.draw.rect(s, sombre, (20, 18, 4, 7), border_radius=1)
        if infos.get("explosion") or infos.get("aspiration"):
            pygame.draw.circle(s, couleur, (debut, 15), 4)
        if infos.get("projectiles", 1) > 1:
            pygame.draw.rect(s, corps, (debut + 2, 9, longueur - 4, 3))
        gemme = config.couleursRaretes[infos.get("rarete", 0)]
        pygame.draw.circle(s, gemme, (16, 15), 2)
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
             "Fouisseur": __fouisseur, "FeuFollet": __feuFollet, "Rat": __rat, "Goule": __goule,
             "Gardien": __gardien, "Etranger": __etranger}
__objets = {"fusee": __fusee, "leurre": __leurre, "cle": __cle, "fragment": __fragment, "rune": __rune}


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


def imageArme(nom: str) -> pygame.Surface:
    cle = ("arme", nom)
    if cle not in __cache:
        __cache[cle] = __arme(nom)
    return __cache[cle]
