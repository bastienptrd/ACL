import math

import config


def estBloquant(case: int) -> bool:
    return case == config.caseMur or case == config.caseObstacle


def lancerRayon(grille: list[list[int]], origine, angle: float, distanceMax: float,
                casesVues: set | None = None) -> tuple[float, bool]:
    """
    Lancer de rayon case par case (DDA) depuis origine (en cases).
    :param casesVues: si donné, reçoit toutes les cases traversées (mur touché compris)
    :return: (distance parcourue, True si un mur a arrêté le rayon)
    """
    origineX, origineY = origine
    directionX, directionY = math.cos(angle), math.sin(angle)
    caseX, caseY = int(origineX), int(origineY)
    if casesVues is not None:
        casesVues.add((caseX, caseY))

    deltaX = abs(1 / directionX) if directionX != 0 else float("inf")
    deltaY = abs(1 / directionY) if directionY != 0 else float("inf")
    pasX = 1 if directionX > 0 else -1
    pasY = 1 if directionY > 0 else -1
    distanceX = ((caseX + 1 - origineX) if directionX > 0 else (origineX - caseX)) * deltaX
    distanceY = ((caseY + 1 - origineY) if directionY > 0 else (origineY - caseY)) * deltaY

    tailleX, tailleY = len(grille), len(grille[0])
    while True:
        if distanceX < distanceY:
            distance = distanceX
            distanceX += deltaX
            caseX += pasX
        else:
            distance = distanceY
            distanceY += deltaY
            caseY += pasY
        if distance >= distanceMax:
            return distanceMax, False
        if not (0 <= caseX < tailleX and 0 <= caseY < tailleY):
            return distance, True
        if casesVues is not None:
            casesVues.add((caseX, caseY))
        if estBloquant(grille[caseX][caseY]):
            return distance, True


def polygoneVisibilite(grille: list[list[int]], origine, angleCentre: float, ouverture: float, nombreRayons: int,
                       distanceMax: float, penetration: float = 0.0, casesVues: set | None = None) -> list[tuple[float, float]]:
    """
    Zone éclairée par une source : les murs arrêtent la lumière (ombres portées).
    :param ouverture: angle total du cône (2π pour une lumière tout autour)
    :param penetration: la lumière mord un peu dans les murs pour éclairer leur bord
    :return: points du polygone (en cases), l'origine en premier pour un cône
    """
    origineX, origineY = origine
    complet = ouverture >= 2 * math.pi - 1e-6
    points = [] if complet else [(origineX, origineY)]
    nombre = max(2, nombreRayons)
    for i in range(nombre if complet else nombre + 1):
        angle = angleCentre - ouverture / 2 + ouverture * i / nombre
        distance, mur = lancerRayon(grille, origine, angle, distanceMax, casesVues)
        if mur:
            distance = min(distanceMax, distance + penetration)
        points.append((origineX + math.cos(angle) * distance, origineY + math.sin(angle) * distance))
    return points


def ecartAngle(angle1: float, angle2: float) -> float:
    """Écart entre deux angles, entre -π et π"""
    return (angle2 - angle1 + math.pi) % (2 * math.pi) - math.pi
