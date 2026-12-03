import math
import random

import pygame

import config
from moteur import evenements
from view.particules import SystemeParticules

# Couleurs des fluides des monstres : ectoplasme lumineux pour le fantôme, bave verte pour le monstre vert
COULEURS_FLUIDES = {"Fantome": ((255, 170, 60), True), "Monstre vert": ((70, 150, 40), False),
                   "Mimique": ((150, 20, 35), False), "Fouisseur": ((110, 80, 50), False),
                   "Feu follet": (config.couleurFeuFollet, True), "Rat": ((110, 20, 20), False),
                   "Goule": ((60, 90, 40), False), "Gardien": ((200, 60, 230), True)}


class Effets:
    """
    Réactions visuelles aux événements du jeu : éclair du tir, douilles, étincelles,
    giclées des monstres, flash blanc sur un monstre touché, poussière dans le faisceau.
    """

    def __init__(self, graine: int = None) -> None:
        self.particules = SystemeParticules(config.maxParticules)
        self.__aleatoire = random.Random(graine)
        self.__flashs = []  # lumières brèves : [x, y, rayon, couleur, tempsRestant, duree]
        self.__flashEnnemis: dict[int, float] = {}
        self.__taches = []  # taches laissées au sol par les monstres morts : (x, y, couleur, rayon)
        self.__aberration = 0.0
        self.__poussiereEnAttente = 0.0
        self.__ondes = []  # ondes de bruit : [x, y, rayonMax, temps]
        self.joueurLocal = None  # seuls ses coups brouillent l'image
        self.__etincellesEnAttente = 0.0

    def abonner(self, bus) -> None:
        bus.abonner(evenements.TIR, self.__surTir)
        bus.abonner(evenements.IMPACT_MUR, self.__surImpact)
        bus.abonner(evenements.ENNEMI_TOUCHE, self.__surEnnemiTouche)
        bus.abonner(evenements.ENNEMI_MORT, self.__surEnnemiMort)
        bus.abonner(evenements.JOUEUR_BLESSE, self.__surJoueurBlesse)
        bus.abonner(evenements.BRUIT, self.__surBruit)
        bus.abonner(evenements.FLASH, self.__surFlash)
        bus.abonner(evenements.CRI, self.__surCri)
        bus.abonner(evenements.SORTIE_OUVERTE, self.__surSortieOuverte)
        bus.abonner(evenements.SIGNAL_MONSTRE, self.__surSignalMonstre)
        bus.abonner(evenements.LAMPE_VOLEE, self.__surLampeVolee)
        bus.abonner(evenements.MUR_EFFONDRE, self.__surMurEffondre)
        bus.abonner(evenements.POUVOIR, self.__surPouvoir)
        bus.abonner(evenements.COUP_POING, self.__surCoupPoing)
        bus.abonner(evenements.ROULADE, self.__surRoulade)
        bus.abonner(evenements.EXPLOSION, self.__surExplosion)
        bus.abonner(evenements.ULTIME, self.__surUltime)
        bus.abonner(evenements.TELEPORTATION, self.__surTeleportation)
        bus.abonner(evenements.ESQUIVE, self.__surEsquive)
        bus.abonner(evenements.COMBAT_MONSTRES, self.__surCombat)
        bus.abonner(evenements.JOUEUR_REANIME, self.__surReanimation)
        bus.abonner(evenements.MONSTRE_CHARME, self.__surCharme)
        bus.abonner(evenements.RUNE_TROUVEE, self.__surMystere)
        bus.abonner(evenements.FRAGMENT_TROUVE, self.__surMystere)

    def reinitialiser(self) -> None:
        self.particules.vider()
        self.__flashs = []
        self.__flashEnnemis = {}
        self.__taches = []
        self.__aberration = 0.0
        self.__ondes = []

    # region Événements
    def __gerbe(self, x, y, nombre, vitesse, vie, taille, couleur, emissive, angle=None, ouverture=math.tau,
                frottement=4.0, gravite=0.0) -> None:
        for _ in range(nombre):
            a = (angle if angle is not None else 0) + self.__aleatoire.uniform(-ouverture / 2, ouverture / 2)
            v = vitesse * self.__aleatoire.uniform(0.35, 1.0)
            self.particules.emettre(x, y, math.cos(a) * v, math.sin(a) * v, vie * self.__aleatoire.uniform(0.6, 1.2),
                                    taille * self.__aleatoire.uniform(0.7, 1.3), couleur, emissive, frottement, gravite)

    def __surTir(self, joueur, direction, arme="revolver", **_) -> None:
        direction = pygame.Vector2(direction)
        if arme == "lanceFlammes":
            bouche = joueur.getPosition() + direction * 0.25
            self.__gerbe(bouche.x, bouche.y, 3, 3.5, 0.3, 0.03, (255, 140, 40), True, math.atan2(direction.y, direction.x), 0.5, 2)
            return
        if arme == "taser":
            bouche = joueur.getPosition() + direction * 0.22
            self.__gerbe(bouche.x, bouche.y, 10, 2.5, 0.2, 0.015, (140, 210, 255), True, math.atan2(direction.y, direction.x), 1.2, 8)
            return
        bouche = joueur.getPosition() + direction * 0.22
        self.__flashs.append([bouche.x, bouche.y, config.rayonFlashTir, config.couleurFlashTir, config.dureeFlashTir, config.dureeFlashTir])
        angle = math.atan2(direction.y, direction.x)
        self.__gerbe(bouche.x, bouche.y, 7, 3.5, 0.12, 0.025, (255, 210, 120), True, angle, 0.7, 10)
        # Douille éjectée sur le côté
        cote = direction.rotate(90 if self.__aleatoire.random() < 0.5 else -90)
        self.particules.emettre(bouche.x, bouche.y, cote.x * 1.6, cote.y * 1.6 - 0.4, 0.9, 0.03, (200, 160, 60),
                                False, 5.0, 2.0)

    def __surImpact(self, position, **_) -> None:
        self.__gerbe(position.x, position.y, 12, 2.8, 0.25, 0.02, (255, 190, 90), True, frottement=6, gravite=1.5)
        self.__flashs.append([position.x, position.y, 0.9, (255, 170, 80), 0.05, 0.05])

    def __surEnnemiTouche(self, ennemi, **_) -> None:
        self.__flashEnnemis[id(ennemi)] = config.dureeFlashEnnemi
        couleur, emissive = COULEURS_FLUIDES.get(ennemi.name, ((150, 150, 150), False))
        position = ennemi.getPosition()
        self.__gerbe(position.x, position.y, 10, 1.8, 0.45, 0.03, couleur, emissive, frottement=5, gravite=1.2)

    def __surEnnemiMort(self, ennemi, **_) -> None:
        couleur, emissive = COULEURS_FLUIDES.get(ennemi.name, ((150, 150, 150), False))
        position = ennemi.getPosition()
        self.__gerbe(position.x, position.y, 45, 2.6, 0.9, 0.035, couleur, emissive, frottement=4, gravite=0.8)
        self.__flashs.append([position.x, position.y, 1.4, couleur if emissive else (120, 200, 90), 0.25, 0.25])
        couleurTache = tuple(c // 3 for c in couleur)
        self.__taches.append((position.x, position.y, couleurTache, self.__aleatoire.uniform(0.18, 0.26)))
        self.__taches = self.__taches[-40:]

    def __surBruit(self, position, rayon, **_) -> None:
        self.__ondes.append([position.x, position.y, min(rayon, 8), 0.0])

    def __surFlash(self, position, **_) -> None:
        self.__flashs.append([position.x, position.y, config.porteeFlash, (230, 240, 255), config.dureeFlashEcran, config.dureeFlashEcran])
        self.__gerbe(position.x, position.y, 40, 5, 0.35, 0.02, (220, 235, 255), True, frottement=6)

    def __surCri(self, ennemi, **_) -> None:
        position = ennemi.getPosition()
        self.__gerbe(position.x, position.y, 30, 3.5, 0.6, 0.03, (255, 60, 40), True, frottement=3)
        self.__ondes.append([position.x, position.y, 8, 0.0])
        self.__ondes.append([position.x, position.y, 5, -0.2])

    def __surSortieOuverte(self, joueur, **_) -> None:
        position = joueur.getPosition()
        self.__gerbe(position.x, position.y, 30, 2.5, 0.8, 0.025, config.couleurCle, True, frottement=3)

    def __surSignalMonstre(self, ennemi, signal, **_) -> None:
        position = ennemi.getPosition()
        if signal == "devoilee":
            # Le déguisement vole en éclats
            self.__gerbe(position.x, position.y, 25, 2.4, 0.6, 0.03, (130, 85, 45), False, frottement=5, gravite=1.5)
            self.__gerbe(position.x, position.y, 10, 1.5, 0.5, 0.025, (150, 20, 35), False, frottement=5, gravite=1.5)
        elif signal in ("emerge", "surgi", "plonge"):
            nombre = {"emerge": 10, "surgi": 45, "plonge": 25}[signal]
            self.__gerbe(position.x, position.y, nombre, 2.8 if signal == "surgi" else 1.4, 0.7, 0.035,
                         config.couleurTerre, False, frottement=4, gravite=2.0)
            if signal == "surgi":
                self.__ondes.append([position.x, position.y, 2.5, 0.0])
                self.__taches.append((position.x, position.y, (30, 22, 15), 0.22))

    def __surLampeVolee(self, joueur, ennemi, **_) -> None:
        # La lumière s'échappe de la lampe vers le feu follet
        depart, arrivee = joueur.getPosition(), ennemi.getPosition()
        ecart = arrivee - depart
        angle = math.atan2(ecart.y, ecart.x)
        self.__gerbe(depart.x, depart.y, 30, 3.0, 0.5, 0.025, (150, 200, 255), True, angle, 0.8, frottement=2)
        self.__flashs.append([arrivee.x, arrivee.y, 2.0, config.couleurFeuFollet, 0.3, 0.3])

    def __surMurEffondre(self, position, **_) -> None:
        self.__gerbe(position.x, position.y, 50, 3.0, 1.0, 0.04, (95, 88, 80), False, frottement=3, gravite=2.5)
        self.__gerbe(position.x, position.y, 25, 1.0, 1.6, 0.06, (60, 56, 52), False, frottement=1.5)
        self.__taches.append((position.x, position.y, (35, 32, 30), 0.3))

    def __surPouvoir(self, joueur, pouvoir, position=None, **_) -> None:
        position = joueur.getPosition()
        couleur = config.classes[joueur.classe]["couleur"]
        if pouvoir == "uppercut":
            self.__ondes.append([position.x, position.y, config.porteeUppercut * 1.4, 0.0])
            self.__gerbe(position.x, position.y, 40, 4, 0.5, 0.03, (255, 200, 150), True, frottement=5)
            self.__flashs.append([position.x, position.y, 2.0, (255, 160, 120), 0.2, 0.2])
        elif pouvoir == "soin":
            self.__gerbe(position.x, position.y, 50, 2.0, 1.0, 0.025, (140, 255, 160), True, -math.pi / 2, 2.5, 2, -0.5)
            self.__flashs.append([position.x, position.y, config.porteeTrousse, (120, 255, 150), 0.5, 0.5])
        elif pouvoir in ("secondSouffle", "instinct", "marque", "disparition"):
            self.__gerbe(position.x, position.y, 25, 2.5, 0.6, 0.02, couleur, True, frottement=3)

    def __surUltime(self, joueur, classe=None, position=None, **_) -> None:
        position = joueur.getPosition() if position is None else position
        couleur = config.classes[joueur.classe]["couleur"]
        self.__gerbe(position.x, position.y, 70, 4.0, 0.9, 0.035, couleur, True, frottement=3)
        self.__ondes.append([position.x, position.y, 3.0, 0.0])
        self.__flashs.append([position.x, position.y, 3.0, couleur, 0.5, 0.5])

    def __surTeleportation(self, joueur=None, depart=None, arrivee=None, **_) -> None:
        for point in (depart, arrivee):
            if point is not None:
                self.__gerbe(point.x, point.y, 24, 2.2, 0.5, 0.025, (140, 210, 255), True, frottement=5)

    def __surExplosion(self, position, rayon=1.0, aspiration=False, **_) -> None:
        if aspiration:
            # Trou noir : des étincelles violettes aspirées vers le centre
            for k in range(40):
                angle = k * math.tau / 40
                depart = position + pygame.Vector2(math.cos(angle), math.sin(angle)) * rayon
                vitesse = (position - depart) * 2.2
                self.particules.emettre(depart.x, depart.y, vitesse.x, vitesse.y, 0.45, 0.03, (190, 120, 255), True, 0.5, 0)
            return
        self.__gerbe(position.x, position.y, int(30 * rayon), 4.5 * rayon, 0.55, 0.05, (255, 170, 60), True, frottement=4)
        self.__gerbe(position.x, position.y, int(18 * rayon), 2.0 * rayon, 1.1, 0.08, (70, 60, 55), False, frottement=2.5)
        self.__aberration = max(self.__aberration, 0.8)

    def __surRoulade(self, joueur, position=None, direction=None, **_) -> None:
        """Nuage de poussière soulevé à l'élan"""
        position = joueur.getPosition() if position is None else position
        angle = math.atan2(-direction.y, -direction.x) if direction is not None else None
        self.__gerbe(position.x, position.y + 0.12, 14, 1.4, 0.5, 0.035, (120, 110, 95), False, angle,
                     math.pi * 0.9 if angle is not None else math.tau, frottement=5)

    def __surEsquive(self, joueur, **_) -> None:
        position = joueur.getPosition()
        self.__gerbe(position.x, position.y, 16, 2.6, 0.35, 0.02, (160, 220, 255), True, frottement=7)

    def __surCoupPoing(self, joueur, position, **_) -> None:
        self.__gerbe(position.x, position.y, 8, 2.0, 0.2, 0.02, (255, 230, 200), True, frottement=8)

    def __surCombat(self, ennemi, cible, **_) -> None:
        position = cible.getPosition()
        self.__gerbe(position.x, position.y, 8, 1.5, 0.4, 0.025, (130, 20, 20), False, frottement=5, gravite=1.5)

    def __surReanimation(self, joueur, **_) -> None:
        position = joueur.getPosition()
        self.__gerbe(position.x, position.y, 35, 2.2, 0.9, 0.025, (140, 255, 160), True, -math.pi / 2, 2.0, 2, -0.6)
        self.__flashs.append([position.x, position.y, 1.6, (140, 255, 160), 0.4, 0.4])

    def __surCharme(self, joueur, ennemi, **_) -> None:
        position = ennemi.getPosition()
        self.__gerbe(position.x, position.y, 25, 1.5, 1.0, 0.03, (255, 100, 190), True, -math.pi / 2, 2.0, 2, -0.4)

    def __surMystere(self, joueur, **_) -> None:
        position = joueur.getPosition()
        self.__gerbe(position.x, position.y, 40, 1.8, 1.2, 0.025, config.couleurFragment, True, frottement=2, gravite=-0.3)
        self.__flashs.append([position.x, position.y, 2.2, config.couleurFragment, 0.6, 0.6])

    def emettreFusees(self, dt: float, objets) -> None:
        """Étincelles qui jaillissent des fusées allumées"""
        fusees = [objet for objet in objets if objet.type == "fusee" and objet.estActif()]
        if not fusees:
            return
        self.__etincellesEnAttente += dt * 30 * len(fusees)
        while self.__etincellesEnAttente >= 1:
            self.__etincellesEnAttente -= 1
            fusee = self.__aleatoire.choice(fusees)
            self.__gerbe(fusee.position.x, fusee.position.y, 1, 1.2, 0.35, 0.018, (255, 170, 110), True,
                         -math.pi / 2, 2.2, frottement=2, gravite=2.5)

    def ondes(self) -> list[tuple]:
        """Ondes de bruit en cours : (x, y, rayon actuel, force entre 0 et 1)"""
        resultat = []
        for x, y, rayonMax, temps in self.__ondes:
            if temps < 0:
                continue
            progression = temps / 0.6
            resultat.append((x, y, rayonMax * progression, 1 - progression))
        return resultat

    def __surJoueurBlesse(self, joueur, **_) -> None:
        position = joueur.getPosition()
        self.__gerbe(position.x, position.y, 14, 1.6, 0.5, 0.025, (140, 10, 10), False, frottement=5, gravite=1.5)
        if self.joueurLocal is None or joueur is self.joueurLocal:
            self.__aberration = config.dureeAberration
    # endregion

    def mettreAJour(self, dt: float) -> None:
        self.particules.mettreAJour(dt)
        for flash in self.__flashs:
            flash[4] -= dt
        self.__flashs = [flash for flash in self.__flashs if flash[4] > 0]
        for cle in list(self.__flashEnnemis):
            self.__flashEnnemis[cle] -= dt
            if self.__flashEnnemis[cle] <= 0:
                del self.__flashEnnemis[cle]
        self.__aberration = max(0.0, self.__aberration - dt)
        for onde in self.__ondes:
            onde[3] += dt
        self.__ondes = [onde for onde in self.__ondes if onde[3] < 0.6]

    def emettrePoussiere(self, dt: float, polygoneLampe: list, intensite: float) -> None:
        """Poussière qui flotte dans le faisceau (visible seulement dans la lumière)"""
        if len(polygoneLampe) < 3 or intensite <= 0.1:
            return
        self.__poussiereEnAttente += dt * config.poussieresParSeconde
        origineX, origineY = polygoneLampe[0]
        while self.__poussiereEnAttente >= 1:
            self.__poussiereEnAttente -= 1
            pointX, pointY = self.__aleatoire.choice(polygoneLampe[1:])
            t = self.__aleatoire.uniform(0.15, 0.95)
            self.particules.emettre(origineX + (pointX - origineX) * t, origineY + (pointY - origineY) * t,
                                    self.__aleatoire.uniform(-0.05, 0.05), self.__aleatoire.uniform(-0.06, 0.02),
                                    self.__aleatoire.uniform(1.5, 3.0), 0.012, (235, 225, 200), False)

    # region Accesseurs pour le rendu
    def lumieres(self) -> list[tuple]:
        """Lumières brèves actives : (x, y, rayon, couleur, intensité)"""
        return [(x, y, rayon, couleur, temps / duree) for x, y, rayon, couleur, temps, duree in self.__flashs]

    def flashEnnemi(self, ennemi) -> float:
        """Entre 0 et 1 : force du flash blanc sur un monstre qui vient d'être touché"""
        return max(0.0, self.__flashEnnemis.get(id(ennemi), 0.0) / config.dureeFlashEnnemi)

    def aberration(self) -> float:
        return self.__aberration / config.dureeAberration if config.dureeAberration > 0 else 0.0

    def recupTaches(self) -> list[tuple]:
        return self.__taches
    # endregion
