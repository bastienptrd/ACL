"""
Générateurs des cartes des parties libres. Chacune produit une grille (grille[x][y]) entourée de murs,
une case de départ, une case de sortie, et ce dont sa mécanique a besoin (téléporteurs, tombes...).
"""
import math
import random
from collections import deque

import config

MUR, VIDE, OBSTACLE = config.caseMur, config.caseVide, config.caseObstacle


def estMarchable(valeur: int) -> bool:
    return valeur not in (config.caseMur, config.caseObstacle)


def __grillePleine(tailleX: int, tailleY: int, valeur: int = MUR) -> list[list[int]]:
    return [[valeur] * tailleY for _ in range(tailleX)]


def __bordures(grille) -> None:
    tailleX, tailleY = len(grille), len(grille[0])
    for x in range(tailleX):
        grille[x][0] = grille[x][tailleY - 1] = MUR
    for y in range(tailleY):
        grille[0][y] = grille[tailleX - 1][y] = MUR


def __distances(grille, depart) -> dict:
    distances = {depart: 0}
    file = deque([depart])
    while file:
        x, y = file.popleft()
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            voisin = (x + dx, y + dy)
            if voisin not in distances and 0 <= voisin[0] < len(grille) and 0 <= voisin[1] < len(grille[0]) \
                    and estMarchable(grille[voisin[0]][voisin[1]]):
                distances[voisin] = distances[(x, y)] + 1
                file.append(voisin)
    return distances


def __garderPlusGrandeZone(grille) -> None:
    """Bouche tout ce qui n'est pas relié à la plus grande zone : tout reste accessible"""
    vues, meilleure = set(), set()
    for x in range(len(grille)):
        for y in range(len(grille[0])):
            if (x, y) in vues or not estMarchable(grille[x][y]):
                continue
            zone = set(__distances(grille, (x, y)))
            vues |= zone
            if len(zone) > len(meilleure):
                meilleure = zone
    for x in range(len(grille)):
        for y in range(len(grille[0])):
            if estMarchable(grille[x][y]) and (x, y) not in meilleure:
                grille[x][y] = MUR


def __extremites(grille, aleatoire) -> tuple[tuple[int, int], tuple[int, int]]:
    """Départ et sortie aussi éloignés que possible (en distance de marche), sur du sol normal"""
    libres = [(x, y) for x in range(len(grille)) for y in range(len(grille[0])) if grille[x][y] == VIDE]
    depart = aleatoire.choice(libres)
    distances = __distances(grille, depart)
    a = max((c for c in distances if grille[c[0]][c[1]] == VIDE), key=distances.get)
    distances = __distances(grille, a)
    b = max((c for c in distances if grille[c[0]][c[1]] == VIDE), key=distances.get)
    return a, b


def __tache(grille, aleatoire, valeur, centre, rayon) -> None:
    """Pose une tache irrégulière d'un type de sol (glace, boue, lave...)"""
    cx, cy = centre
    for x in range(int(cx - rayon - 1), int(cx + rayon + 2)):
        for y in range(int(cy - rayon - 1), int(cy + rayon + 2)):
            if 0 < x < len(grille) - 1 and 0 < y < len(grille[0]) - 1 and grille[x][y] == VIDE:
                if math.hypot(x - cx, y - cy) <= rayon * aleatoire.uniform(0.7, 1.15):
                    grille[x][y] = valeur


# region Générateurs
def __caverne(tailleX, tailleY, aleatoire, remplissage=0.45, passes=5):
    """Automate cellulaire : des cavernes aux formes naturelles"""
    grille = [[MUR if aleatoire.random() < remplissage else VIDE for _ in range(tailleY)] for _ in range(tailleX)]
    __bordures(grille)
    for _ in range(passes):
        nouvelle = __grillePleine(tailleX, tailleY)
        for x in range(1, tailleX - 1):
            for y in range(1, tailleY - 1):
                murs = sum(grille[x + dx][y + dy] == MUR for dx in (-1, 0, 1) for dy in (-1, 0, 1) if dx or dy)
                nouvelle[x][y] = MUR if murs >= 5 else VIDE
        grille = nouvelle
    __bordures(grille)
    __garderPlusGrandeZone(grille)
    return grille


def __grotte(tailleX, tailleY, aleatoire, extras):
    return __caverne(tailleX, tailleY, aleatoire)


def __foret(tailleX, tailleY, aleatoire, extras):
    grille = __grillePleine(tailleX, tailleY, VIDE)
    __bordures(grille)
    for _ in range(int(tailleX * tailleY * 0.05)):
        # Bosquets : un arbre, parfois entouré d'autres
        x, y = aleatoire.randrange(2, tailleX - 2), aleatoire.randrange(2, tailleY - 2)
        grille[x][y] = OBSTACLE
        for _ in range(aleatoire.randint(0, 3)):
            nx, ny = x + aleatoire.choice((-1, 0, 1)), y + aleatoire.choice((-1, 0, 1))
            if 0 < nx < tailleX - 1 and 0 < ny < tailleY - 1:
                grille[nx][ny] = OBSTACLE
    __garderPlusGrandeZone(grille)
    return grille


def __glacier(tailleX, tailleY, aleatoire, extras):
    grille = __caverne(tailleX, tailleY, aleatoire, remplissage=0.38, passes=4)
    for _ in range(max(3, tailleX * tailleY // 70)):
        __tache(grille, aleatoire, config.caseGlace, (aleatoire.randrange(tailleX), aleatoire.randrange(tailleY)), aleatoire.uniform(1.5, 3.5))
    return grille


def __volcan(tailleX, tailleY, aleatoire, extras):
    grille = __caverne(tailleX, tailleY, aleatoire, remplissage=0.4, passes=4)
    for _ in range(max(2, tailleX // 9)):
        # Une rivière de lave qui serpente d'un bord à l'autre
        y = aleatoire.uniform(3, tailleY - 3)
        for x in range(1, tailleX - 1):
            y = min(tailleY - 2, max(1, y + aleatoire.uniform(-0.8, 0.8)))
            for dy in (0, 1) if aleatoire.random() < 0.6 else (0,):
                if grille[x][int(y) + dy - 0] == VIDE and aleatoire.random() < 0.92:
                    grille[x][int(y) + dy - 0] = config.caseLave
    return grille


def __marais(tailleX, tailleY, aleatoire, extras):
    grille = __foret(tailleX, tailleY, aleatoire, extras)
    for _ in range(max(4, tailleX * tailleY // 45)):
        __tache(grille, aleatoire, config.caseBoue, (aleatoire.randrange(tailleX), aleatoire.randrange(tailleY)), aleatoire.uniform(1.5, 3.2))
    return grille


def __cimetiere(tailleX, tailleY, aleatoire, extras):
    grille = __grillePleine(tailleX, tailleY, VIDE)
    __bordures(grille)
    tombes = []
    # Rangées de tombes, avec des allées
    for x in range(3, tailleX - 3, 3):
        for y in range(3, tailleY - 3, 2):
            if aleatoire.random() < 0.7:
                grille[x][y] = OBSTACLE
                tombes.append((x, y))
    # Une chapelle en ruine au centre
    cx, cy = tailleX // 2, tailleY // 2
    for x in range(cx - 3, cx + 4):
        for y in (cy - 2, cy + 2):
            if aleatoire.random() < 0.8:
                grille[x][y] = MUR
    __garderPlusGrandeZone(grille)
    extras["tombes"] = [t for t in tombes if grille[t[0]][t[1]] == OBSTACLE]
    return grille


def __ville(tailleX, tailleY, aleatoire, extras):
    grille = __grillePleine(tailleX, tailleY, VIDE)
    __bordures(grille)
    # Îlots d'immeubles séparés par des rues ; chaque immeuble a une ou deux portes
    x = 2
    while x < tailleX - 4:
        largeur = aleatoire.randint(3, 5)
        y = 2
        while y < tailleY - 4:
            hauteur = aleatoire.randint(3, 5)
            x2, y2 = min(x + largeur, tailleX - 2), min(y + hauteur, tailleY - 2)
            if aleatoire.random() < 0.85:
                for i in range(x, x2):
                    for j in range(y, y2):
                        if i in (x, x2 - 1) or j in (y, y2 - 1):
                            grille[i][j] = MUR
                for _ in range(aleatoire.randint(1, 2)):
                    if aleatoire.random() < 0.5:
                        grille[aleatoire.randrange(x + 1, x2 - 1)][aleatoire.choice((y, y2 - 1))] = VIDE
                    else:
                        grille[aleatoire.choice((x, x2 - 1))][aleatoire.randrange(y + 1, y2 - 1)] = VIDE
            y = y2 + 2
        x = x + largeur + 2
    __garderPlusGrandeZone(grille)
    return grille


def __colisee(tailleX, tailleY, aleatoire, extras):
    grille = __grillePleine(tailleX, tailleY)
    cx, cy = (tailleX - 1) / 2, (tailleY - 1) / 2
    rayon = min(cx, cy) - 1
    for x in range(tailleX):
        for y in range(tailleY):
            if math.hypot(x - cx, y - cy) <= rayon:
                grille[x][y] = VIDE
    # Un anneau de piliers
    for k in range(10):
        angle = k * math.tau / 10
        px, py = int(round(cx + math.cos(angle) * rayon * 0.55)), int(round(cy + math.sin(angle) * rayon * 0.55))
        grille[px][py] = OBSTACLE
    __bordures(grille)
    __garderPlusGrandeZone(grille)
    extras["centre"] = (int(cx), int(cy))
    return grille


def __mine(tailleX, tailleY, aleatoire, extras):
    """Galeries creusées au hasard (marche ivre), avec des poches de gaz"""
    grille = __grillePleine(tailleX, tailleY)
    x, y = tailleX // 2, tailleY // 2
    for _ in range(tailleX * tailleY * 2):
        grille[x][y] = VIDE
        if aleatoire.random() < 0.2:
            grille[min(tailleX - 2, x + 1)][y] = VIDE
        dx, dy = aleatoire.choice(((1, 0), (-1, 0), (0, 1), (0, -1)))
        x, y = min(tailleX - 2, max(1, x + dx)), min(tailleY - 2, max(1, y + dy))
    __bordures(grille)
    __garderPlusGrandeZone(grille)
    for _ in range(max(3, tailleX * tailleY // 80)):
        __tache(grille, aleatoire, config.caseGaz, (aleatoire.randrange(tailleX), aleatoire.randrange(tailleY)), aleatoire.uniform(1, 2))
    return grille


def __laboratoire(tailleX, tailleY, aleatoire, extras):
    """Des salles fermées, reliées seulement par des téléporteurs (et un couloir de service)"""
    grille = __grillePleine(tailleX, tailleY)
    salles = []
    colonnes, lignes = 3, 2
    largeur, hauteur = (tailleX - 2) // colonnes, (tailleY - 2) // lignes
    for i in range(colonnes):
        for j in range(lignes):
            x1, y1 = 1 + i * largeur + 1, 1 + j * hauteur + 1
            x2, y2 = x1 + largeur - 2, y1 + hauteur - 2
            for x in range(x1, x2):
                for y in range(y1, y2):
                    grille[x][y] = VIDE
            salles.append(((x1 + x2) // 2, (y1 + y2) // 2, x1, y1, x2, y2))
    # Couloir de service : relie les salles d'une même rangée par une étroite porte
    for i in range(colonnes - 1):
        for j in range(lignes):
            _, cy, _, _, x2, _ = salles[i * lignes + j]
            for x in range(x2 - 1, x2 + 3):
                grille[x][cy] = VIDE
    # Un long couloir de secours relie le haut et le bas par la dernière salle (les téléporteurs sont des raccourcis)
    _, _, x1, _, x2, y2 = salles[(colonnes - 1) * lignes]
    _, _, _, y1Bas, _, _ = salles[(colonnes - 1) * lignes + 1]
    for y in range(y2 - 1, y1Bas + 1):
        grille[x2 - 2][y] = VIDE
    # Téléporteurs : chaque salle du haut est reliée à une salle du bas
    paires = []
    for i in range(colonnes):
        haut, bas = salles[i * lignes], salles[i * lignes + 1]
        a = (haut[2] + 1, haut[3] + 1) if i % 2 == 0 else (haut[4] - 2, haut[3] + 1)
        b = (bas[4] - 2, bas[5] - 2) if i % 2 == 0 else (bas[2] + 1, bas[5] - 2)
        paires.append((a, b))
    for a, b in paires:
        grille[a[0]][a[1]] = config.caseTeleporteur
        grille[b[0]][b[1]] = config.caseTeleporteur
    __bordures(grille)
    extras["teleporteurs"] = paires
    return grille


def __arene(tailleX, tailleY, aleatoire, extras):
    """Symétrique : personne n'a l'avantage du terrain"""
    grille = __grillePleine(tailleX, tailleY, VIDE)
    __bordures(grille)
    for _ in range(tailleX * tailleY // 30):
        x, y = aleatoire.randrange(2, tailleX // 2), aleatoire.randrange(2, tailleY - 2)
        for px, py in ((x, y), (tailleX - 1 - x, y), (x, tailleY - 1 - y), (tailleX - 1 - x, tailleY - 1 - y)):
            grille[px][py] = OBSTACLE
    __garderPlusGrandeZone(grille)
    return grille
# endregion


GENERATEURS = {"grotte": __grotte, "foret": __foret, "glacier": __glacier, "volcan": __volcan, "marais": __marais,
               "cimetiere": __cimetiere, "ville": __ville, "colisee": __colisee, "mine": __mine,
               "laboratoire": __laboratoire, "arene": __arene}


def generer(nom: str, tailleX: int, tailleY: int, graine: int) -> tuple[list[list[int]], tuple, tuple, dict]:
    """
    :return: (grille, case de départ, case de sortie, extras de la carte)
    """
    aleatoire = random.Random(graine)
    extras = {}
    grille = GENERATEURS[nom](tailleX, tailleY, aleatoire, extras)
    if nom == "laboratoire":
        # Départ dans la première salle, sortie dans la dernière : il faudra passer par les téléporteurs
        debut = next((x, y) for x in range(len(grille)) for y in range(len(grille[0])) if grille[x][y] == VIDE)
        fin = next((x, y) for x in reversed(range(len(grille))) for y in reversed(range(len(grille[0]))) if grille[x][y] == VIDE)
    else:
        debut, fin = __extremites(grille, aleatoire)
    grille[debut[0]][debut[1]] = config.caseDebut
    grille[fin[0]][fin[1]] = config.caseFin
    return grille, debut, fin, extras
