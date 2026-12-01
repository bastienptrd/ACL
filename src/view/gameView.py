import math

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
        self.__fragment = None
        self.__position = self.__camera.recupPosition()

    def mettreAJour(self, dt: float, cible: pygame.Vector2, mouvement: pygame.Vector2,
                    polygoneLampe: list = (), intensiteLampe: float = 0.0, objets: list = ()) -> None:
        """Fait avancer la caméra, les particules et les effets d'écran"""
        self.__camera.suivre(cible, mouvement, dt)
        self.__position = self.__camera.recupPosition()
        self.__tempsFonduRouge = max(0.0, self.__tempsFonduRouge - dt)
        self.__effets.mettreAJour(dt)
        self.__effets.emettrePoussiere(dt, list(polygoneLampe), intensiteLampe)
        self.__effets.emettreFusees(dt, objets)
        self.__tempsFlashEcran = max(0.0, self.__tempsFlashEcran - dt)
        self.__tempsMessage = max(0.0, self.__tempsMessage - dt)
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
                if estBloquant(case):
                    faceVisible = j + 1 < len(self.__grille[0]) and not estBloquant(self.__grille[i][j + 1])
                    image = self.__tuiles.mur(1 if (i + j) % 4 == 0 else 0, faceVisible)
                else:
                    image = self.__tuiles.sol(self.__masquesSol[i][j])
                self.__screen.blit(image, self.convertirCoordNumVersEcran((i, j)))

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
        for index, joueur in enumerate(joueurs):
            couleur = config.couleursJoueurs[index % len(config.couleursJoueurs)]
            if joueur.estMort():
                couleur = (110, 100, 100)
            texte = self.__police.render(f"J{index + 1}" + (" (à terre)" if joueur.estMort() else ""), True, couleur)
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

    def dessinerBarreDeVie(self, vie: int, vieMax: int) -> None:
        """Affiche la barre de vie correspondant à la vie restante"""
        if vie <= 0:
            return
        self.__majBarreVie()
        largeurEcran, hauteurEcran = self.__screen.get_size()
        largeur, hauteur = self.__imagesBarreVie.get_size()
        x = int(largeurEcran - largeur - largeurEcran * config.barreVieMargeRel[0])
        y = int(hauteurEcran - hauteur - hauteurEcran * config.barreVieMargeRel[1])
        marge = int(largeur * 8 / 300)
        decalageY = int(largeur * 10 / 300)
        xInt, yInt = x + marge, y + decalageY
        largeurInt, hauteurInt = largeur - marge, hauteur - 2 * decalageY
        pygame.draw.rect(self.__screen, (60, 20, 20), (xInt, yInt, largeurInt, hauteurInt))
        ratio = vie / vieMax
        couleur = (int(200 * (1 - ratio) + 40 * ratio), int(30 + 150 * ratio), 30)
        pygame.draw.rect(self.__screen, couleur, (xInt, yInt, int(largeurInt * ratio), hauteurInt))
        self.__screen.blit(self.__imagesBarreVie, (x, y))

    def __icone(self, centre, rayon, couleur, lettre: str, compte: str | None, progression: float = 1.0, actif: bool = True) -> None:
        """Pastille de pouvoir : touche, nombre restant, et arc de recharge"""
        pygame.draw.circle(self.__screen, (35, 33, 32), centre, rayon)
        pygame.draw.circle(self.__screen, couleur if actif else (70, 66, 62), centre, rayon, 2)
        if progression < 1:
            zone = pygame.Rect(0, 0, 2 * rayon, 2 * rayon)
            zone.center = centre
            pygame.draw.arc(self.__screen, couleur, zone, math.pi / 2, math.pi / 2 + progression * math.tau, 3)
        texte = self.__police.render(lettre, True, couleur if actif else (110, 105, 100))
        self.__screen.blit(texte, texte.get_rect(center=centre))
        if compte is not None:
            petit = self.__police.render(compte, True, (220, 210, 190))
            self.__screen.blit(petit, (centre[0] + rayon * 0.6, centre[1] + rayon * 0.3))

    def __dessinerPouvoirs(self, joueur: Player) -> None:
        """Endurance, pouvoirs (flash, fusées, leurres) et clé"""
        largeurEcran, hauteurEcran = self.__screen.get_size()
        rayon = max(14, hauteurEcran // 30)
        y = hauteurEcran - int(hauteurEcran * 0.03) - rayon - 4
        x = int(largeurEcran * 0.02) + hauteurEcran // 8 + 110

        # Endurance : fine barre au-dessus des pouvoirs
        largeurBarre = rayon * 9
        barre = pygame.Rect(x - rayon, y - rayon - 16, largeurBarre, 6)
        pygame.draw.rect(self.__screen, (35, 33, 32), barre)
        remplissage = barre.copy()
        remplissage.w = int(barre.w * min(1.0, joueur.endurance / max(1.0, joueur.enduranceMax)))
        pygame.draw.rect(self.__screen, (150, 70, 60) if joueur.estEssouffle() else (190, 190, 150), remplissage)

        def touche(action):
            return pygame.key.name(config.touches[action]).upper()[:3]

        progressionFlash = 1 - joueur.rechargeFlash / config.rechargeFlash
        self.__icone((x, y), rayon, (240, 240, 255), touche("Flash"), None, progressionFlash, joueur.peutFlasher())
        self.__icone((x + rayon * 3, y), rayon, (255, 90, 60), touche("Fusee"), str(joueur.fusees), actif=joueur.fusees > 0)
        self.__icone((x + rayon * 6, y), rayon, (230, 190, 80), touche("Leurre"), str(joueur.leurres), actif=joueur.leurres > 0)

        # Clé
        cle = (x + rayon * 9, y)
        couleur = config.couleurCle if joueur.aCle else (60, 56, 52)
        pygame.draw.circle(self.__screen, couleur, (cle[0] - rayon * 0.3, cle[1]), rayon * 0.35, 3)
        pygame.draw.line(self.__screen, couleur, (cle[0], cle[1]), (cle[0] + rayon * 0.7, cle[1]), 3)
        pygame.draw.line(self.__screen, couleur, (cle[0] + rayon * 0.5, cle[1]), (cle[0] + rayon * 0.5, cle[1] + rayon * 0.3), 2)

        # Pouvoir de classe
        infos = config.classes[joueur.classe]
        centre = (x + rayon * 12, y)
        progression = 1 - joueur.rechargePouvoir / infos["recharge"] if infos["recharge"] else 1
        if joueur.tempsPouvoir > 0:
            ajouterLueur(self.__screen, centre, rayon * 2.2, infos["couleur"], 0.6)
        self.__icone(centre, int(rayon * 1.2), infos["couleur"], touche("Pouvoir"), None, progression, joueur.peutUtiliserPouvoir())
        nom = self.__police.render(infos["nom"], True, infos["couleur"])
        self.__screen.blit(nom, nom.get_rect(midbottom=(centre[0], centre[1] - rayon * 1.3)))

    def __dessinerMessage(self) -> None:
        """Message au centre bas de l'écran (objectif, conseil), qui s'efface en douceur"""
        if self.__tempsMessage <= 0 or not self.__message:
            return
        largeurEcran, hauteurEcran = self.__screen.get_size()
        opacite = min(1.0, self.__tempsMessage / 0.6, (config.dureeMessage - self.__tempsMessage) / 0.25 + 0.01)
        texte = self.__police.render(self.__message, True, (235, 225, 205))
        fond = pygame.Surface((texte.get_width() + 30, texte.get_height() + 14), pygame.SRCALPHA)
        fond.fill((0, 0, 0, int(150 * opacite)))
        texte.set_alpha(int(255 * opacite))
        position = fond.get_rect(center=(largeurEcran // 2, int(hauteurEcran * 0.78)))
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

    def __dessinerBoss(self, boss) -> None:
        """Barre de vie du Gardien en haut de l'écran"""
        if boss is None:
            return
        self.__majBarreVie()
        largeurEcran, hauteurEcran = self.__screen.get_size()
        largeur = int(largeurEcran * 0.5)
        barre = pygame.Rect(0, 0, largeur, 14)
        barre.midtop = (largeurEcran // 2, int(hauteurEcran * 0.17))
        pygame.draw.rect(self.__screen, (30, 10, 30), barre.inflate(6, 6))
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

    def __dessinerMunitions(self, joueur: Player) -> None:
        """Barillet en bas à gauche : balles chargées, réserve et progression du rechargement"""
        self.__majBarreVie()
        largeurEcran, hauteurEcran = self.__screen.get_size()
        rayon = max(18, hauteurEcran // 16)
        centre = (int(largeurEcran * 0.02) + rayon + 4, hauteurEcran - int(hauteurEcran * 0.03) - rayon - 4)
        pygame.draw.circle(self.__screen, (40, 38, 36), centre, rayon)
        pygame.draw.circle(self.__screen, (110, 100, 90), centre, rayon, 2)
        arme = joueur.arme()
        capacite = arme["capacite"]
        if 0 < capacite <= 8:
            # Barillet : une alvéole par balle
            for k in range(capacite):
                angle = -math.pi / 2 + k * math.tau / capacite
                point = (centre[0] + math.cos(angle) * rayon * 0.58, centre[1] + math.sin(angle) * rayon * 0.58)
                if k < joueur.munition_barillet:
                    pygame.draw.circle(self.__screen, arme["couleur"], point, rayon * 0.22)
                    pygame.draw.circle(self.__screen, (120, 90, 40), point, rayon * 0.1)
                else:
                    pygame.draw.circle(self.__screen, (15, 15, 15), point, rayon * 0.22)
        elif capacite > 8:
            # Grand chargeur : une jauge circulaire et le nombre de coups
            zone = pygame.Rect(0, 0, int(rayon * 1.5), int(rayon * 1.5))
            zone.center = centre
            pygame.draw.arc(self.__screen, arme["couleur"], zone, math.pi / 2,
                            math.pi / 2 + joueur.munition_barillet / capacite * math.tau, max(3, rayon // 5))
            nombre = self.__police.render(str(joueur.munition_barillet), True, arme["couleur"])
            self.__screen.blit(nombre, nombre.get_rect(center=centre))
        else:
            pygame.draw.circle(self.__screen, arme["couleur"], centre, rayon * 0.45, 3)  # poings
        nomArme = self.__police.render(arme["nom"], True, (220, 210, 190))
        self.__screen.blit(nomArme, nomArme.get_rect(midbottom=(centre[0], centre[1] - rayon - 4)))
        if joueur.enRecharge():
            zone = pygame.Rect(0, 0, 2 * rayon + 10, 2 * rayon + 10)
            zone.center = centre
            pygame.draw.arc(self.__screen, (230, 220, 160), zone, math.pi / 2,
                            math.pi / 2 + joueur.progressionRecharge() * math.tau, 4)
        if capacite > 0:
            texte = self.__police.render(f"x {joueur.munition_total}", True, (200, 190, 170))
            self.__screen.blit(texte, (centre[0] + rayon + 10, centre[1] - texte.get_height() // 2))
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
            self.dessinerBarreDeVie(player.health, player.healthMax)
            self.__dessinerMunitions(player)
            self.__dessinerPouvoirs(player)
            self.__dessinerMessage()
            self.__dessinerPhenomene(etat)
            self.__dessinerBoss(etat.get("boss"))
            self.__dessinerFragment()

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
