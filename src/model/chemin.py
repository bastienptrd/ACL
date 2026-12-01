from collections import deque

from model.visibilite import estBloquant

VOISINS = ((1, 0), (-1, 0), (0, 1), (0, -1))


def champDistances(grille: list[list[int]], depart: tuple[int, int]) -> list[list[int]]:
    """
    Distance (en cases) de chaque case au départ en marchant dans le labyrinthe (parcours en largeur).
    -1 pour les murs et les cases inaccessibles. Tous les monstres qui vont vers le même point
    partagent ce champ : il suffit de descendre la pente pour suivre le plus court chemin.
    """
    tailleX, tailleY = len(grille), len(grille[0])
    distances = [[-1] * tailleY for _ in range(tailleX)]
    departX, departY = depart
    if not (0 <= departX < tailleX and 0 <= departY < tailleY) or estBloquant(grille[departX][departY]):
        return distances
    distances[departX][departY] = 0
    file = deque([depart])
    while file:
        x, y = file.popleft()
        for dx, dy in VOISINS:
            nx, ny = x + dx, y + dy
            if 0 <= nx < tailleX and 0 <= ny < tailleY and distances[nx][ny] < 0 and not estBloquant(grille[nx][ny]):
                distances[nx][ny] = distances[x][y] + 1
                file.append((nx, ny))
    return distances


def distanceDepuis(champ: list[list[int]], case: tuple[int, int]) -> int:
    x, y = case
    if 0 <= x < len(champ) and 0 <= y < len(champ[0]):
        return champ[x][y]
    return -1


def prochaineCase(champ: list[list[int]], case: tuple[int, int], fuir: bool = False) -> tuple[int, int] | None:
    """
    Case voisine qui rapproche du départ du champ (ou qui en éloigne si fuir).
    :return: None si on est déjà arrivé, bloqué ou hors du champ
    """
    actuelle = distanceDepuis(champ, case)
    if actuelle < 0:
        return None
    meilleure, meilleureDistance = None, actuelle
    for dx, dy in VOISINS:
        voisine = (case[0] + dx, case[1] + dy)
        distance = distanceDepuis(champ, voisine)
        if distance < 0:
            continue
        if (not fuir and distance < meilleureDistance) or (fuir and distance > meilleureDistance):
            meilleure, meilleureDistance = voisine, distance
    return meilleure


class CartesDistances:
    """Champs de distances mis en cache par case de départ (le labyrinthe ne change pas pendant la partie)"""

    def __init__(self, grille: list[list[int]]) -> None:
        self.__grille = grille
        self.__cache: dict[tuple[int, int], list[list[int]]] = {}

    def depuis(self, case: tuple[int, int]) -> list[list[int]]:
        case = (int(case[0]), int(case[1]))
        if case not in self.__cache:
            self.__cache[case] = champDistances(self.__grille, case)
        return self.__cache[case]
