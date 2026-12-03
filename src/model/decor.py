import random

import config
from model.visibilite import estBloquant

VOISINS = [(0, -1), (1, 0), (0, 1), (-1, 0)]  # haut, droite, bas, gauche


def casesSol(grille) -> list[tuple[int, int]]:
    return [(x, y) for x in range(len(grille)) for y in range(len(grille[0])) if not estBloquant(grille[x][y])]


def nombreMursVoisins(grille, x, y) -> int:
    return sum(1 for dx, dy in VOISINS
               if not (0 <= x + dx < len(grille) and 0 <= y + dy < len(grille[0])) or estBloquant(grille[x + dx][y + dy]))


def genererDecor(grille, graine: int, difficulte: int, nombreTorches: int = None) -> dict:
    """
    Place le décor lumineux et les salissures, toujours pareil pour une même graine.
    :return: {"torches": [(caseMur, positionLumiere)], "champignons": [position], "taches": [(case, type, variante)]}
    """
    aleatoire = random.Random(graine * 7919 + 17)
    sol = casesSol(grille)
    debutX, debutY = next(((x, y) for x, y in sol if grille[x][y] == config.caseDebut), (1, 1))

    # Torches : sur un mur, face à un couloir, assez loin les unes des autres
    emplacements = []
    for x, y in sol:
        for dx, dy in VOISINS:
            murX, murY = x + dx, y + dy
            if 0 < murX < len(grille) - 1 and 0 < murY < len(grille[0]) - 1 and estBloquant(grille[murX][murY]):
                emplacements.append(((murX, murY), (x, y), (dx, dy)))
    aleatoire.shuffle(emplacements)
    torches = []
    for mur, case, (dx, dy) in emplacements:
        if len(torches) >= (config.nombreTorchesDifficulte[difficulte] if nombreTorches is None else nombreTorches):
            break
        if any(abs(case[0] - autre[0]) + abs(case[1] - autre[1]) < 4 for _, autre, _ in torches):
            continue
        if abs(case[0] - debutX) + abs(case[1] - debutY) < 3:
            continue  # pas de torche au départ : on commence dans le noir
        torches.append((mur, case, (dx, dy)))
    torchesFinales = []
    for (murX, murY), _, (dx, dy) in torches:
        # La flamme est sur le bord du mur, la lumière part juste devant
        flamme = (murX + 0.5 - dx * 0.42, murY + 0.5 - dy * 0.42)
        lumiere = (murX + 0.5 - dx * 0.62, murY + 0.5 - dy * 0.62)
        torchesFinales.append({"mur": (murX, murY), "flamme": flamme, "lumiere": lumiere, "phase": aleatoire.random() * 10})

    # Champignons lumineux : au fond des culs-de-sac en priorité
    culsDeSac = [case for case in sol if nombreMursVoisins(grille, *case) == 3 and grille[case[0]][case[1]] == config.caseVide]
    autres = [case for case in sol if case not in culsDeSac and grille[case[0]][case[1]] == config.caseVide]
    aleatoire.shuffle(culsDeSac)
    aleatoire.shuffle(autres)
    champignons = []
    for x, y in (culsDeSac + autres)[:config.nombreChampignonsDifficulte[difficulte]]:
        champignons.append({"position": (x + aleatoire.uniform(0.25, 0.75), y + aleatoire.uniform(0.25, 0.75)),
                            "graine": aleatoire.randrange(1 << 30)})

    # Taches au sol (fissures, sang séché, mousse)
    taches = []
    for x, y in aleatoire.sample(sol, min(len(sol), config.nombreTachesDifficulte[difficulte])):
        taches.append({"case": (x, y), "type": aleatoire.choice(["fissure", "sang", "mousse", "fissure"]),
                       "graine": aleatoire.randrange(1 << 30)})

    return {"torches": torchesFinales, "champignons": champignons, "taches": taches}
