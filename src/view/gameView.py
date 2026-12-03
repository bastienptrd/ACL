import math
import os
import random

import pygame

import config
from model.Bullet import Bullet
from model.Character import Character
from model.Ennemi import Ennemi
from model.Entite import Entite
from model.Items import Items, TypeItem
from model.Player import Player
from model.visibilite import estBloquant, polygoneVisibilite
from moteur import evenements
from view.camera import Camera
from view.eclairage import Eclairage, ajouterLueur, desaturer
from view.carte import Carte
from view.hud import Hud
from view.traces import Traces
from view.effets import Effets
from view.postTraitement import PostTraitement
from view.tuiles import BAS, DROITE, GAUCHE, HAUT, Tuiles


# Position et couleur des yeux qui brillent dans le noir, par monstre
YEUX = {
    "Fantome": (config.yeuxFantome, config.couleurYeuxFantome),
    "Monstre vert": (config.yeuxMonstreVert, config.couleurYeuxMonstreVert),
    "Rodeur": (config.yeuxRodeur, config.couleurYeuxRodeur),
    "Hurleur": (config.yeuxHurleur, config.couleurYeuxHurleur),
    "Araignee": (config.yeuxAraignee, config.couleurYeuxAraignee),
    "Mimique": (config.yeuxMimique, config.couleurYeuxMimique),
    "Fouisseur": (config.yeuxFouisseur, config.couleurYeuxFouisseur),
    "Feu follet": ([], (0, 0, 0)),
    "Rat": (config.yeuxRat, config.couleurYeuxRat),
    "Goule": (config.yeuxGoule, config.couleurYeuxGoule),
    "Gardien": (config.yeuxGardien, config.couleurYeuxGardien),
    "Etranger": ([(0.45, 0.3), (0.55, 0.3)], (200, 200, 230)),
}


class GameView:
    def __init__(self, screen: pygame.surface.Surface, grille: list[list[int]], position: pygame.Vector2 = (0, 0),
                 tailleRenduCase: tuple[float, float] = (100, 100)):
        """
        :param screen: fenêtre du jeu
        :param grille: grille généré par le labyrinthe
        :param position: position de la caméra dans le labyrinthe
        :param tailleRenduCase: taille des cases dans l'espace des collisions (les images des entités y sont calibrées)
        """
        self.__screen = screen
        self.__tailleCollisionCase = tailleRenduCase

        # Taille des cases à l'écran (recalculée selon la taille de la fenêtre)
        self.__tailleRenduCase = (config.tailleCaseAffichage, config.tailleCaseAffichage)
        self.__echelleEntites = 1.0

        self.__grille = grille
        self.__masquesSol = []
        self.__decor = {"torches": [], "champignons": [], "taches": []}
        self.__lumieresStatiques = []  # torches et sortie : polygones de visibilité calculés une seule fois
        self.__positionSortie = None

        # Position du rendu (fournie par la caméra)
        self.__position = pygame.Vector2(position)
        self.__camera = Camera(position)

        # Effets d'écran
        self.__tempsFonduRouge = 0.0
        self.__tempsFlashEcran = 0.0
        self.__joueurLocal = None
        self.__message = None
        self.__tempsMessage = 0.0
        self.__tempsSeisme = 0.0
        self.__policeGrande = None
        self.__eclairage = Eclairage()
        self.__effets = Effets()
        self.__postTraitement = PostTraitement()

        # Caches de rendu (vidés quand la fenêtre change de taille)
        self.__cacheImagesEntites: dict = {}
        self.__cacheSurfaces: dict = {}

        self.__images = (pygame.image.load(config.floor_path).convert_alpha(),
                         [pygame.image.load(config.brown_wall_path).convert_alpha(),
                          pygame.image.load(config.grey_wall_path).convert_alpha()])
        self.__tuiles = Tuiles(*self.__images)
        self.__biome = config.chapitres[0]["biome"]
        self.__bulles: dict = {}  # joueur -> [texte, temps restant]
        self.__signaux: list = []  # [joueur, position, genre, texte, temps restant]
        self.traces = Traces()
        self.carte = Carte()
        self.__hud = Hud()
        self.carteVisible = False
        self.__policeChiffres = None
        self.__policeReapparition = None
        self.__chiffres: list = []  # dégâts affichés : [position, texte, couleur, temps restant, taille]
        self.__eclairs: list = []  # arcs électriques : [points, temps restant]
        self.__banniereUltime = None  # [texte, couleur, temps restant]
        self.__policeUltime = None
        self.__eboulements: list = []  # ombres de pierres qui vont tomber : [position, restant, délai]
        self.__souffles: list = []  # explosions : [position, rayon, temps restant, aspiration]
        self.__fragment = None  # page du journal affichée : [texte, temps restant]

        self.__barreOriginale = pygame.image.load(config.barre_vie_images).convert()
        self.__barreOriginale.set_colorkey((63, 72, 204))
        self.__imagesBarreVie = None
        self.__tailleFenetreBarre = None
        self.__police = None

        self.updateTailleFenetre()

    # region Échelle et coordonnées
    def __calculerEchelleAffichage(self) -> None:
        """
        Taille des cases selon la fenêtre, arrondie à un multiple de la taille des textures :
        chaque pixel de texture devient un carré entier de pixels écran (pixel-perfect)
        """
        largeurFenetre, hauteurFenetre = self.__screen.get_size()
        largeurReference, hauteurReference = config.screenSize
        echelle = min(largeurFenetre / largeurReference, hauteurFenetre / hauteurReference)
        pixel = config.taillePixelTexture
        taille = max(pixel, round(config.tailleCaseAffichage * echelle / pixel) * pixel)
        self.__tailleRenduCase = (taille, taille)
        self.__echelleEntites = taille / self.__tailleCollisionCase[0]

    def recupererTailleEcran(self) -> tuple[int, int]:
        return self.__screen.get_size()

    def recupTailleCase(self) -> int:
        return self.__tailleRenduCase[0]

    def changePosition(self, position: pygame.Vector2) -> None:
        self.__position = pygame.Vector2(position)

    def recupererPosition(self) -> pygame.Vector2:
        return pygame.Vector2(self.__position)

    def convertirCoordNumVersEcran(self, coord) -> tuple[int, int]:
        """
        :param coord: Coordonnées d'un point du labyrinthe (en cases)
        :return: Coordonnées correspondantes sur l'écran
        """
        largeur, hauteur = self.__screen.get_size()
        return (math.floor(largeur / 2 + (coord[0] - self.__position[0]) * self.__tailleRenduCase[0]),
                math.floor(hauteur / 2 + (coord[1] - self.__position[1]) * self.__tailleRenduCase[1]))

    def convertirCoordEcranVersNum(self, coord) -> pygame.Vector2:
        largeur, hauteur = self.__screen.get_size()
        return pygame.Vector2((coord[0] - largeur / 2) / self.__tailleRenduCase[0] + self.__position[0],
                              (coord[1] - hauteur / 2) / self.__tailleRenduCase[1] + self.__position[1])

    def __surEcran(self, point, marge: float) -> bool:
        largeur, hauteur = self.__screen.get_size()
        return -marge < point[0] < largeur + marge and -marge < point[1] < hauteur + marge
    # endregion

    # region Monde (grille, décor)
    def changeGrille(self, grille: list[list[int]]) -> None:
        self.__grille = grille
        self.__masquesSol = []
        if not grille:
            return
        tailleX, tailleY = len(grille), len(grille[0])

        def mur(x, y):
            return not (0 <= x < tailleX and 0 <= y < tailleY) or estBloquant(grille[x][y])

        self.__masquesSol = [[(HAUT if mur(x, y - 1) else 0) | (DROITE if mur(x + 1, y) else 0) |
                              (BAS if mur(x, y + 1) else 0) | (GAUCHE if mur(x - 1, y) else 0)
                              for y in range(tailleY)] for x in range(tailleX)]
        self.__positionSortie = next(((x + 0.5, y + 0.5) for x in range(tailleX) for y in range(tailleY)
                                      if grille[x][y] == config.caseFin), None)

    def recupererGrille(self) -> list[list[int]]:
        return self.__grille

    def changerDecor(self, decor: dict) -> None:
        """Décor de la partie : les lumières fixes et leurs ombres sont calculées ici, une seule fois"""
        self.__decor = decor
        self.__effets.reinitialiser()
        self.__calculerLumieresStatiques()

    def actualiserGrille(self) -> None:
        """Des murs ont été abattus : sol, ombres des torches et de la sortie sont recalculés"""
        self.changeGrille(self.__grille)
        self.__calculerLumieresStatiques()

    def __calculerLumieresStatiques(self) -> None:
        decor = self.__decor
        self.__lumieresStatiques = []
        for torche in decor["torches"]:
            polygone = polygoneVisibilite(self.__grille, torche["lumiere"], 0, math.tau, 72,
                                          config.rayonLumiereTorche, config.penetrationLumiereMur)
            self.__lumieresStatiques.append({"type": "torche", "position": torche["lumiere"], "polygone": polygone,
                                             "rayon": config.rayonLumiereTorche, "couleur": tuple(self.__biome["torche"]),
                                             "phase": torche["phase"]})
        if self.__positionSortie is not None:
            polygone = polygoneVisibilite(self.__grille, self.__positionSortie, 0, math.tau, 72,
                                          config.rayonLumiereSortie, config.penetrationLumiereMur)
            self.__lumieresStatiques.append({"type": "sortie", "position": self.__positionSortie, "polygone": polygone,
                                             "rayon": config.rayonLumiereSortie, "couleur": config.couleurSortie,
                                             "phase": 0})

    def recupEffets(self) -> Effets:
        return self.__effets

    def __texturesLieu(self, nom: str | None):
        """Sol et murs propres à un lieu (fichiers <lieu>_sol.png, <lieu>_mur1.png, <lieu>_mur2.png), ou None"""
        if not nom or nom == "labyrinthe":
            return None
        chemins = [os.path.join(config.maze_path, f"{nom}_{suffixe}.png") for suffixe in ("sol", "mur1", "mur2")]
        if not all(os.path.isfile(chemin) for chemin in chemins):
            return None
        images = [pygame.image.load(chemin).convert_alpha() for chemin in chemins]
        return images[0], images[1:]

    def changerBiome(self, biome: dict) -> None:
        """Décor du chapitre : teinte du sol et des murs, lumière ambiante, couleur des torches"""
        if biome == self.__biome and self.__tuiles is not None:
            return
        self.__biome = biome

        def teinter(image, couleur):
            if tuple(couleur) == (255, 255, 255):
                return image
            copie = image.copy()
            copie.fill(couleur, special_flags=pygame.BLEND_RGB_MULT)
            return copie
        sol, murs = self.__images
        propres = self.__texturesLieu(biome.get("textures"))
        if propres is not None:
            # Le lieu a ses propres tuiles (pack de textures) : elles ont déjà leurs couleurs
            sol, murs = propres
            biome = dict(biome, sol=(255, 255, 255), murs=(255, 255, 255))
        self.__tuiles = Tuiles(teinter(sol, biome["sol"]), [teinter(mur, biome["murs"]) for mur in murs])
        self.__tuiles.preparer(self.__tailleRenduCase)
    # endregion

    # region Caméra et effets
    def abonner(self, bus) -> None:
        """Branche les réactions visuelles (secousses, voile rouge, particules) sur les événements du jeu"""
        bus.abonner(evenements.JOUEUR_BLESSE, self.__surJoueurBlesse)
        bus.abonner(evenements.TIR, self.__surTir)
        bus.abonner(evenements.FLASH, self.__surFlash)
        bus.abonner(evenements.CRI, self.__surCri)
        bus.abonner(evenements.MESSAGE, self.__surMessage)
        bus.abonner(evenements.LAMPE_VOLEE, self.__surLampeVolee)
        bus.abonner(evenements.SIGNAL_MONSTRE, self.__surSignalMonstre)
        bus.abonner(evenements.PHENOMENE, self.__surPhenomene)
        bus.abonner(evenements.BULLE, self.__surBulle)
        bus.abonner(evenements.SIGNAL_JOUEUR, self.__surSignalJoueur)
        bus.abonner(evenements.ENNEMI_TOUCHE, lambda **donnees: self.__surCoupMonstre(False, **donnees))
        bus.abonner(evenements.ENNEMI_MORT, lambda **donnees: self.__surCoupMonstre(True, **donnees))
        bus.abonner(evenements.JOUEUR_BLESSE, self.__surSangJoueur)
        bus.abonner(evenements.ESQUIVE, self.__surEsquive)
        bus.abonner(evenements.EXPLOSION, self.__surExplosion)
        bus.abonner(evenements.ULTIME, self.__surUltime)
        bus.abonner(evenements.EBOULEMENT, lambda position=None, delai=1.0, **_: position is not None and self.__eboulements.append([pygame.Vector2(position), delai, delai]))
        bus.abonner(evenements.ARC_ELECTRIQUE, self.__surArc)
        bus.abonner(evenements.SERIE, self.__surSerie)
        bus.abonner(evenements.IMPACT_MUR, lambda position=None, **_: position is not None and self.traces.impact(position))
        bus.abonner(evenements.FRAGMENT_TROUVE, self.__surFragment)
        bus.abonner(evenements.POUVOIR, self.__surPouvoir)
        bus.abonner(evenements.COUP_POING, lambda joueur=None, **_: self.__estLocal(joueur) and self.__camera.secouer(0.12))
        self.__effets.abonner(bus)

    def __surFlash(self, joueur=None, position=None, **_) -> None:
        # Un flash proche éblouit aussi les coéquipiers
        local = self.__joueurLocal
        if self.__estLocal(joueur) or (position is not None and local is not None
                                       and local.getPosition().distance_to(position) < config.porteeFlash):
            self.__camera.secouer(0.35)
            self.__tempsFlashEcran = config.dureeFlashEcran

    def __surCri(self, **_) -> None:
        self.__camera.secouer(0.9)

    def __surLampeVolee(self, joueur=None, **_) -> None:
        if self.__estLocal(joueur):
            self.__surMessage("Le feu follet a volé votre lumière ! Un flash vous la rendra.")
            self.__camera.secouer(0.25)

    def __surSignalMonstre(self, ennemi=None, signal=None, **_) -> None:
        local = self.__joueurLocal
        proche = local is not None and ennemi is not None and local.getPosition().distance_to(ennemi.getPosition()) < 3
        if signal in ("devoilee", "surgi") and (proche or local is None):
            self.__camera.secouer(0.6 if signal == "surgi" else 0.45)
        elif signal == "emerge" and (proche or local is None):
            self.__camera.secouer(0.3)

    def __surPhenomene(self, phenomene: str, **_) -> None:
        if phenomene == "seisme":
            self.__tempsSeisme = config.dureesPhenomenes["seisme"]
        elif phenomene == "panne":
            self.__camera.secouer(0.2)

    def __surBulle(self, joueur=None, texte="", **_) -> None:
        if joueur is not None:
            self.__bulles[id(joueur)] = [joueur, texte, 3.5]

    def __surCoupMonstre(self, mort: bool, joueur=None, ennemi=None, degats=None, **_) -> None:
        """Sang au sol et chiffre de dégâts au-dessus du monstre"""
        if ennemi is None:
            return
        position = ennemi.getPosition()
        couleur = config.couleursSang.get(ennemi.name, config.couleursSang.get(type(ennemi).__name__, (120, 20, 20)))
        direction = position - joueur.getPosition() if joueur is not None else None
        self.traces.sang(position, couleur, 0.3 if mort else 0.16, direction)
        if degats:
            local = isinstance(joueur, Player) and self.__estLocal(joueur)
            if mort:
                teinte = (255, 90, 60)
            elif local:
                teinte = (255, 235, 150)
            else:
                teinte = (190, 190, 200)
            decalage = pygame.Vector2(random.uniform(-0.12, 0.12), -0.25)
            taille = 1.35 if mort else (1.0 if local else 0.8)
            self.__chiffres.append([position + decalage, str(int(degats)), teinte, config.dureeChiffresDegats, taille])

    def __surSerie(self, joueur=None, nombre=2, **_) -> None:
        if joueur is None:
            return
        local = self.__estLocal(joueur)
        texte = "Adrénaline !" if nombre == 2 else f"Série x{nombre} !"
        self.__chiffres.append([joueur.getPosition() + pygame.Vector2(0, -0.45), texte, (255, 160, 60) if local else (200, 160, 120),
                                config.dureeChiffresDegats * 1.6, 0.7 + 0.08 * min(nombre, 6) if local else 0.6])

    def __surUltime(self, joueur=None, classe=None, **_) -> None:
        if joueur is None:
            return
        self.__banniereUltime = [config.ultimes[joueur.classe]["nom"].upper(), config.classes[joueur.classe]["couleur"], 1.6]
        self.__camera.secouer(0.5 if self.__estLocal(joueur) else 0.2)

    def __dessinerUltime(self, etat: dict) -> None:
        """Zones au sol (aura, sanctuaire) et grande annonce quand un ultime est lancé"""
        tailleCase = self.__tailleRenduCase[0]
        temps = pygame.time.get_ticks() / 1000
        for x, y, rayon, couleur, restant in etat.get("zones", ()):
            centre = self.convertirCoordNumVersEcran((x, y))
            pixels = int(rayon * tailleCase)
            ajouterLueur(self.__screen, centre, pixels, couleur, 0.25 + 0.08 * math.sin(temps * 4))
            pygame.draw.circle(self.__screen, couleur, centre, pixels, 2)
            for k in range(6):
                angle = temps * 0.8 + k * math.tau / 6
                point = (centre[0] + math.cos(angle) * pixels, centre[1] + math.sin(angle) * pixels)
                pygame.draw.circle(self.__screen, couleur, point, max(2, pixels // 30))
        if self.__banniereUltime is None:
            return
        texte, couleur, restant = self.__banniereUltime
        if self.__policeUltime is None:
            self.__policeUltime = pygame.font.SysFont("dejavusans,arial", 56, bold=True)
        largeur, hauteur = self.__screen.get_size()
        age = 1.6 - restant
        echelle = 1 + 0.4 * max(0.0, 1 - age / 0.15)
        opacite = min(1.0, restant / 0.4)
        image = self.__policeUltime.render(texte, True, couleur)
        ombre = self.__policeUltime.render(texte, True, (10, 6, 8))
        if abs(echelle - 1) > 0.01:
            image = pygame.transform.smoothscale_by(image, echelle)
            ombre = pygame.transform.smoothscale_by(ombre, echelle)
        image.set_alpha(int(255 * opacite))
        ombre.set_alpha(int(200 * opacite))
        centre = (largeur // 2, int(hauteur * 0.3))
        self.__screen.blit(ombre, ombre.get_rect(center=(centre[0] + 3, centre[1] + 3)))
        self.__screen.blit(image, image.get_rect(center=centre))

    def __surExplosion(self, position=None, rayon=1.0, aspiration=False, **_) -> None:
        if position is None:
            return
        self.__souffles.append([pygame.Vector2(position), rayon, 0.35, aspiration])
        if not aspiration:
            self.traces.brulure(position)
        local = self.__joueurLocal
        distance = local.getPosition().distance_to(position) if local is not None else 0
        self.__camera.secouer(max(0.15, 0.9 - 0.12 * distance))

    def __surArc(self, points=(), **_) -> None:
        if len(points) > 1:
            self.__eclairs.append([[pygame.Vector2(p) for p in points], 0.22])

    def __dessinerEclairsEtSouffles(self) -> None:
        """Arcs électriques en zigzag et boules de feu, par-dessus l'éclairage"""
        tailleCase = self.__tailleRenduCase[0]
        for position, restant, delai in self.__eboulements:
            # L'ombre des pierres grandit : il faut s'écarter avant qu'elle soit pleine
            centre = self.convertirCoordNumVersEcran(position)
            progression = 1 - restant / delai
            rayon = int(config.rayonEboulement * tailleCase)
            pygame.draw.circle(self.__screen, (255, 80, 60), centre, rayon, 2)
            ombre = pygame.Surface((2 * rayon, 2 * rayon), pygame.SRCALPHA)
            pygame.draw.circle(ombre, (0, 0, 0, int(200 * progression)), (rayon, rayon), max(1, int(rayon * progression)))
            self.__screen.blit(ombre, (centre[0] - rayon, centre[1] - rayon))
        for points, restant in self.__eclairs:
            ecran = [pygame.Vector2(self.convertirCoordNumVersEcran(p)) for p in points]
            for a, b in zip(ecran, ecran[1:]):
                trace = [a]
                for k in range(1, 6):
                    milieu = a.lerp(b, k / 6)
                    normale = (b - a).rotate(90)
                    if normale.length_squared():
                        milieu += normale.normalize() * random.uniform(-tailleCase * 0.06, tailleCase * 0.06)
                    trace.append(milieu)
                trace.append(b)
                pygame.draw.lines(self.__screen, (170, 160, 255), False, trace, 4)
                pygame.draw.lines(self.__screen, (240, 240, 255), False, trace, 2)
            for point in ecran:
                ajouterLueur(self.__screen, point, tailleCase * 0.35, (160, 150, 255), restant * 3)
        for position, rayon, restant, aspiration in self.__souffles:
            centre = self.convertirCoordNumVersEcran(position)
            progression = 1 - restant / 0.35
            if aspiration:
                pygame.draw.circle(self.__screen, (10, 0, 20), centre, int(tailleCase * rayon * 0.25 * (1 - progression * 0.5)))
                ajouterLueur(self.__screen, centre, tailleCase * rayon * (1.2 - progression), (170, 90, 255), 1 - progression)
            else:
                ajouterLueur(self.__screen, centre, tailleCase * rayon * (0.5 + progression), (255, 150, 60), 1.4 * (1 - progression))
                pygame.draw.circle(self.__screen, (255, 230, 170), centre, int(tailleCase * rayon * progression), max(1, int(6 * (1 - progression))))

    def __surEsquive(self, joueur=None, **_) -> None:
        if joueur is None:
            return
        local = self.__estLocal(joueur)
        self.__chiffres.append([joueur.getPosition() + pygame.Vector2(0, -0.35), "Esquive !",
                                (140, 220, 255) if local else (170, 190, 210), config.dureeChiffresDegats * 1.4, 0.75 if local else 0.6])
        if local:
            self.__camera.secouer(0.15)

    def __surSangJoueur(self, joueur=None, source=None, **_) -> None:
        if joueur is not None:
            direction = joueur.getPosition() - source.getPosition() if hasattr(source, "getPosition") else None
            self.traces.sang(joueur.getPosition(), config.couleurSangJoueur, 0.14, direction)

    def __surSignalJoueur(self, joueur=None, position=None, genre="ici", texte="", **_) -> None:
        if position is None:
            return
        # Un seul signal par joueur : le nouveau remplace l'ancien
        self.__signaux = [s for s in self.__signaux if s[0] is not joueur or joueur is None]
        self.__signaux.append([joueur, pygame.Vector2(position), genre, texte, config.dureeSignal])

    def __surFragment(self, numero=0, **_) -> None:
        if 0 <= numero < len(config.fragments):
            self.__fragment = [f"Page {numero + 1} / {len(config.fragments)}", config.fragments[numero], config.dureeLectureFragment]

    def __surPouvoir(self, joueur=None, pouvoir=None, **_) -> None:
        if pouvoir == "uppercut" and (self.__estLocal(joueur) or True):
            self.__camera.secouer(0.6 if self.__estLocal(joueur) else 0.2)

    def __surMessage(self, texte: str, **_) -> None:
        self.__message = texte
        self.__tempsMessage = config.dureeMessage

    def recupMessage(self) -> str | None:
        return self.__message if self.__tempsMessage > 0 else None

    def definirJoueurLocal(self, joueur) -> None:
        """Le joueur de cet ordinateur : seuls ses coups et ses tirs secouent l'écran"""
        self.__joueurLocal = joueur
        self.__effets.joueurLocal = joueur

    def __estLocal(self, joueur) -> bool:
        return self.__joueurLocal is None or joueur is None or joueur is self.__joueurLocal

    def __surJoueurBlesse(self, joueur=None, **_) -> None:
        if not self.__estLocal(joueur):
            return
        self.__camera.secouer(config.secousseDegats)
        self.__tempsFonduRouge = config.dureeFonduRouge

    def __surTir(self, joueur=None, **_) -> None:
        if self.__estLocal(joueur):
            self.__camera.secouer(config.secousseTir)

    def recupCamera(self) -> Camera:
        return self.__camera

    def placerCamera(self, position: pygame.Vector2) -> None:
        self.__camera.placer(position)
        self.__tempsFonduRouge = 0.0
        self.__tempsFlashEcran = 0.0
        self.__tempsSeisme = 0.0
        self.__bulles = {}
        self.__signaux = []
        self.__chiffres = []
        self.__eclairs = []
        self.__souffles = []
        self.__eboulements = []
        self.traces.vider()
        self.__fragment = None
        self.__position = self.__camera.recupPosition()

    def mettreAJour(self, dt: float, cible: pygame.Vector2, mouvement: pygame.Vector2,
                    polygoneLampe: list = (), intensiteLampe: float = 0.0, objets: list = (), joueurs: list = ()) -> None:
        """Fait avancer la caméra, les particules et les effets d'écran"""
        self.traces.mettreAJour(dt, joueurs)
        self.carte.mettreAJour(dt, self.carteVisible)
        self.__camera.suivre(cible, mouvement, dt)
        self.__position = self.__camera.recupPosition()
        self.__tempsFonduRouge = max(0.0, self.__tempsFonduRouge - dt)
        self.__effets.mettreAJour(dt)
        self.__effets.emettrePoussiere(dt, list(polygoneLampe), intensiteLampe)
        self.__effets.emettreFusees(dt, objets)
        self.__tempsFlashEcran = max(0.0, self.__tempsFlashEcran - dt)
        self.__tempsMessage = max(0.0, self.__tempsMessage - dt)
        for eboulement in self.__eboulements:
            eboulement[1] -= dt
        self.__eboulements = [e for e in self.__eboulements if e[1] > 0]
        if self.__banniereUltime is not None:
            self.__banniereUltime[2] -= dt
            if self.__banniereUltime[2] <= 0:
                self.__banniereUltime = None
        for eclair in self.__eclairs:
            eclair[1] -= dt
        self.__eclairs = [eclair for eclair in self.__eclairs if eclair[1] > 0]
        for souffle in self.__souffles:
            souffle[2] -= dt
        self.__souffles = [souffle for souffle in self.__souffles if souffle[2] > 0]
        for chiffre in self.__chiffres:
            chiffre[3] -= dt
            chiffre[0].y -= dt * 0.45
        self.__chiffres = [chiffre for chiffre in self.__chiffres if chiffre[3] > 0]
        for signal in self.__signaux:
            signal[4] -= dt
        self.__signaux = [signal for signal in self.__signaux if signal[4] > 0]
        for cle in list(self.__bulles):
            self.__bulles[cle][2] -= dt
            if self.__bulles[cle][2] <= 0:
                del self.__bulles[cle]
        if self.__fragment is not None:
            self.__fragment[2] -= dt
            if self.__fragment[2] <= 0:
                self.__fragment = None
        if self.__tempsSeisme > 0:
            self.__tempsSeisme -= dt
            self.__camera.secouer(min(1.0, 0.9 * self.__tempsSeisme))

    def opaciteFonduRouge(self) -> int:
        if config.dureeFonduRouge <= 0:
            return 0
        return int(config.opaciteFonduRouge * self.__tempsFonduRouge / config.dureeFonduRouge)

    def __surface(self, cle, taille: tuple[int, int]) -> pygame.Surface:
        """Surface transparente réutilisée d'une image à l'autre (évite d'en allouer à chaque image)"""
        surface = self.__cacheSurfaces.get(cle)
        if surface is None or surface.get_size() != taille:
            surface = pygame.Surface(taille, pygame.SRCALPHA)
            self.__cacheSurfaces[cle] = surface
        return surface
    # endregion

    # region Grille
    def dessinerGrille(self) -> None:
        self.__screen.fill((0, 0, 0))
        if not self.__grille:
            return
        self.__tuiles.preparer(self.__tailleRenduCase)

        # On ne dessine que les cases visibles à l'écran
        largeur, hauteur = self.__screen.get_size()
        coinHautGauche = self.convertirCoordEcranVersNum((0, 0))
        coinBasDroit = self.convertirCoordEcranVersNum((largeur, hauteur))
        debutI = max(0, math.floor(coinHautGauche.x))
        finI = min(len(self.__grille), math.ceil(coinBasDroit.x) + 1)
        debutJ = max(0, math.floor(coinHautGauche.y))
        finJ = min(len(self.__grille[0]), math.ceil(coinBasDroit.y) + 1)

        for i in range(debutI, finI):
            for j in range(debutJ, finJ):
                case = self.__grille[i][j]
                if case == config.caseObstacle and self.__biome.get("obstacle"):
                    # Arbre, tombe, pilier, rocher... : un objet posé sur le sol, pas un pan de mur
                    self.__screen.blit(self.__tuiles.sol(self.__masquesSol[i][j]), self.convertirCoordNumVersEcran((i, j)))
                    self.__dessinerObstacle(self.__biome["obstacle"], i, j)
                    continue
                if estBloquant(case):
                    faceVisible = j + 1 < len(self.__grille[0]) and not estBloquant(self.__grille[i][j + 1])
                    image = self.__tuiles.mur(1 if (i + j) % 4 == 0 else 0, faceVisible)
                else:
                    image = self.__tuiles.sol(self.__masquesSol[i][j])
                self.__screen.blit(image, self.convertirCoordNumVersEcran((i, j)))
                if case > 0:
                    self.__dessinerSolSpecial(case, i, j)

        for tache in self.__decor["taches"]:
            x, y = tache["case"]
            if debutI <= x < finI and debutJ <= y < finJ:
                self.__screen.blit(self.__tuiles.tache(tache["type"], tache["graine"]), self.convertirCoordNumVersEcran((x, y)))

        # Taches laissées par les monstres morts
        tailleCase = self.__tailleRenduCase[0]
        for x, y, couleur, rayon in self.__effets.recupTaches():
            centre = self.convertirCoordNumVersEcran((x, y))
            if self.__surEcran(centre, tailleCase):
                pygame.draw.ellipse(self.__screen, couleur, (centre[0] - rayon * tailleCase, centre[1] - rayon * tailleCase * 0.3,
                                                             2 * rayon * tailleCase, rayon * tailleCase))

    def __dessinerObstacle(self, genre: str, i: int, j: int) -> None:
        tailleCase = int(self.__tailleRenduCase[0])
        variante = (i * 31 + j * 17) % 3
        cle = ("obstacle", genre, tailleCase, variante)
        image = self.__cacheSurfaces.get(cle)
        if image is None:
            t = tailleCase + 1
            image = pygame.Surface((t, t), pygame.SRCALPHA)
            a = random.Random(hash(genre) % 1000 + variante)
            pygame.draw.ellipse(image, (0, 0, 0, 90), (t * 0.12, t * 0.72, t * 0.76, t * 0.2))  # ombre portée
            if genre in ("arbre", "arbreMort"):
                tronc = (70, 50, 35) if genre == "arbre" else (60, 55, 50)
                pygame.draw.rect(image, tronc, (t * 0.43, t * 0.45, t * 0.14, t * 0.38))
                if genre == "arbre":
                    for _ in range(6):
                        pygame.draw.circle(image, (40 + a.randint(0, 30), 80 + a.randint(0, 40), 35),
                                           (t * a.uniform(0.3, 0.7), t * a.uniform(0.2, 0.5)), t * a.uniform(0.16, 0.26))
                else:
                    for k in range(4):
                        angle = -math.pi / 2 + a.uniform(-1.1, 1.1)
                        debut = (t * 0.5, t * 0.5)
                        pygame.draw.line(image, tronc, debut, (debut[0] + math.cos(angle) * t * 0.35, debut[1] + math.sin(angle) * t * 0.35), max(2, t // 30))
            elif genre == "tombe":
                pierre = (120 + a.randint(-15, 15),) * 3
                pygame.draw.rect(image, pierre, (t * 0.3, t * 0.25, t * 0.4, t * 0.55), border_top_left_radius=int(t * 0.2), border_top_right_radius=int(t * 0.2))
                pygame.draw.line(image, (70, 70, 75), (t * 0.5, t * 0.35), (t * 0.5, t * 0.6), max(2, t // 40))
                pygame.draw.line(image, (70, 70, 75), (t * 0.42, t * 0.43), (t * 0.58, t * 0.43), max(2, t // 40))
            elif genre == "pilier":
                pygame.draw.rect(image, (190, 175, 160), (t * 0.32, t * 0.15, t * 0.36, t * 0.68))
                for k in range(3):
                    pygame.draw.line(image, (150, 135, 120), (t * (0.38 + k * 0.12), t * 0.18), (t * (0.38 + k * 0.12), t * 0.8), max(1, t // 60))
                pygame.draw.rect(image, (210, 195, 180), (t * 0.26, t * 0.1, t * 0.48, t * 0.08))
            elif genre == "caisse":
                pygame.draw.rect(image, (150, 110, 60), (t * 0.22, t * 0.25, t * 0.56, t * 0.55))
                pygame.draw.rect(image, (100, 70, 40), (t * 0.22, t * 0.25, t * 0.56, t * 0.55), max(2, t // 40))
                pygame.draw.line(image, (100, 70, 40), (t * 0.22, t * 0.25), (t * 0.78, t * 0.8), max(2, t // 40))
            elif genre == "debris":
                for _ in range(5):
                    x, y = t * a.uniform(0.2, 0.7), t * a.uniform(0.3, 0.7)
                    pygame.draw.rect(image, (130 + a.randint(-20, 20),) * 3, (x, y, t * a.uniform(0.1, 0.25), t * a.uniform(0.08, 0.18)))
            else:  # rochers (glacés ou non)
                couleur = (170, 200, 230) if genre == "rocherGlace" else (110, 100, 90)
                points = [(t * (0.5 + math.cos(k * math.tau / 7) * a.uniform(0.25, 0.38)),
                           t * (0.55 + math.sin(k * math.tau / 7) * a.uniform(0.2, 0.3))) for k in range(7)]
                pygame.draw.polygon(image, couleur, points)
                pygame.draw.polygon(image, [int(c * 0.7) for c in couleur], points, max(2, t // 50))
            self.__cacheSurfaces[cle] = image
        self.__screen.blit(image, self.convertirCoordNumVersEcran((i, j)))

    def __dessinerSolSpecial(self, case: int, i: int, j: int) -> None:
        """Glace, lave, boue, gaz, téléporteurs : une couche animée par-dessus le sol"""
        tailleCase = self.__tailleRenduCase[0]
        temps = pygame.time.get_ticks() / 1000
        phase = (i * 7 + j * 13) % 10 / 10
        cle = ("solSpecial", case, int(tailleCase), int((temps * 4 + phase * 10) % 8) if case in (config.caseLave, config.caseGaz) else 0)
        image = self.__cacheSurfaces.get(cle)
        if image is None:
            taille = int(tailleCase) + 1
            image = pygame.Surface((taille, taille), pygame.SRCALPHA)
            aleatoire = random.Random(case * 31 + cle[3])
            if case == config.caseGlace:
                image.fill((190, 230, 255, 120))
                for _ in range(4):
                    x = aleatoire.uniform(0, taille)
                    pygame.draw.line(image, (240, 250, 255, 150), (x, taille), (x + taille * 0.3, taille * 0.6), max(1, taille // 60))
            elif case == config.caseLave:
                image.fill((230, 70, 15, 235))
                for _ in range(6):
                    pygame.draw.circle(image, (255, 200 - aleatoire.randint(0, 80), 60, 220),
                                       (aleatoire.uniform(0, taille), aleatoire.uniform(0, taille)), aleatoire.uniform(taille * 0.05, taille * 0.16))
            elif case == config.caseBoue:
                image.fill((70, 52, 28, 190))
                for _ in range(5):
                    pygame.draw.circle(image, (95, 75, 45, 200), (aleatoire.uniform(0, taille), aleatoire.uniform(0, taille)),
                                       aleatoire.uniform(taille * 0.04, taille * 0.1), max(1, taille // 80))
            elif case == config.caseGaz:
                for _ in range(7):
                    pygame.draw.circle(image, (110, 200, 60, 45), (aleatoire.uniform(0, taille), aleatoire.uniform(0, taille)),
                                       aleatoire.uniform(taille * 0.2, taille * 0.45))
            elif case == config.caseTeleporteur:
                centre = (taille // 2, taille // 2)
                pygame.draw.circle(image, (40, 120, 220, 200), centre, int(taille * 0.38))
                pygame.draw.circle(image, (150, 220, 255, 255), centre, int(taille * 0.38), max(2, taille // 40))
                pygame.draw.circle(image, (200, 240, 255, 200), centre, int(taille * 0.2), max(1, taille // 60))
            self.__cacheSurfaces[cle] = image
        self.__screen.blit(image, self.convertirCoordNumVersEcran((i, j)))

    def __dessinerSortie(self, temps: float) -> None:
        """La sortie : un puits sombre cerclé de pierre (sa lueur verte est ajoutée avec les lumières)"""
        if self.__positionSortie is None:
            return
        centre = self.convertirCoordNumVersEcran(self.__positionSortie)
        tailleCase = self.__tailleRenduCase[0]
        if not self.__surEcran(centre, tailleCase):
            return
        rayon = int(tailleCase * 0.3)
        pygame.draw.circle(self.__screen, (70, 72, 68), centre, rayon + max(2, tailleCase // 24))
        pygame.draw.circle(self.__screen, (6, 10, 8), centre, rayon)
        for k in range(8):
            angle = k * math.tau / 8 + temps * 0.4
            point = (centre[0] + math.cos(angle) * rayon * 0.75, centre[1] + math.sin(angle) * rayon * 0.75)
            pygame.draw.circle(self.__screen, (40, 90, 50), point, max(1, tailleCase // 64))
    # endregion

    # region Entite
    def __redimensionnerImageEntite(self, entite: Entite, image: pygame.Surface) -> pygame.Surface:
        """Les images sont partagées : chacune n'est redimensionnée qu'une fois par taille de fenêtre"""
        facteur = self.__echelleEntites * (config.zoomPersonnage if isinstance(entite, Character) else 1.0)
        cle = (image, facteur)
        if cle not in self.__cacheImagesEntites:
            taille = (max(1, int(image.get_width() * facteur)), max(1, int(image.get_height() * facteur)))
            self.__cacheImagesEntites[cle] = pygame.transform.scale(image, taille)
        return self.__cacheImagesEntites[cle]

    def __silhouetteBlanche(self, image: pygame.Surface) -> pygame.Surface:
        cle = ("silhouette", image)
        if cle not in self.__cacheImagesEntites:
            self.__cacheImagesEntites[cle] = pygame.mask.from_surface(image).to_surface(
                setcolor=(255, 255, 255, 255), unsetcolor=(0, 0, 0, 0))
        return self.__cacheImagesEntites[cle]

    def __ombre(self, largeur: int, hauteur: int) -> pygame.Surface:
        cle = ("ombre", largeur, hauteur)
        surface = self.__cacheSurfaces.get(cle)
        if surface is None:
            surface = pygame.Surface((largeur, hauteur), pygame.SRCALPHA)
            pygame.draw.ellipse(surface, (0, 0, 0, 90), surface.get_rect())
            self.__cacheSurfaces[cle] = surface
        return surface

    def __rectImage(self, entite: Entite) -> tuple[pygame.Surface, pygame.Rect] | None:
        """Image de l'entité à l'écran et son rectangle, ou None si elle est hors de l'écran"""
        centre = self.convertirCoordNumVersEcran(entite.getPosition())
        if not self.__surEcran(centre, self.__tailleRenduCase[0]):
            return None
        image = self.__redimensionnerImageEntite(entite, entite.recupererImage())
        if isinstance(entite, Bullet):
            image = pygame.transform.scale_by(image, config.zoomBullet)
            image = pygame.transform.rotate(image, -pygame.Vector2(1, 0).angle_to(entite.direction))
        if isinstance(entite, Player) and entite.estInvisible():
            # L'Ombre disparue : à peine une silhouette (un peu plus visible pour celui qui la joue)
            image = image.copy()
            image.set_alpha(90 if self.__estLocal(entite) else 25)
        if isinstance(entite, Player) and entite.enRoulade():
            # Roulade : le personnage fait un tour complet en se tassant
            progression = 1 - entite.tempsRoulade / config.dureeRoulade
            sens = -1 if entite.directionRoulade.x > 0 else 1
            image = pygame.transform.rotozoom(image, sens * 360 * progression, 1 - 0.18 * math.sin(progression * math.pi))
        rect = image.get_rect(center=centre)
        if isinstance(entite, Ennemi) and entite.etat == "preparation":
            rect.x += int(math.sin(entite.tempsPreparation * 90) * 4)  # il tremble avant de crier
        if isinstance(entite, Items):
            rect.y += int(math.sin(entite.tempsAnimation * config.vitesseOcsilation) * config.amplitudeOcsilations)
        elif isinstance(entite, Ennemi) and entite.etat == "deguise":
            # Déguisée en objet : elle flotte exactement comme eux
            rect.y += int(math.sin(entite.recupTempsAnimation() * config.vitesseOcsilation) * config.amplitudeOcsilations)
        elif isinstance(entite, Ennemi) and entite.etat == "emergence":
            rect.x += int(math.sin(entite.recupTempsAnimation() * 70) * 3)
        return image, rect

    def dessinerEntiter(self, entite: Entite) -> None:
        """Dessine une entité (avant l'éclairage : elle n'est visible que si elle est éclairée)"""
        if entite.name == "Fin" or (isinstance(entite, Bullet) and entite.arme == "lanceFlammes"):
            return  # la sortie a son propre dessin, les flammes ne sont que de la lumière
        if isinstance(entite, Ennemi) and not entite.estMort() and entite.etat in ("sousTerre", "emergence"):
            self.__dessinerTerreRemuee(entite)
            return
        resultat = self.__rectImage(entite)
        if resultat is None:
            return
        image, rect = resultat

        if not isinstance(entite, Bullet):
            largeurOmbre = max(2, int(rect.w * 0.6))
            ombre = self.__ombre(largeurOmbre, max(2, largeurOmbre // 3))
            self.__screen.blit(ombre, ombre.get_rect(center=(rect.centerx, rect.bottom - ombre.get_height() // 2)))

        if isinstance(entite, Items):
            progression = entite.progression()
            if progression > 0:
                # Jauge circulaire de ramassage
                rayon = int(rect.w * 0.7)
                zone = pygame.Rect(0, 0, 2 * rayon, 2 * rayon)
                zone.center = rect.center
                pygame.draw.circle(self.__screen, (30, 30, 30), rect.center, rayon, max(2, rayon // 8))
                pygame.draw.arc(self.__screen, (230, 220, 160), zone, math.pi / 2,
                                math.pi / 2 + progression * math.tau, max(2, rayon // 8))

        self.__screen.blit(image, rect)

        if config.debug:
            rectCollision = entite.collisionRect.copy()
            rectCollision.size = (rectCollision.w * self.__echelleEntites, rectCollision.h * self.__echelleEntites)
            rectCollision.center = self.convertirCoordNumVersEcran(entite.getPosition())
            pygame.draw.rect(self.__screen, (0, 0, 255), rectCollision, 2)

    def __dessinerTerreRemuee(self, entite: Ennemi) -> None:
        """Le fouisseur sous terre : une bosse de terre qui avance (visible seulement si on l'éclaire)"""
        if estBloquant(self.__grille[int(entite.getPosition().x)][int(entite.getPosition().y)]):
            return  # il passe sous un mur
        centre = self.convertirCoordNumVersEcran(entite.getPosition())
        tailleCase = self.__tailleRenduCase[0]
        if not self.__surEcran(centre, tailleCase):
            return
        t = entite.recupTempsAnimation()
        terre = config.couleurTerre
        if entite.etat == "emergence":
            # Le sol se fissure de plus en plus : il va surgir
            progression = 1 - max(0.0, entite.tempsPhase) / config.dureeSurgissement
            for k in range(7):
                angle = k * math.tau / 7 + 0.4
                longueur = tailleCase * (0.12 + 0.28 * progression) * (0.7 + 0.3 * math.sin(k * 3.1))
                bout = (centre[0] + math.cos(angle) * longueur, centre[1] + math.sin(angle) * longueur * 0.6)
                pygame.draw.line(self.__screen, (25, 18, 12), centre, bout, max(2, tailleCase // 48))
            rayon = int(tailleCase * (0.12 + 0.1 * progression))
            pygame.draw.ellipse(self.__screen, terre, (centre[0] - rayon, centre[1] - rayon // 2 + int(math.sin(t * 60) * 2), 2 * rayon, rayon))
            return
        for k in range(3):
            # Petites mottes qui roulent derrière lui
            dx = math.sin(t * 7 + k * 2.1) * tailleCase * 0.08
            dy = math.cos(t * 5 + k * 1.7) * tailleCase * 0.04
            rayon = int(tailleCase * (0.06 + 0.02 * k))
            pygame.draw.ellipse(self.__screen, [int(c * (0.8 + 0.1 * k)) for c in terre],
                                (centre[0] + dx - rayon, centre[1] + dy - rayon // 2, 2 * rayon, rayon))

    def dessinerListeEntite(self, listEntite: list[Entite]) -> None:
        for entite in listEntite:
            self.dessinerEntiter(entite)

            if config.debug and isinstance(entite, Ennemi):
                # Rayon tiré vers le joueur et vie du monstre
                _, pointX, pointY = entite.jeterRayon(self.__grille, listEntite[0].getPosition())
                pygame.draw.line(self.__screen, (255, 255 * int(entite.voit(listEntite[0], self.__grille)), 255),
                                 self.convertirCoordNumVersEcran((pointX, pointY)),
                                 self.convertirCoordNumVersEcran(entite.getPosition()), 2)
    # endregion

    # region Lumière
    def __construireLumiere(self, joueur: Player, etat: dict, temps: float) -> None:
        tailleCase = self.__tailleRenduCase[0]
        # Quand la vie baisse, les couleurs des lumières se vident : l'image devient grise et froide
        # (bien moins coûteux qu'une désaturation de l'écran entier)
        vie = joueur.health / joueur.healthMax
        delave = self.__postTraitement.forceDesaturation(vie)
        phenomene = (etat.get("phenomene") or (None, 1.0, 0.0))[0]
        ambiance = {"luneDeSang": (38, 4, 6), "brume": (20, 21, 24)}.get(phenomene, tuple(self.__biome["ambiance"]))
        self.__eclairage.commencer(self.__screen.get_size(), ambiance)

        # Carte mentale : les cases déjà vues restent devinables
        memoire = etat.get("memoire")
        if memoire is not None and self.__grille:
            coin = self.convertirCoordEcranVersNum((0, 0))
            largeur, hauteur = self.__screen.get_size()
            for i in range(max(0, int(coin.x)), min(len(self.__grille), int(coin.x + largeur / tailleCase) + 2)):
                for j in range(max(0, int(coin.y)), min(len(self.__grille[0]), int(coin.y + hauteur / tailleCase) + 2)):
                    if memoire.estVue(i, j):
                        x, y = self.convertirCoordNumVersEcran((i, j))
                        self.__eclairage.ajouterRectangle(pygame.Rect(x, y, tailleCase, tailleCase), config.couleurMemoire)

        # Sols lumineux : la lave rougeoie, les téléporteurs et le gaz luisent faiblement
        if self.__grille:
            coin = self.convertirCoordEcranVersNum((0, 0))
            largeur, hauteur = self.__screen.get_size()
            for i in range(max(0, int(coin.x) - 2), min(len(self.__grille), int(coin.x + largeur / tailleCase) + 3)):
                for j in range(max(0, int(coin.y) - 2), min(len(self.__grille[0]), int(coin.y + hauteur / tailleCase) + 3)):
                    case = self.__grille[i][j]
                    if case in config.lumieresSols:
                        couleur, rayon, intensite = config.lumieresSols[case]
                        vacille = 0.85 + 0.15 * math.sin(temps * 3 + i * 1.7 + j)
                        self.__eclairage.ajouterRadiale(self.convertirCoordNumVersEcran((i + 0.5, j + 0.5)), rayon * tailleCase,
                                                        couleur, intensite * vacille)

        # Lumières fixes : torches qui vacillent, sortie qui pulse
        for lumiere in self.__lumieresStatiques:
            centre = self.convertirCoordNumVersEcran(lumiere["position"])
            if not self.__surEcran(centre, lumiere["rayon"] * tailleCase):
                continue
            t = temps + lumiere["phase"]
            if lumiere["type"] == "torche":
                intensite = 0.78 + 0.12 * math.sin(t * 11) * math.sin(t * 4.3) + 0.08 * math.sin(t * 23.7)
            else:
                intensite = 0.7 + 0.3 * (0.5 + 0.5 * math.sin(t * 2.2))
            couleur = lumiere["couleur"]
            if lumiere["type"] == "sortie" and not etat.get("sortieOuverte", True):
                couleur = config.couleurSortieScellee
            polygone = [self.convertirCoordNumVersEcran(point) for point in lumiere["polygone"]]
            self.__eclairage.ajouterMasquee(centre, polygone, lumiere["rayon"] * tailleCase, desaturer(couleur, delave), intensite, 1.1)

        # Fusées éclairantes (lumière rouge avec ombres) et leurres
        for objet in etat.get("objets", ()):
            centre = self.convertirCoordNumVersEcran(objet.position)
            if objet.type == "fusee" and objet.polygone:
                vacillement = objet.intensite() * (0.82 + 0.18 * math.sin(temps * 31 + objet.duree) * math.sin(temps * 13))
                polygone = [self.convertirCoordNumVersEcran(point) for point in objet.polygone]
                self.__eclairage.ajouterMasquee(centre, polygone, config.rayonLumiereFusee * tailleCase,
                                                desaturer(config.couleurFusee, delave), vacillement, 1.0)
            elif objet.type == "leurre":
                self.__eclairage.ajouterRadiale(centre, 0.6 * tailleCase, (120, 100, 60), 0.8)

        # La clé brille doucement : on la repère de loin
        for entite in etat.get("items", ()):
            if entite.typeItem == TypeItem.CLE:
                self.__eclairage.ajouterRadiale(self.convertirCoordNumVersEcran(entite.getPosition()), 0.9 * tailleCase,
                                                config.couleurCle, 0.6 + 0.2 * math.sin(temps * 3))

        for champignon in self.__decor["champignons"]:
            centre = self.convertirCoordNumVersEcran(champignon["position"])
            respiration = 0.75 + 0.25 * math.sin(temps * 1.3 + champignon["graine"] % 7)
            self.__eclairage.ajouterRadiale(centre, config.rayonLumiereChampignon * tailleCase, desaturer(config.couleurChampignon, delave), respiration)

        # Halo autour du joueur et faisceau de la lampe (avec ombres portées)
        positionJoueur = self.convertirCoordNumVersEcran(joueur.getPosition())
        self.__eclairage.ajouterRadiale(positionJoueur, config.rayonHaloJoueur * tailleCase, desaturer(config.couleurHaloJoueur, delave))
        lampes = etat.get("lampes")
        if lampes is None:  # un seul joueur, décrit à l'ancienne
            lampes = [{"position": joueur.getPosition(), "polygone": etat.get("polygoneLampe") or [],
                       "intensite": etat.get("intensiteLampe", 0), "portee": etat.get("porteeLampe", 2),
                       "couleur": config.couleurLampe}]
        for lampe in lampes:
            if lampe["polygone"] and lampe["intensite"] > 0:
                origine = self.convertirCoordNumVersEcran(lampe["position"])
                if lampe["position"] != joueur.getPosition():
                    # Coéquipier : sa lampe a sa propre couleur, et un petit halo pour le repérer
                    self.__eclairage.ajouterRadiale(origine, config.rayonHaloJoueur * tailleCase * 0.8,
                                                    desaturer(config.couleurHaloJoueur, delave))
                polygone = [self.convertirCoordNumVersEcran(point) for point in lampe["polygone"]]
                self.__eclairage.ajouterMasquee(origine, polygone, lampe["portee"] * tailleCase,
                                                desaturer(lampe["couleur"], delave), lampe["intensite"], config.exposantLampe)

        # Monstres qui brillent (feux follets) : on les voit de loin, et ils éclairent autour d'eux
        for position, rayon, couleur, intensite in etat.get("lueursMonstres", ()):
            self.__eclairage.ajouterRadiale(self.convertirCoordNumVersEcran(position), rayon * tailleCase, couleur, intensite)

        # Lumières brèves : éclair du tir, impacts, morts de monstres
        for x, y, rayon, couleur, force in self.__effets.lumieres():
            centre = self.convertirCoordNumVersEcran((x, y))
            polygone = [self.convertirCoordNumVersEcran(point) for point in
                        polygoneVisibilite(self.__grille, (x, y), 0, math.tau, 40, rayon, config.penetrationLumiereMur)]
            self.__eclairage.ajouterMasquee(centre, polygone, rayon * tailleCase, couleur, force)

        if self.__tempsFlashEcran > 0:
            force = self.__tempsFlashEcran / config.dureeFlashEcran
            self.__eclairage.ajouterRadiale(positionJoueur, config.porteeFlash * 1.6 * tailleCase, (255, 255, 255), force)

        # Teinte froide quand on faiblit, voile rouge juste après un coup
        froid = round(delave * 8) / 8
        rouge = self.opaciteFonduRouge() / 255
        teinte = {"luneDeSang": (1.0, 0.45, 0.42), "brume": (0.8, 0.84, 0.9)}.get(phenomene, (1.0, 1.0, 1.0))
        self.__eclairage.teinter((int(255 * (1 - 0.15 * froid) * teinte[0]),
                                  int(255 * (1 - 0.1 * froid) * (1 - 0.8 * round(rouge * 8) / 8) * teinte[1]),
                                  int(255 * (1 - 0.8 * round(rouge * 8) / 8) * teinte[2])))
        tailleCarte = self.__eclairage.recupCarte().get_size()
        self.__eclairage.appliquer(self.__screen, self.__postTraitement.vignette(tailleCarte, vie),
                                   self.__postTraitement.pulsation(tailleCarte, vie, temps))

    def __dessinerCoequipiers(self, etat: dict) -> None:
        joueurs = etat.get("joueurs") or []
        if not joueurs:
            return
        self.__majBarreVie()
        largeur, hauteur = self.__screen.get_size()
        centreEcran = pygame.Vector2(largeur / 2, hauteur / 2)
        pvp = etat.get("pvp")
        for index, joueur in enumerate(joueurs):
            couleur = config.couleursJoueurs[index % len(config.couleursJoueurs)]
            if pvp and pvp[0] == "equipes":
                couleur = config.couleursEquipes[index % 2]
            if joueur.estMort():
                couleur = (110, 100, 100)
            noms = etat.get("noms") or []
            nom = noms[index] if index < len(noms) else f"J{index + 1}"
            texte = self.__police.render(nom + (" (à terre)" if joueur.estMort() else ""), True, couleur)
            position = pygame.Vector2(self.convertirCoordNumVersEcran(joueur.getPosition()))
            if index == etat.get("indexLocal", 0):
                continue
            if 0 <= position.x <= largeur and 0 <= position.y <= hauteur:
                self.__screen.blit(texte, texte.get_rect(midbottom=(position.x, position.y - self.__tailleRenduCase[0] * 0.25)))
            else:
                # Hors de l'écran : flèche sur le bord, dans sa direction
                direction = position - centreEcran
                echelle = min((largeur / 2 - 30) / max(1e-6, abs(direction.x)), (hauteur / 2 - 30) / max(1e-6, abs(direction.y)))
                bord = centreEcran + direction * echelle
                bord.y = min(bord.y, hauteur * 0.78)  # jamais caché derrière l'interface du bas
                pointe = direction.normalize() * 14
                pygame.draw.polygon(self.__screen, couleur, [bord + pointe, bord + pointe.rotate(140), bord + pointe.rotate(-140)])
                self.__screen.blit(texte, texte.get_rect(center=bord - pointe * 1.8))

    def __dessinerEmissifs(self, listEntite: list[Entite], temps: float, etat: dict) -> None:
        """Ce qui brille dans le noir, dessiné après l'éclairage"""
        tailleCase = self.__tailleRenduCase[0]
        joueur = listEntite[0]

        # Objets lancés : bâton de la fusée et sa flamme, boîte à musique
        for objet in etat.get("objets", ()):
            centre = self.convertirCoordNumVersEcran(objet.position)
            if not self.__surEcran(centre, tailleCase):
                continue
            if objet.type == "fusee":
                pygame.draw.line(self.__screen, (120, 20, 15), (centre[0] - tailleCase * 0.06, centre[1] + tailleCase * 0.03),
                                 (centre[0] + tailleCase * 0.04, centre[1] - tailleCase * 0.02), max(2, tailleCase // 40))
                ajouterLueur(self.__screen, centre, tailleCase * 0.3, (255, 90, 60), objet.intensite())
                pygame.draw.circle(self.__screen, (255, 230, 200), centre, max(2, tailleCase // 48))
            else:
                taille = int(tailleCase * 0.14)
                pygame.draw.rect(self.__screen, (110, 65, 35), (centre[0] - taille // 2, centre[1] - taille // 3, taille, taille * 2 // 3))
                pygame.draw.circle(self.__screen, (230, 190, 80), centre, max(2, taille // 6))
                if objet.estActif():
                    note = (temps * 1.5 + objet.duree) % 1
                    ajouterLueur(self.__screen, (centre[0] + note * taille, centre[1] - note * tailleCase * 0.3),
                                 tailleCase * 0.06, (255, 220, 140), 1 - note)

        # La clé : éclat doré
        for entite in etat.get("items", ()):
            if entite.typeItem == TypeItem.CLE:
                centre = self.convertirCoordNumVersEcran(entite.getPosition())
                ajouterLueur(self.__screen, centre, tailleCase * 0.3, config.couleurCle, 0.5 + 0.3 * math.sin(temps * 3))
            elif entite.typeItem == TypeItem.ARME and entite.variante in config.armes:
                # Les armes rares brillent de la couleur de leur rareté (les légendaires se voient de loin)
                rarete = config.armes[entite.variante].get("rarete", 0)
                if rarete >= 1:
                    centre = self.convertirCoordNumVersEcran(entite.getPosition())
                    ajouterLueur(self.__screen, centre, tailleCase * (0.18 + 0.08 * rarete), config.couleursRaretes[rarete],
                                 0.25 + 0.15 * rarete + 0.15 * math.sin(temps * (2 + rarete)))

        # Ondes de bruit : on voit jusqu'où on se fait entendre
        for x, y, rayon, force in self.__effets.ondes():
            centre = self.convertirCoordNumVersEcran((x, y))
            if force > 0 and rayon > 0:
                couleur = (int(150 * force), int(160 * force), int(190 * force))
                pygame.draw.circle(self.__screen, couleur, centre, int(rayon * tailleCase), max(1, tailleCase // 96))

        # Flammes des torches
        for torche in self.__decor["torches"]:
            centre = self.convertirCoordNumVersEcran(torche["flamme"])
            if not self.__surEcran(centre, tailleCase):
                continue
            t = temps * 9 + torche["phase"]
            hauteur = tailleCase * (0.13 + 0.03 * math.sin(t) * math.sin(t * 2.3))
            largeur = tailleCase * 0.06
            pygame.draw.rect(self.__screen, (60, 40, 25), (centre[0] - largeur * 0.3, centre[1], largeur * 0.6, tailleCase * 0.12))
            flamme = [(centre[0] - largeur, centre[1]), (centre[0] + math.sin(t * 1.7) * largeur * 0.5, centre[1] - hauteur),
                      (centre[0] + largeur, centre[1])]
            pygame.draw.polygon(self.__screen, (255, 140, 40), flamme)
            pygame.draw.polygon(self.__screen, (255, 230, 150), [(centre[0] - largeur * 0.4, centre[1]),
                                                                 (centre[0], centre[1] - hauteur * 0.55),
                                                                 (centre[0] + largeur * 0.4, centre[1])])
            ajouterLueur(self.__screen, centre, tailleCase * 0.35, (255, 120, 40), 0.55)

        # Champignons lumineux
        for champignon in self.__decor["champignons"]:
            centre = self.convertirCoordNumVersEcran(champignon["position"])
            if not self.__surEcran(centre, tailleCase):
                continue
            graine = champignon["graine"]
            for k in range(3 + graine % 3):
                dx = ((graine >> (k * 3)) % 9 - 4) * tailleCase * 0.025
                dy = ((graine >> (k * 3 + 12)) % 9 - 4) * tailleCase * 0.02
                rayon = max(2, int(tailleCase * (0.022 + 0.008 * ((graine >> k) % 3))))
                pygame.draw.circle(self.__screen, (20, 60, 70), (centre[0] + dx, centre[1] + dy + rayon), max(1, rayon // 3))
                pygame.draw.circle(self.__screen, (120, 230, 255), (centre[0] + dx, centre[1] + dy), rayon)
            ajouterLueur(self.__screen, centre, tailleCase * 0.25, config.couleurChampignon, 0.6)

        # Sortie : anneau vert qui pulse
        if self.__positionSortie is not None:
            centre = self.convertirCoordNumVersEcran(self.__positionSortie)
            if self.__surEcran(centre, tailleCase):
                pulsation = 0.5 + 0.5 * math.sin(temps * 2.2)
                ouverte = etat.get("sortieOuverte", True)
                couleur = config.couleurSortie if ouverte else config.couleurSortieScellee
                pygame.draw.circle(self.__screen, [int(c * (0.75 + 0.25 * pulsation)) for c in couleur], centre, int(tailleCase * 0.3), max(1, tailleCase // 64))
                if not ouverte:  # sceau : une croix rouge sur le puits
                    bras = int(tailleCase * 0.18)
                    pygame.draw.line(self.__screen, (150, 20, 15), (centre[0] - bras, centre[1] - bras), (centre[0] + bras, centre[1] + bras), max(2, tailleCase // 40))
                    pygame.draw.line(self.__screen, (150, 20, 15), (centre[0] - bras, centre[1] + bras), (centre[0] + bras, centre[1] - bras), max(2, tailleCase // 40))
                ajouterLueur(self.__screen, centre, tailleCase * 0.45, couleur, 0.35 + 0.25 * pulsation)

        # Monstres : flash blanc quand ils sont touchés, yeux qui brillent dans le noir
        luneDeSang = (etat.get("phenomene") or (None,))[0] == "luneDeSang"
        for entite in listEntite:
            if not isinstance(entite, Ennemi) or entite.estMort() or entite.estCache() or entite.etat in ("deguise", "emergence"):
                continue
            resultat = self.__rectImage(entite)
            if resultat is None:
                continue
            image, rect = resultat
            lueur = entite.lueur()
            if lueur is not None:
                # Feu follet : un cœur blanc dans une flamme bleue qui ondule
                rayon, couleur, intensite = lueur
                t = entite.recupTempsAnimation()
                coeur = (rect.centerx + math.sin(t * 2.3) * rect.w * 0.05, rect.centery + math.sin(t * 3.1) * rect.h * 0.06)
                ajouterLueur(self.__screen, coeur, tailleCase * 0.32 * rayon / config.rayonLumiereFeuFollet, couleur, intensite)
                ajouterLueur(self.__screen, coeur, tailleCase * 0.1, (230, 245, 255), intensite)
            flash = self.__effets.flashEnnemi(entite)
            if flash > 0:
                silhouette = self.__silhouetteBlanche(image)
                silhouette.set_alpha(int(255 * flash))
                self.__screen.blit(silhouette, rect)
            if entite.estEtourdi():
                # Étoiles qui tournent au-dessus d'un monstre ébloui
                for k in range(3):
                    angle = temps * 5 + k * math.tau / 3
                    point = (rect.centerx + math.cos(angle) * rect.w * 0.3, rect.top + math.sin(angle) * rect.h * 0.08)
                    ajouterLueur(self.__screen, point, rect.w * 0.12, (255, 240, 160), 0.8)
            if entite.etat == "charme":
                # Charmé par Darren : des cœurs flottent au-dessus de lui
                for k in range(2):
                    phase = (temps * 0.8 + k * 0.5) % 1
                    point = (rect.centerx + math.sin(temps * 3 + k * 2) * rect.w * 0.15, rect.top - phase * rect.h * 0.4)
                    pygame.draw.circle(self.__screen, (255, 90, 170), (point[0] - 3, point[1]), 4)
                    pygame.draw.circle(self.__screen, (255, 90, 170), (point[0] + 3, point[1]), 4)
                    pygame.draw.polygon(self.__screen, (255, 90, 170), [(point[0] - 7, point[1] + 1), (point[0] + 7, point[1] + 1), (point[0], point[1] + 9)])
            distance = entite.getPosition().distance_to(joueur.getPosition())
            porteeYeux = config.distanceYeux + (3 if entite.name == "Rodeur" else 0) + (4 if luneDeSang else 0)  # on le sent avant de le voir
            if etat.get("instinct"):
                porteeYeux = config.porteeInstinct  # l'instinct de la survivante : elle les sent tous
            if distance > porteeYeux:
                continue
            # Les yeux s'éteignent de temps en temps (clignement) et pâlissent au loin
            clignement = (temps * 0.7 + (id(entite) % 97) / 13) % 4 < 0.12
            if clignement:
                continue
            force = 1 - distance / porteeYeux
            if entite.etat == "preparation":
                force = 1.0  # le Hurleur va crier : ses yeux s'embrasent
            yeux, couleur = YEUX.get(entite.name, (config.yeuxMonstreVert, config.couleurYeuxMonstreVert))
            if entite.etat == "charme":
                couleur = (255, 110, 200)
            elif entite.name == "Goule" and getattr(entite, "hostile", lambda: False)():
                couleur = (255, 50, 30)  # affamée ou en colère : ses yeux virent au rouge
            for fx, fy in yeux:
                oeil = (rect.x + fx * rect.w, rect.y + fy * rect.h)
                pygame.draw.circle(self.__screen, [int(c * (0.5 + 0.5 * force)) for c in couleur], oeil, max(1, rect.w // 22))
                ajouterLueur(self.__screen, oeil, rect.w * 0.22, couleur, 0.35 + 0.5 * force)

        # Coéquipiers : leur numéro au-dessus de la tête, une flèche au bord de l'écran s'ils sont loin
        self.__dessinerCoequipiers(etat)
        self.__dessinerReanimations(etat)
        self.__dessinerBulles()
        self.__dessinerSignaux(etat)
        self.__dessinerEclairsEtSouffles()
        self.__dessinerUltime(etat)
        self.__dessinerChiffres()

        # Balles incandescentes
        for entite in listEntite:
            if isinstance(entite, Bullet):
                centre = self.convertirCoordNumVersEcran(entite.getPosition())
                if entite.arme == "lanceFlammes":
                    vie = min(1.0, entite.distance / max(0.1, entite.portee))
                    ajouterLueur(self.__screen, centre, tailleCase * (0.12 + 0.2 * vie), (255, int(160 - 100 * vie), 40), 1 - vie * 0.6)
                else:
                    ajouterLueur(self.__screen, centre, tailleCase * 0.12, entite.couleur, 0.8)

        self.__effets.particules.dessiner(self.__screen, self.convertirCoordNumVersEcran, tailleCase, emissive=True)
    # endregion

    # region Interface
    def __majBarreVie(self) -> None:
        tailleFenetre = self.__screen.get_size()
        if tailleFenetre == self.__tailleFenetreBarre:
            return
        self.__tailleFenetreBarre = tailleFenetre
        largeur = int(tailleFenetre[0] * config.barreVieLargeurRel)
        ratio = self.__barreOriginale.get_height() / self.__barreOriginale.get_width()
        image = pygame.transform.scale(self.__barreOriginale, (largeur, int(largeur * ratio)))
        image.set_colorkey((63, 72, 204))
        self.__imagesBarreVie = image
        self.__police = pygame.font.SysFont(None, max(18, tailleFenetre[1] // 26))


    def __dessinerMessage(self) -> None:
        """Message au centre bas de l'écran (objectif, conseil), qui s'efface en douceur"""
        if self.__tempsMessage <= 0 or not self.__message:
            return
        largeurEcran, hauteurEcran = self.__screen.get_size()
        opacite = min(1.0, self.__tempsMessage / 0.6, (config.dureeMessage - self.__tempsMessage) / 0.25 + 0.01)
        texte = self.__police.render(self.__message, True, (235, 225, 205))
        fond = pygame.Surface((texte.get_width() + 40, texte.get_height() + 16), pygame.SRCALPHA)
        fond.fill((14, 12, 16, int(200 * opacite)))
        pygame.draw.rect(fond, (150, 112, 62, int(255 * opacite)), fond.get_rect(), 2, border_radius=6)
        texte.set_alpha(int(255 * opacite))
        position = fond.get_rect(center=(largeurEcran // 2, int(hauteurEcran * 0.74)))
        self.__screen.blit(fond, position)
        self.__screen.blit(texte, texte.get_rect(center=position.center))

    def __dessinerReanimations(self, etat: dict) -> None:
        """Joueurs à terre : cercle de réanimation et sang qui s'écoule"""
        tailleCase = self.__tailleRenduCase[0]
        for position, progression, sang in etat.get("aTerre", ()):
            centre = self.convertirCoordNumVersEcran(position)
            rayon = int(tailleCase * 0.28)
            zone = pygame.Rect(0, 0, 2 * rayon, 2 * rayon)
            zone.center = centre
            if sang <= 0:
                pygame.draw.circle(self.__screen, (90, 20, 20), centre, rayon, 2)
                continue
            pygame.draw.circle(self.__screen, (60, 15, 15), centre, rayon, 3)
            pygame.draw.arc(self.__screen, (200, 40, 40), zone, math.pi / 2, math.pi / 2 + sang * math.tau, 3)
            if progression > 0:
                interieur = zone.inflate(-10, -10)
                pygame.draw.arc(self.__screen, (130, 255, 150), interieur, math.pi / 2, math.pi / 2 + min(1.0, progression) * math.tau, 4)

    def __dessinerBulles(self) -> None:
        """Bulles de dialogue au-dessus des joueurs (les répliques de Darren)"""
        if not self.__bulles:
            return
        self.__majBarreVie()
        for joueur, texte, restant in self.__bulles.values():
            centre = self.convertirCoordNumVersEcran(joueur.getPosition())
            image = self.__police.render(texte, True, (40, 20, 40))
            cadre = image.get_rect(midbottom=(centre[0], centre[1] - int(self.__tailleRenduCase[0] * 0.35))).inflate(18, 10)
            largeur = self.__screen.get_width()
            cadre.x = max(4, min(cadre.x, largeur - cadre.w - 4))
            fond = pygame.Surface(cadre.size, pygame.SRCALPHA)
            fond.fill((255, 235, 245, int(230 * min(1.0, restant / 0.4))))
            self.__screen.blit(fond, cadre)
            pygame.draw.rect(self.__screen, (255, 120, 190), cadre, 2, border_radius=6)
            pygame.draw.polygon(self.__screen, (255, 235, 245), [(centre[0] - 6, cadre.bottom), (centre[0] + 6, cadre.bottom), (centre[0], cadre.bottom + 9)])
            self.__screen.blit(image, image.get_rect(center=cadre.center))

    def __dessinerScorePvp(self, etat: dict) -> None:
        """PvP : le tableau des scores en haut, et le compte à rebours quand on attend de revenir"""
        pvp = etat.get("pvp")
        if not pvp:
            return
        mode, scores, equipes, reapparition = pvp
        self.__majBarreVie()
        largeur, hauteur = self.__screen.get_size()
        noms = etat.get("noms") or []
        objectif = config.killsVictoirePvp.get(mode, 0)
        if mode == "equipes":
            totaux = [sum(s for i, s in enumerate(scores) if i % 2 == e) for e in (0, 1)]
            morceaux = [(f"{config.nomsEquipes[e]}  {totaux[e]}", config.couleursEquipes[e]) for e in (0, 1)]
        else:
            ordre = sorted(range(len(scores)), key=lambda i: -scores[i])
            morceaux = [(f"{noms[i] if i < len(noms) else f'J{i + 1}'}  {scores[i]}",
                         config.couleursJoueurs[i % len(config.couleursJoueurs)]) for i in ordre]
        images = [self.__police.render(texte, True, couleur) for texte, couleur in morceaux]
        separateur = self.__police.render("   |   ", True, (150, 140, 130))
        total = sum(i.get_width() for i in images) + separateur.get_width() * (len(images) - 1)
        fond = pygame.Surface((total + 40, images[0].get_height() + 34), pygame.SRCALPHA)
        fond.fill((14, 12, 16, 200))
        pygame.draw.rect(fond, (150, 112, 62), fond.get_rect(), 2, border_radius=6)
        x = (largeur - total) // 2
        self.__screen.blit(fond, (x - 20, 6))
        for k, image in enumerate(images):
            if k:
                self.__screen.blit(separateur, (x, 12))
                x += separateur.get_width()
            self.__screen.blit(image, (x, 12))
            x += image.get_width()
        legende = self.__police.render(f"{config.nomsModes[mode]} - premier à {objectif}", True, (190, 180, 165))
        self.__screen.blit(legende, legende.get_rect(midtop=(largeur // 2, 14 + images[0].get_height())))
        if reapparition > 0:
            texte = self.__policeTitreReapparition().render(f"Retour dans {math.ceil(reapparition)}...", True, (255, 220, 200))
            self.__screen.blit(texte, texte.get_rect(center=(largeur // 2, int(hauteur * 0.4))))

    def __policeTitreReapparition(self):
        if self.__policeReapparition is None:
            self.__policeReapparition = pygame.font.SysFont(None, 64)
        return self.__policeReapparition

    def __dessinerChiffres(self) -> None:
        """Dégâts infligés : le chiffre saute, monte et s'efface"""
        if not self.__chiffres:
            return
        if self.__policeChiffres is None:
            self.__policeChiffres = pygame.font.SysFont(None, max(22, int(self.__tailleRenduCase[0] * 0.28)), bold=True)
        for position, texte, couleur, restant, taille in self.__chiffres:
            age = config.dureeChiffresDegats - restant
            rebond = 1 + 0.3 * max(0.0, 1 - age / 0.12)  # il « saute » en apparaissant
            image = self.__policeChiffres.render(texte, True, couleur)
            contour = self.__policeChiffres.render(texte, True, (15, 8, 8))
            echelle = taille * rebond
            if abs(echelle - 1) > 0.05:
                image = pygame.transform.smoothscale_by(image, echelle)
                contour = pygame.transform.smoothscale_by(contour, echelle)
            opacite = int(255 * min(1.0, restant / 0.35))
            image.set_alpha(opacite)
            contour.set_alpha(opacite)
            centre = self.convertirCoordNumVersEcran(position)
            for dx, dy in ((-2, 0), (2, 0), (0, -2), (0, 2)):
                self.__screen.blit(contour, contour.get_rect(center=(centre[0] + dx, centre[1] + dy)))
            self.__screen.blit(image, image.get_rect(center=centre))

    def __dessinerSignaux(self, etat: dict) -> None:
        """Signaux d'équipe : losange pulsant à l'endroit marqué, flèche au bord de l'écran s'il est loin"""
        if not self.__signaux:
            return
        self.__majBarreVie()
        joueurs = etat.get("joueurs") or []
        largeur, hauteur = self.__screen.get_size()
        centreEcran = pygame.Vector2(largeur / 2, hauteur / 2)
        tailleCase = self.__tailleRenduCase[0]
        for joueur, position, genre, texte, restant in self.__signaux:
            index = next((i for i, autre in enumerate(joueurs) if autre is joueur), 0)
            couleur = (255, 80, 60) if genre == "monstre" else config.couleursJoueurs[index % len(config.couleursJoueurs)]
            opacite = min(1.0, restant / 0.5)
            age = config.dureeSignal - restant
            point = pygame.Vector2(self.convertirCoordNumVersEcran(position))
            if 0 <= point.x <= largeur and 0 <= point.y <= hauteur:
                # Onde qui s'élargit au moment du signal, puis losange qui flotte
                if age < 0.6:
                    rayon = int(tailleCase * (0.15 + age * 0.9))
                    pygame.draw.circle(self.__screen, couleur, point, rayon, max(1, int(3 * (1 - age / 0.6)) + 1))
                taille = tailleCase * (0.11 + 0.02 * math.sin(age * 8))
                haut = point - pygame.Vector2(0, tailleCase * (0.32 + 0.04 * math.sin(age * 4)))
                losange = [haut + pygame.Vector2(0, -taille), haut + pygame.Vector2(taille * 0.7, 0),
                           haut + pygame.Vector2(0, taille), haut + pygame.Vector2(-taille * 0.7, 0)]
                ajouterLueur(self.__screen, haut, taille * 2.2, couleur, 0.5 * opacite)
                pygame.draw.polygon(self.__screen, couleur, losange)
                pygame.draw.polygon(self.__screen, (20, 15, 20), losange, 2)
                image = self.__police.render(texte, True, couleur)
                image.set_alpha(int(255 * opacite))
                self.__screen.blit(image, image.get_rect(midbottom=(haut.x, haut.y - taille - 2)))
            else:
                direction = point - centreEcran
                echelle = min((largeur / 2 - 40) / max(1e-6, abs(direction.x)), (hauteur / 2 - 40) / max(1e-6, abs(direction.y)))
                bord = centreEcran + direction * echelle
                bord.y = min(bord.y, hauteur * 0.76)
                pointe = direction.normalize() * 12
                pygame.draw.polygon(self.__screen, couleur, [bord + pointe, bord + pointe.rotate(120), bord + pointe.rotate(-120)])
                image = self.__police.render(texte, True, couleur)
                self.__screen.blit(image, image.get_rect(center=bord - pointe * 2.4))

    def __dessinerBoss(self, boss) -> None:
        """Barre de vie du Gardien en haut de l'écran"""
        if boss is None:
            return
        self.__majBarreVie()
        largeurEcran, hauteurEcran = self.__screen.get_size()
        largeur = int(largeurEcran * 0.5)
        barre = pygame.Rect(0, 0, largeur, 14)
        barre.midtop = (largeurEcran // 2, int(hauteurEcran * 0.17))
        cadre = barre.inflate(10, 10)
        pygame.draw.rect(self.__screen, (14, 12, 16), cadre, border_radius=4)
        pygame.draw.rect(self.__screen, (150, 112, 62), cadre, 2, border_radius=4)
        remplie = barre.copy()
        remplie.w = int(largeur * boss.health / boss.healthMax)
        pygame.draw.rect(self.__screen, (200, 40, 220) if boss.health > boss.healthMax * 0.25 else (255, 40, 60), remplie)
        texte = self.__police.render("LE GARDIEN", True, (230, 190, 240))
        self.__screen.blit(texte, texte.get_rect(midbottom=(barre.centerx, barre.top - 4)))

    def __dessinerFragment(self) -> None:
        """Page du journal trouvée : le texte s'affiche sur un parchemin"""
        if self.__fragment is None:
            return
        titre, texte, restant = self.__fragment
        largeurEcran, hauteurEcran = self.__screen.get_size()
        opacite = min(1.0, restant / 0.6, (config.dureeLectureFragment - restant) / 0.4 + 0.05)
        police = pygame.font.SysFont(None, max(24, hauteurEcran // 26))
        # Retour à la ligne
        mots, lignes, ligne = texte.split(), [], ""
        for mot in mots:
            essai = (ligne + " " + mot).strip()
            if police.size(essai)[0] > largeurEcran * 0.5:
                lignes.append(ligne)
                ligne = mot
            else:
                ligne = essai
        lignes.append(ligne)
        hauteurLigne = police.get_linesize()
        cadre = pygame.Rect(0, 0, int(largeurEcran * 0.56), hauteurLigne * (len(lignes) + 2) + 20)
        cadre.center = (largeurEcran // 2, int(hauteurEcran * 0.4))
        fond = pygame.Surface(cadre.size, pygame.SRCALPHA)
        fond.fill((215, 200, 165, int(235 * opacite)))
        self.__screen.blit(fond, cadre)
        pygame.draw.rect(self.__screen, [int(c * opacite) for c in config.couleurFragment], cadre, 3)
        image = police.render(titre, True, (90, 50, 120))
        image.set_alpha(int(255 * opacite))
        self.__screen.blit(image, image.get_rect(midtop=(cadre.centerx, cadre.top + 10)))
        for k, ligne in enumerate(lignes):
            image = police.render(ligne, True, (50, 35, 25))
            image.set_alpha(int(255 * opacite))
            self.__screen.blit(image, image.get_rect(midtop=(cadre.centerx, cadre.top + 14 + hauteurLigne * (k + 1))))

    def __dessinerPhenomene(self, etat: dict) -> None:
        """Bandeau en haut de l'écran pendant un phénomène : son nom et le temps qui reste"""
        nom, progression, restant = etat.get("phenomene") or (None, 1.0, 0.0)
        if not nom:
            return
        largeurEcran, hauteurEcran = self.__screen.get_size()
        if self.__policeGrande is None or self.__policeGrande.get_height() != max(28, hauteurEcran // 14):
            self.__policeGrande = pygame.font.SysFont(None, max(28, hauteurEcran // 14))
        couleurs = {"panne": (200, 200, 220), "luneDeSang": (255, 60, 50), "vertige": (200, 120, 255),
                    "brume": (170, 185, 200), "seisme": (230, 160, 80), "horde": (255, 80, 90), "aubaine": (240, 210, 110)}
        couleur = couleurs.get(nom, (230, 220, 200))
        ecoule = restant / max(1e-6, 1 - progression) * progression if progression < 1 else 0.0
        opacite = max(0.0, min(1.0, ecoule / 0.3 + 0.2, restant / 0.5))
        temps = etat.get("temps", 0.0)
        texte = self.__policeGrande.render(config.titresPhenomenes.get(nom, nom.upper()), True, couleur)
        texte.set_alpha(int(255 * opacite * (0.8 + 0.2 * math.sin(temps * 6))))
        centre = (largeurEcran // 2 + (int(math.sin(temps * 40) * 3) if nom == "seisme" else 0), int(hauteurEcran * 0.09))
        self.__screen.blit(texte, texte.get_rect(center=centre))
        # Jauge du temps restant
        largeur = int(largeurEcran * 0.22)
        barre = pygame.Rect(0, 0, largeur, 4)
        barre.center = (largeurEcran // 2, centre[1] + texte.get_height() // 2 + 8)
        pygame.draw.rect(self.__screen, (40, 36, 34), barre)
        barre.w = int(largeur * (1 - progression))
        pygame.draw.rect(self.__screen, [int(c * opacite) for c in couleur], barre)

    # endregion

    def dessiner(self, listEntite: list[Entite], etat: dict = None,
                 dessinerGrille: bool = True,
                 dessinerEntite: bool = True,
                 dessinerOmbre: bool = True,
                 dessinerBarreVie: bool = True) -> None:
        """
        Dessine l'ensemble de la fenêtre de jeu
        :param listEntite: Entités à dessiner (le joueur en premier)
        :param etat: état de la lampe et de la carte (voir GameController.etatRendu)
        """
        etat = etat or {}
        temps = etat.get("temps", 0.0)
        player: Player = listEntite[0]
        tailleCase = self.__tailleRenduCase[0]
        phenomene = (etat.get("phenomene") or (None,))[0]
        if phenomene == "vertige":
            # Le monde tangue
            self.__position = self.__camera.recupPosition() + pygame.Vector2(math.sin(temps * 1.9) * 0.22, math.sin(temps * 1.3 + 1) * 0.16)

        if dessinerGrille:
            self.dessinerGrille()
            for entite in listEntite:
                # Le lance-flammes noircit le sol là où passent les flammes
                if isinstance(entite, Bullet) and entite.arme == "lanceFlammes" and random.random() < config.chanceBrulure:
                    self.traces.brulure(entite.getPosition())
            self.traces.dessiner(self.__screen, self.convertirCoordNumVersEcran, tailleCase)
            self.__dessinerSortie(temps)
        if dessinerEntite:
            self.__effets.particules.dessiner(self.__screen, self.convertirCoordNumVersEcran, tailleCase, emissive=False)
            self.dessinerListeEntite(listEntite)
        if dessinerOmbre and not config.debug:
            self.__construireLumiere(player, etat, temps)
        if dessinerEntite:
            self.__dessinerEmissifs(listEntite, temps, etat)
        if config.debug and etat.get("polygoneLampe"):
            pygame.draw.polygon(self.__screen, (0, 255, 255), [self.convertirCoordNumVersEcran(p) for p in etat["polygoneLampe"]], 2)

        if dessinerOmbre:
            aberration = max(self.__effets.aberration(), 0.5 + 0.3 * math.sin(temps * 3) if phenomene == "vertige" else 0.0)
            self.__postTraitement.appliquer(self.__screen, player.health / player.healthMax, temps, aberration)
        if dessinerBarreVie:
            self.__majBarreVie()
            self.__hud.dessiner(self.__screen, player, etat)
            self.__dessinerMessage()
            self.__dessinerPhenomene(etat)
            self.__dessinerBoss(etat.get("boss"))
            self.__dessinerFragment()
            self.__dessinerScorePvp(etat)
            self.carte.dessiner(self.__screen, self.__grille, etat.get("memoire"), etat.get("tousLesJoueurs") or [player],
                                etat.get("indexLocal", 0), self.__signaux, self.__positionSortie, etat.get("items", ()),
                                temps, etat.get("titreCarte", ""))

    def changerScreen(self, screen: pygame.Surface) -> None:
        """Nouvelle surface d'affichage (fenêtre redimensionnée, plein écran)"""
        self.__screen = screen
        self.updateTailleFenetre()

    def updateTailleFenetre(self) -> None:
        """Actualise les éléments graphiques lorsque les dimensions de la fenêtre changent"""
        self.__calculerEchelleAffichage()
        self.__tuiles.preparer(self.__tailleRenduCase)
        self.__cacheImagesEntites.clear()
        self.__cacheSurfaces.clear()
        self.__tailleFenetreBarre = None
