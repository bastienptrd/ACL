"""
Génère le pack de textures « Lanterne » (pixel art) dans assets/images/pack/.
Tout est dessiné par ce script, de façon déterministe : on peut le relancer pour retoucher le style.

    uv run python outils/generer_textures.py

Les images d'origine (assets/images/...) ne sont pas touchées : config.packTextures choisit le pack utilisé.
"""
import math
import os
import random

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
import pygame  # noqa: E402

RACINE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "images", "pack")
COULEUR_TRANSPARENTE_BARRE = (63, 72, 204)  # l'intérieur de la barre de vie (rendu transparent par le jeu)


# region Outils de dessin
def surface(largeur, hauteur):
    return pygame.Surface((largeur, hauteur), pygame.SRCALPHA)


def melanger(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def nuancer(couleur, facteur):
    return tuple(max(0, min(255, int(c * facteur))) for c in couleur[:3])


def bruit(s, aleatoire, couleurs, densite, rect=None):
    """Mouchetures de pixels (grain de la pierre, de la terre...)"""
    rect = rect or s.get_rect()
    for _ in range(int(rect.w * rect.h * densite)):
        x, y = rect.x + aleatoire.randrange(rect.w), rect.y + aleatoire.randrange(rect.h)
        s.set_at((x, y), aleatoire.choice(couleurs))


def contour(s, couleur=(12, 10, 14)):
    """Contour sombre d'un pixel autour de la silhouette : le style des sprites du pack"""
    masque = pygame.mask.from_surface(s)
    bord = masque.outline()
    resultat = s.copy()
    for x, y in bord:
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = x + dx, y + dy
            if 0 <= nx < s.get_width() and 0 <= ny < s.get_height() and not masque.get_at((nx, ny)):
                resultat.set_at((nx, ny), couleur)
    return resultat


def sauver(s, *chemin):
    fichier = os.path.join(RACINE, *chemin)
    os.makedirs(os.path.dirname(fichier), exist_ok=True)
    pygame.image.save(s, fichier)
    return fichier


def agrandir(s, facteur):
    return pygame.transform.scale(s, (s.get_width() * facteur, s.get_height() * facteur))
# endregion


# region Tuiles : un style de sol et de mur par lieu
STYLES = {
    # nom: (sol, palette sol, mur, palette mur)
    "labyrinthe": ("dalles", [(78, 74, 80), (92, 88, 94), (64, 60, 66), (106, 100, 104)], "pierres", [(96, 84, 76), (118, 104, 92), (72, 62, 56), (140, 124, 108)]),
    "grotte": ("roche", [(84, 72, 60), (98, 86, 72), (70, 60, 50), (112, 98, 82)], "roche", [(70, 60, 52), (88, 76, 64), (54, 46, 40), (104, 92, 78)]),
    "foret": ("terre", [(62, 74, 44), (74, 88, 52), (52, 60, 36), (90, 100, 58)], "haie", [(34, 62, 34), (46, 80, 42), (24, 44, 26), (62, 98, 52)]),
    "glacier": ("glace", [(150, 186, 214), (172, 206, 230), (130, 166, 198), (210, 232, 248)], "blocsGlace", [(120, 160, 200), (150, 188, 222), (96, 132, 172), (200, 226, 246)]),
    "volcan": ("roche", [(72, 50, 44), (88, 60, 50), (56, 38, 34), (110, 70, 52)], "basalte", [(46, 38, 40), (62, 52, 54), (32, 26, 28), (90, 50, 36)]),
    "marais": ("terre", [(58, 64, 44), (70, 76, 50), (46, 50, 36), (84, 88, 58)], "racines", [(52, 44, 34), (70, 60, 44), (36, 30, 24), (90, 80, 56)]),
    "cimetiere": ("paves", [(84, 88, 90), (100, 104, 106), (68, 72, 74), (118, 120, 120)], "pierres", [(92, 94, 100), (112, 114, 120), (70, 72, 78), (134, 136, 140)]),
    "ville": ("paves", [(88, 86, 84), (104, 100, 98), (70, 68, 66), (122, 118, 112)], "briques", [(128, 66, 52), (150, 82, 64), (100, 50, 40), (172, 104, 82)]),
    "colisee": ("sable", [(184, 160, 118), (200, 178, 134), (164, 140, 100), (214, 196, 154)], "marbre", [(204, 196, 182), (222, 216, 204), (180, 170, 156), (240, 236, 226)]),
    "mine": ("roche", [(88, 76, 62), (102, 90, 74), (72, 62, 50), (118, 104, 86)], "etais", [(78, 66, 54), (96, 82, 66), (60, 50, 42), (140, 100, 60)]),
    "laboratoire": ("carrelage", [(196, 206, 210), (214, 222, 226), (170, 182, 188), (232, 238, 240)], "metal", [(110, 122, 132), (132, 144, 154), (86, 96, 106), (168, 180, 190)]),
    "arene": ("sable", [(150, 120, 150), (166, 136, 166), (130, 104, 132), (184, 156, 184)], "marbre", [(170, 150, 180), (190, 172, 200), (146, 128, 156), (214, 200, 224)]),
}


def sol(style, palette, graine):
    a = random.Random(graine)
    s = surface(32, 32)
    base, clair, sombre, eclat = palette
    s.fill(base)
    if style == "dalles":
        # Quatre dalles irrégulières, joints sombres, fissures
        for x0, y0 in ((0, 0), (16, 0), (0, 16), (16, 16)):
            teinte = melanger(base, clair if a.random() < 0.5 else sombre, a.uniform(0.1, 0.4))
            pygame.draw.rect(s, teinte, (x0 + 1, y0 + 1, 14, 14))
            pygame.draw.line(s, clair, (x0 + 1, y0 + 1), (x0 + 14, y0 + 1))
        for k in (0, 15, 16, 31):
            pygame.draw.line(s, sombre, (k, 0), (k, 31))
            pygame.draw.line(s, sombre, (0, k), (31, k))
        bruit(s, a, [sombre, clair, eclat], 0.06)
        if a.random() < 0.6:
            x, y = a.randrange(4, 28), a.randrange(4, 28)
            for _ in range(5):
                nx, ny = x + a.choice((-1, 0, 1)), y + a.choice((1, 0))
                pygame.draw.line(s, nuancer(sombre, 0.7), (x, y), (nx, ny))
                x, y = nx, ny
    elif style == "paves":
        for ligne in range(4):
            decalage = 4 if ligne % 2 else 0
            for colonne in range(-1, 4):
                rect = pygame.Rect(colonne * 8 + decalage, ligne * 8, 7, 7)
                pygame.draw.rect(s, melanger(base, a.choice((clair, sombre, eclat)), a.uniform(0, 0.45)), rect, border_radius=2)
        bruit(s, a, [sombre], 0.04)
    elif style == "carrelage":
        for x in range(0, 32, 8):
            for y in range(0, 32, 8):
                pygame.draw.rect(s, clair if (x + y) // 8 % 2 else base, (x, y, 8, 8))
                pygame.draw.line(s, sombre, (x, y), (x + 7, y))
                pygame.draw.line(s, sombre, (x, y), (x, y + 7))
        bruit(s, a, [eclat], 0.02)
    elif style == "glace":
        bruit(s, a, [clair, eclat, sombre], 0.15)
        for _ in range(3):
            x = a.randrange(32)
            pygame.draw.line(s, eclat, (x, 31), (x + a.randint(4, 10), 31 - a.randint(6, 14)))
        for _ in range(2):
            x, y = a.randrange(32), a.randrange(32)
            pygame.draw.line(s, sombre, (x, y), (x + a.randint(-6, 6), y + a.randint(-6, 6)))
    elif style == "sable":
        bruit(s, a, [clair, sombre, eclat], 0.22)
        for y in range(3, 32, 7):
            for x in range(32):
                if math.sin(x * 0.4 + y) > 0.6:
                    s.set_at((x, y), clair)
    elif style == "terre":
        bruit(s, a, [clair, sombre, eclat], 0.2)
        for _ in range(a.randint(2, 4)):
            # touffes d'herbe et feuilles mortes
            x, y = a.randrange(2, 30), a.randrange(4, 30)
            for k in range(3):
                pygame.draw.line(s, eclat, (x + k, y), (x + k - 1 + k, y - a.randint(2, 4)))
        for _ in range(a.randint(1, 3)):
            pygame.draw.circle(s, (110, 70, 34), (a.randrange(32), a.randrange(32)), 1)
    else:  # roche
        bruit(s, a, [clair, sombre, eclat], 0.18)
        for _ in range(a.randint(2, 4)):
            x, y, r = a.randrange(32), a.randrange(32), a.randint(2, 4)
            pygame.draw.circle(s, melanger(base, sombre, 0.5), (x, y), r)
            pygame.draw.circle(s, clair, (x - 1, y - 1), max(1, r - 2))
    return s


def mur(style, palette, graine):
    a = random.Random(graine)
    s = surface(32, 32)
    base, clair, sombre, eclat = palette
    s.fill(sombre)
    if style in ("pierres", "briques", "marbre"):
        hauteurs = {"pierres": 8, "briques": 6, "marbre": 16}[style]
        largeurs = {"pierres": (10, 16), "briques": (12, 12), "marbre": (32, 32)}[style]
        y, ligne = 0, 0
        while y < 32:
            x = -a.randint(0, 6) if style != "marbre" else 0
            if style == "briques" and ligne % 2:
                x = -6
            while x < 32:
                largeur = a.randint(*largeurs)
                teinte = melanger(base, a.choice((clair, sombre, eclat)), a.uniform(0, 0.35))
                pygame.draw.rect(s, teinte, (x + 1, y + 1, largeur - 1, hauteurs - 1))
                pygame.draw.line(s, clair, (x + 1, y + 1), (x + largeur - 1, y + 1))
                pygame.draw.line(s, nuancer(sombre, 0.8), (x + 1, y + hauteurs - 1), (x + largeur - 1, y + hauteurs - 1))
                x += largeur
            y += hauteurs
            ligne += 1
        if style == "marbre":
            for _ in range(3):
                x, y = a.randrange(32), a.randrange(32)
                for _ in range(8):
                    nx, ny = x + a.choice((-1, 1)), y + 1
                    pygame.draw.line(s, nuancer(base, 0.85), (x, y), (nx, ny))
                    x, y = nx, ny
            pygame.draw.line(s, sombre, (0, 15), (31, 15))
        bruit(s, a, [sombre], 0.03)
    elif style == "haie":
        for _ in range(60):
            x, y, r = a.randrange(32), a.randrange(32), a.randint(2, 4)
            pygame.draw.circle(s, a.choice((base, clair, sombre)), (x, y), r)
        bruit(s, a, [eclat, (120, 40, 40)], 0.03)
    elif style == "racines":
        s.fill(base)
        for _ in range(7):
            x = a.randrange(32)
            for y in range(32):
                x = max(0, min(31, x + a.choice((-1, 0, 0, 1))))
                s.set_at((x, y), clair)
                if x + 1 < 32:
                    s.set_at((x + 1, y), sombre)
        bruit(s, a, [eclat, (60, 90, 40)], 0.04)
    elif style == "blocsGlace":
        for x0, y0, w, h in ((0, 0, 20, 14), (20, 0, 12, 14), (0, 14, 12, 18), (12, 14, 20, 18)):
            pygame.draw.rect(s, melanger(base, clair, a.uniform(0, 0.5)), (x0 + 1, y0 + 1, w - 1, h - 1))
            pygame.draw.line(s, eclat, (x0 + 2, y0 + 2), (x0 + w - 3, y0 + 2))
            pygame.draw.line(s, eclat, (x0 + 2, y0 + h - 3), (x0 + 6, y0 + 3))
    elif style == "basalte":
        for x in range(0, 32, 8):
            for y in range(0, 32, 8):
                hex_ = [(x + 4, y), (x + 8, y + 2), (x + 8, y + 6), (x + 4, y + 8), (x, y + 6), (x, y + 2)]
                pygame.draw.polygon(s, melanger(base, clair, a.uniform(0, 0.4)), hex_)
                pygame.draw.polygon(s, sombre, hex_, 1)
        for _ in range(4):  # veines de lave
            x, y = a.randrange(32), a.randrange(32)
            s.set_at((x, y), eclat)
            s.set_at((min(31, x + 1), y), (230, 110, 40))
    elif style == "etais":
        s.fill(base)
        bruit(s, a, [clair, sombre], 0.25)
        pygame.draw.rect(s, (110, 76, 44), (2, 0, 6, 32))  # poutres de bois
        pygame.draw.rect(s, (110, 76, 44), (24, 0, 6, 32))
        pygame.draw.rect(s, (130, 92, 54), (0, 3, 32, 5))
        for x in (3, 25):
            pygame.draw.line(s, (80, 54, 30), (x + 2, 0), (x + 2, 31))
        pygame.draw.circle(s, (60, 60, 64), (5, 5), 1)
        pygame.draw.circle(s, (60, 60, 64), (27, 5), 1)
    elif style == "metal":
        s.fill(base)
        for x0, y0 in ((0, 0), (16, 0), (0, 16), (16, 16)):
            pygame.draw.rect(s, melanger(base, clair, 0.3), (x0 + 1, y0 + 1, 14, 14))
            pygame.draw.line(s, eclat, (x0 + 1, y0 + 1), (x0 + 14, y0 + 1))
            pygame.draw.line(s, sombre, (x0 + 1, y0 + 14), (x0 + 14, y0 + 14))
            for rx, ry in ((3, 3), (12, 3), (3, 12), (12, 12)):
                s.set_at((x0 + rx, y0 + ry), sombre)
        pygame.draw.line(s, (90, 200, 230), (4, 24), (12, 24))  # petit voyant lumineux
    else:  # roche
        s.fill(base)
        for _ in range(9):
            x, y, r = a.randrange(32), a.randrange(32), a.randint(3, 7)
            pygame.draw.circle(s, melanger(base, a.choice((clair, sombre)), a.uniform(0.2, 0.6)), (x, y), r)
            pygame.draw.circle(s, clair, (x - r // 3, y - r // 3), max(1, r // 3))
        bruit(s, a, [sombre, eclat], 0.05)
    return s


def tuiles():
    for nom, (styleSol, paletteSol, styleMur, paletteMur) in STYLES.items():
        graine = sum(map(ord, nom))
        sauver(sol(styleSol, paletteSol, graine), "maze", f"{nom}_sol.png")
        sauver(mur(styleMur, paletteMur, graine + 1), "maze", f"{nom}_mur1.png")
        sauver(mur(styleMur, paletteMur, graine + 2), "maze", f"{nom}_mur2.png")
    # Les noms d'origine pointent vers le style du labyrinthe
    styleSol, paletteSol, styleMur, paletteMur = STYLES["labyrinthe"]
    sauver(sol(styleSol, paletteSol, 1), "maze", "floor.png")
    sauver(mur(styleMur, paletteMur, 2), "maze", "brown-wall.png")
    sauver(mur(styleMur, nuancer_palette(paletteMur, 0.85), 3), "maze", "grey-wall.png")


def nuancer_palette(palette, facteur):
    return [nuancer(c, facteur) for c in palette]
# endregion


# region Personnages et monstres
PEAU, CAPE, CAPE_OMBRE, CUIR, METAL, LUEUR = (236, 200, 170), (226, 222, 210), (170, 164, 150), (120, 86, 60), (190, 190, 200), (255, 214, 120)


def joueur(vue, pas):
    """Un explorateur encapuchonné, lanterne à la main (couleurs claires : la classe le teinte)"""
    s = surface(40, 40)
    jambe = {0: (0, 0), 1: (-2, 2), 2: (2, -2)}[pas]
    if vue == "face":
        # jambes
        pygame.draw.rect(s, CUIR, (15, 30 + min(0, jambe[0]), 4, 8 - abs(jambe[0])))
        pygame.draw.rect(s, CUIR, (21, 30 + min(0, jambe[1]), 4, 8 - abs(jambe[1])))
        # cape
        pygame.draw.polygon(s, CAPE, [(12, 14), (28, 14), (31, 31), (9, 31)])
        pygame.draw.polygon(s, CAPE_OMBRE, [(12, 14), (16, 14), (13, 31), (9, 31)])
        pygame.draw.line(s, CUIR, (12, 24), (28, 24), 2)  # ceinture
        # capuche et visage
        pygame.draw.circle(s, CAPE, (20, 10), 8)
        pygame.draw.circle(s, CAPE_OMBRE, (20, 11), 6)
        pygame.draw.rect(s, PEAU, (16, 9, 8, 6))
        s.set_at((18, 11), (30, 24, 30))
        s.set_at((22, 11), (30, 24, 30))
        # lanterne
        pygame.draw.line(s, METAL, (29, 20), (31, 25))
        pygame.draw.rect(s, METAL, (29, 25, 5, 6))
        pygame.draw.rect(s, LUEUR, (30, 26, 3, 4))
    else:
        pygame.draw.rect(s, CUIR, (17 + jambe[0], 30, 4, 8))
        pygame.draw.rect(s, nuancer(CUIR, 0.8), (19 + jambe[1], 30, 4, 8))
        pygame.draw.polygon(s, CAPE, [(13, 14), (25, 14), (27, 31), (10, 31)])
        pygame.draw.polygon(s, CAPE_OMBRE, [(10, 20), (14, 14), (13, 31), (9, 31)])
        pygame.draw.line(s, CUIR, (13, 24), (25, 24), 2)
        pygame.draw.circle(s, CAPE, (19, 10), 8)
        pygame.draw.rect(s, PEAU, (21, 8, 5, 6))
        s.set_at((24, 10), (30, 24, 30))
        pygame.draw.line(s, METAL, (26, 19), (30, 22))
        pygame.draw.rect(s, METAL, (29, 22, 5, 6))
        pygame.draw.rect(s, LUEUR, (30, 23, 3, 4))
    return contour(s)


def fantome(image):
    s = surface(40, 42)
    voile, ombre = (200, 220, 235, 220), (140, 160, 190, 200)
    pygame.draw.circle(s, voile, (20, 14), 12)
    pygame.draw.rect(s, voile, (8, 14, 24, 16))
    for k in range(5):
        # la traîne ondule d'une image à l'autre
        x = 8 + k * 5
        bout = 34 + int(4 * math.sin(k * 1.4 + image * 2.1))
        pygame.draw.polygon(s, voile, [(x, 28), (x + 5, 28), (x + 2, bout)])
    pygame.draw.circle(s, ombre, (14, 20), 4)
    pygame.draw.ellipse(s, (20, 10, 30), (13, 10, 5, 7))
    pygame.draw.ellipse(s, (20, 10, 30), (22, 10, 5, 7))
    pygame.draw.ellipse(s, (20, 10, 30), (17, 19, 6, 5 + image))  # bouche qui s'ouvre
    return contour(s, (30, 40, 60))


def monstreVert(image):
    s = surface(40, 40)
    peau, sombre, clair = (96, 168, 70), (56, 112, 44), (150, 210, 110)
    ecrase = (0, 2, -1)[image]
    pygame.draw.ellipse(s, peau, (8, 8 + ecrase, 24, 26 - ecrase))
    pygame.draw.ellipse(s, sombre, (8, 22, 24, 12))
    pygame.draw.circle(s, clair, (16, 14 + ecrase), 3)
    # bras et griffes
    for x, sens in ((7, -1), (33, 1)):
        pygame.draw.line(s, peau, (x, 20), (x + 3 * sens, 28 - image), 3)
        for k in range(3):
            s.set_at((x + 3 * sens + k - 1, 30 - image), (230, 230, 200))
    # bouche pleine de dents
    pygame.draw.rect(s, (40, 16, 20), (14, 22 + ecrase, 12, 5))
    for k in range(4):
        pygame.draw.polygon(s, (240, 236, 210), [(14 + k * 3, 22 + ecrase), (16 + k * 3, 22 + ecrase), (15 + k * 3, 25 + ecrase)])
    pygame.draw.circle(s, (250, 240, 120), (16, 15 + ecrase), 2)
    pygame.draw.circle(s, (250, 240, 120), (24, 15 + ecrase), 2)
    pygame.draw.rect(s, sombre, (13, 33, 5, 4))
    pygame.draw.rect(s, sombre, (22, 33, 5, 4))
    return contour(s, (20, 36, 16))


def tombe():
    s = surface(36, 39)
    pygame.draw.ellipse(s, (40, 50, 30), (2, 30, 32, 8))
    pygame.draw.rect(s, (130, 130, 138), (8, 10, 20, 24), border_top_left_radius=9, border_top_right_radius=9)
    pygame.draw.rect(s, (104, 104, 112), (8, 10, 6, 24), border_top_left_radius=9)
    pygame.draw.line(s, (70, 70, 78), (18, 14), (18, 26), 2)
    pygame.draw.line(s, (70, 70, 78), (14, 18), (22, 18), 2)
    bruit(s, random.Random(4), [(90, 120, 70)], 0.02, pygame.Rect(8, 26, 20, 8))
    return contour(s)


def silhouetteEnnemi():
    s = surface(32, 25)
    pygame.draw.ellipse(s, (60, 40, 70), (4, 4, 24, 18))
    pygame.draw.circle(s, (255, 90, 80), (12, 11), 2)
    pygame.draw.circle(s, (255, 90, 80), (20, 11), 2)
    return contour(s)
# endregion


# region Objets
def bandage():
    s = surface(32, 32)
    pygame.draw.circle(s, (236, 230, 216), (16, 17), 10)
    pygame.draw.circle(s, (210, 200, 184), (16, 17), 10, 2)
    pygame.draw.circle(s, (190, 180, 164), (16, 17), 4)
    pygame.draw.rect(s, (236, 230, 216), (20, 22, 9, 5))
    pygame.draw.rect(s, (200, 40, 40), (13, 9, 6, 2))
    pygame.draw.rect(s, (200, 40, 40), (15, 7, 2, 6))
    return agrandir(contour(s), 2)


def pile():
    s = surface(32, 32)
    pygame.draw.rect(s, (60, 70, 90), (8, 10, 16, 14), border_radius=2)
    pygame.draw.rect(s, (230, 190, 60), (8, 10, 6, 14), border_radius=2)
    pygame.draw.rect(s, (180, 180, 190), (24, 14, 3, 6))
    pygame.draw.polygon(s, (255, 230, 90), [(17, 12), (14, 18), (17, 18), (15, 23), (21, 15), (18, 15), (20, 12)])
    return agrandir(contour(s), 2)


def munitions():
    s = surface(32, 32)
    pygame.draw.rect(s, (96, 76, 40), (6, 14, 20, 12))
    pygame.draw.rect(s, (120, 96, 52), (6, 14, 20, 3))
    for k in range(4):
        x = 8 + k * 5
        pygame.draw.rect(s, (200, 150, 60), (x, 7, 3, 8))
        pygame.draw.rect(s, (220, 200, 160), (x, 5, 3, 3))
    pygame.draw.rect(s, (60, 50, 26), (12, 19, 8, 3))
    return agrandir(contour(s), 2)


def balle():
    s = surface(14, 7)
    pygame.draw.ellipse(s, (255, 200, 90), (2, 1, 11, 5))
    pygame.draw.ellipse(s, (255, 250, 210), (7, 2, 5, 3))
    pygame.draw.line(s, (255, 140, 50), (0, 3), (3, 3))
    return s
# endregion


# region Interface : boutons, barre de vie, fond du menu
def police(taille):
    return pygame.font.SysFont("dejavusans,arial", taille, bold=True)


def plaque(largeur, hauteur, texte, couleur=(118, 82, 52), echelle=4, tailleTexte=None):
    """Une plaque de bois cerclée de fer, texte gravé, dessinée en basse résolution puis agrandie (pixels nets)"""
    l, h = largeur // echelle, hauteur // echelle
    s = surface(l, h)
    a = random.Random(sum(map(ord, texte or "x")))
    rayon = max(2, h // 5)
    pygame.draw.rect(s, nuancer(couleur, 0.55), (0, 0, l, h), border_radius=rayon)
    pygame.draw.rect(s, couleur, (2, 2, l - 4, h - 4), border_radius=rayon)
    for y in range(4, h - 4, 4):  # veines du bois
        pygame.draw.line(s, nuancer(couleur, 0.85 + a.uniform(-0.05, 0.05)), (4, y), (l - 5, y + a.choice((-1, 0, 1))))
    pygame.draw.line(s, nuancer(couleur, 1.3), (rayon, 3), (l - rayon, 3))
    pygame.draw.rect(s, (60, 58, 64), (0, 0, l, h), 1, border_radius=rayon)
    for cx, cy in ((4, 4), (l - 5, 4), (4, h - 5), (l - 5, h - 5)):  # rivets
        pygame.draw.circle(s, (150, 150, 160), (cx, cy), 1)
    if texte:
        image = police(tailleTexte or max(8, int(h * 0.48))).render(texte, False, (250, 232, 196))
        ombre = police(tailleTexte or max(8, int(h * 0.48))).render(texte, False, (40, 24, 14))
        if image.get_width() > l - 8:
            facteur = (l - 8) / image.get_width()
            image = pygame.transform.scale(image, (int(image.get_width() * facteur), int(image.get_height() * facteur)))
            ombre = pygame.transform.scale(ombre, image.get_size())
        centre = (l // 2, h // 2)
        s.blit(ombre, ombre.get_rect(center=(centre[0] + 1, centre[1] + 1)))
        s.blit(image, image.get_rect(center=centre))
    return pygame.transform.scale(s, (l * echelle, h * echelle))


def bouton(texte, largeur, hauteur, couleur=(118, 82, 52)):
    return plaque(largeur, hauteur, texte, couleur)


def symbole(signe):
    s = plaque(188, 188, None, (92, 70, 50))
    epaisseur = 22
    pygame.draw.rect(s, (250, 232, 196), (44, 94 - epaisseur // 2, 100, epaisseur))
    if signe == "+":
        pygame.draw.rect(s, (250, 232, 196), (94 - epaisseur // 2, 44, epaisseur, 100))
    return s


def banniere(texte, couleur):
    return plaque(780, 272, texte, couleur, echelle=4)


def barreVie():
    l, h = 260, 68
    s = surface(l, h)
    pygame.draw.rect(s, (54, 40, 30), (0, 0, l, h), border_radius=10)
    pygame.draw.rect(s, (120, 90, 60), (2, 2, l - 4, h - 4), border_radius=9)
    pygame.draw.rect(s, (160, 124, 84), (4, 4, l - 8, 4), border_radius=3)
    # intérieur évidé : cette couleur est rendue transparente par le jeu
    pygame.draw.rect(s, COULEUR_TRANSPARENTE_BARRE, (7, 9, l - 14, h - 18), border_radius=4)
    for x in (4, l - 6):
        for y in (4, h - 6):
            pygame.draw.circle(s, (190, 190, 200), (x + 1, y + 1), 2)
    pygame.draw.polygon(s, (200, 40, 50), [(l - 30, 2), (l - 22, 2), (l - 26, 8)])  # petit coeur stylisé
    return s


def fondMenu():
    """Nuit de pleine lune : l'entrée en ruine du labyrinthe, une lanterne posée devant, des arbres morts"""
    l, h = 200, 109
    s = surface(l, h)
    a = random.Random(11)
    for y in range(h):
        s.fill(melanger((8, 10, 24), (40, 46, 74), y / h), (0, y, l, 1))
    for _ in range(70):
        s.set_at((a.randrange(l), a.randrange(h // 2)), (200, 200, 230))
    pygame.draw.circle(s, (230, 230, 210), (150, 24), 11)
    pygame.draw.circle(s, (200, 200, 186), (146, 22), 3)
    # collines et arbres morts
    pygame.draw.polygon(s, (18, 20, 34), [(0, 80), (40, 66), (90, 74), (140, 62), (200, 72), (200, 109), (0, 109)])
    for x in (12, 34, 168, 186):
        pygame.draw.line(s, (12, 12, 20), (x, 80), (x, 50), 2)
        for k in range(3):
            y = 54 + k * 7
            pygame.draw.line(s, (12, 12, 20), (x, y), (x + a.choice((-7, 7)), y - 6))
    # la porte du labyrinthe
    pygame.draw.rect(s, (46, 44, 56), (70, 44, 60, 50))
    for y in range(44, 94, 5):
        for x in range(70 + (y // 5 % 2) * 4, 130, 8):
            pygame.draw.rect(s, (58, 56, 70), (x, y, 7, 4))
    pygame.draw.rect(s, (6, 6, 10), (88, 60, 24, 34), border_top_left_radius=12, border_top_right_radius=12)
    pygame.draw.polygon(s, (36, 34, 44), [(66, 44), (100, 30), (134, 44)])
    # lanterne et sa lueur
    for r in range(18, 0, -3):
        halo = surface(2 * r, 2 * r)
        pygame.draw.circle(halo, (255, 190, 90, 16), (r, r), r)
        s.blit(halo, (100 - r, 96 - r))
    pygame.draw.rect(s, (80, 80, 90), (97, 91, 6, 8))
    pygame.draw.rect(s, (255, 220, 140), (98, 92, 4, 5))
    pygame.draw.polygon(s, (10, 10, 14), [(0, 98), (200, 98), (200, 109), (0, 109)])
    return s
# endregion


def generer() -> list[str]:
    pygame.init()
    pygame.display.set_mode((1, 1))
    tuiles()
    vues = {"persodevant": ("face", 0), "persodevantavance1": ("face", 1), "persodevantavance2": ("face", 2),
            "persodroite": ("profil", 0), "persodroiteavance1": ("profil", 1), "persodroiteavance2": ("profil", 2)}
    for nom, (vue, pas) in vues.items():
        sauver(joueur(vue, pas), "Playercharacter", f"{nom}.png")
    for k in range(3):
        sauver(fantome(k), "monsters", "fantome", f"monstre f {k + 1}.png")
        sauver(monstreVert(k), "monsters", "monstre vert", f"monstre vert {k + 1}.png")
    sauver(silhouetteEnnemi(), "character", "test_img.png")
    sauver(tombe(), "character", "test_img_mort.png")
    sauver(bandage(), "items", "bandage_game_sprite.png")
    sauver(pile(), "items", "torche_game_sprite.png")
    sauver(munitions(), "items", "munition_game_sprite.png")
    sauver(balle(), "bulette.png")
    sauver(barreVie(), "Barre_de_vie", "Barre_de_vie_creuse.png")
    sauver(fondMenu(), "Bouton", "foret_pixel.png")
    for fichier, texte in (("JOUER_1", "JOUER"), ("QUITTER_1", "QUITTER"), ("PARAMETRE_1", "PARAMÈTRES"), ("GAMEPLAY_2", "GAMEPLAY")):
        sauver(bouton(texte, 260, 72), "Bouton", f"{fichier}.png")
    for fichier, texte in (("AUDIO_2", "AUDIO"), ("COMMANDE_2", "COMMANDES"), ("REJOUER", "REJOUER"), ("MENU", "MENU")):
        sauver(bouton(texte, 520, 140), "Bouton", f"{fichier}.png")
    sauver(bouton("RETOUR", 544, 180, (90, 70, 56)), "Bouton", "retour.png")
    sauver(symbole("+"), "Bouton", "PLUS_petit.png")
    sauver(symbole("-"), "Bouton", "MOINS_petit.png")
    sauver(banniere("VICTOIRE", (70, 120, 60)), "Bouton", "VICTOIRE.png")
    sauver(banniere("DÉFAITE", (130, 40, 40)), "Bouton", "DEFAITE.png")
    return sorted(os.path.relpath(os.path.join(d, f), RACINE) for d, _, fs in os.walk(RACINE) for f in fs)


if __name__ == "__main__":
    fichiers = generer()
    print(f"{len(fichiers)} textures générées dans {os.path.normpath(RACINE)}")
