import random

import sprites
from model.Character import *
from model.chemin import CartesDistances, distanceDepuis, prochaineCase
from model.Entite import chargerImage
from model.visibilite import estBloquant

# États de l'IA des monstres
ERRANCE, TRAQUE, ENQUETE, FUITE, FIGE, PREPARATION, CHARGE, GARDE = (
    "errance", "traque", "enquete", "fuite", "fige", "preparation", "charge", "garde")
DEGUISE, SOUS_TERRE, EMERGENCE = "deguise", "sousTerre", "emergence"
CHARME, CHASSE, REPAS = "charme", "chasse", "repas"


class ContexteIA:
    """Ce que les monstres savent du monde pour décider où aller"""

    def __init__(self, joueur, grille, cartes: CartesDistances, eclaire=None, lampeEteinte: bool = False,
                 bruits: list = (), fusees: list = (), monstres: list = (), cadavres: list = ()) -> None:
        """
        :param eclaire: fonction(position) -> True si la position est éclairée (lampe ou fusée)
        :param bruits: bruits récents : liste de (position, rayon)
        :param fusees: positions des fusées allumées
        """
        self.joueur = joueur
        self.grille = grille
        self.cartes = cartes
        self.eclaire = eclaire or (lambda position: False)
        self.lampeEteinte = lampeEteinte
        self.bruits = list(bruits)
        self.fusees = list(fusees)
        self.monstres = monstres  # les monstres vivants : proies, prédateurs, congénères
        self.cadavres = cadavres  # positions des cadavres (les goules s'en nourrissent)


def case(position) -> tuple[int, int]:
    return int(position[0]), int(position[1])


class Ennemi(Character):
    ouie = 0.0  # multiplicateur des rayons de bruit (0 : sourd)

    def __init__(self, name: str, health: int, speed: float, position: pygame.Vector2, chemins_images: list,
                 imageMort_path: str, collisionRect: pygame.rect.Rect, direction: pygame.Vector2, degatAttaque: int,
                 tempsEntreDeuxAttaque: float, dinstanceVue: float):
        """
        :param chemins_images: chemins des images d'animation, ou images déjà dessinées (pygame.Surface)
        """
        super().__init__(name, health, speed, position, imageMort_path, collisionRect, direction)
        self.imageMort_path = imageMort_path
        self.degatAttaque = degatAttaque
        self.tempsEntreDeuxAttaque = tempsEntreDeuxAttaque
        self.distanceVue = dinstanceVue
        self.__tempsAvantAttaque = 0.0  # temps de jeu restant avant de pouvoir attaquer à nouveau
        self.recul = pygame.Vector2()  # vitesse de recul après un tir (cases par seconde)
        self.__tempsAnimation = 0.0

        # IA
        self.etat = ERRANCE
        self.tempsEtourdi = 0.0
        self.tempsPeur = 0.0
        self.cibleErrance = None
        self.tempsErrance = 0.0
        self.cibleEnquete = None
        self.aleatoire = random.Random(int(position[0] * 1000 + position[1] * 7))
        self.__signaux: list[str] = []  # ce qui vient d'arriver au monstre (dévoilé, surgi...), lu par le jeu
        self.tempsCharme = 0.0
        self.charmeur = None  # joueur qui l'a charmé (Darren)
        self.tempsBrulure = 0.0
        self.__brulure = 0.0  # dégâts de brûlure en attente (moins d'un point)

        # Images redimensionnées une seule fois (avant : à chaque image affichée)
        self.images = [
            pygame.transform.scale(chemin if isinstance(chemin, pygame.Surface) else chargerImage(chemin),
                                   config.tailleCharacter)
            for chemin in chemins_images
        ]

    def mettreAJour(self, dt: float) -> None:
        """
        Fait avancer les minuteurs du monstre (animation, attaque, étourdissement, peur)
        :param dt: temps de jeu écoulé (en secondes)
        """
        if not self.estEtourdi():
            self.__tempsAnimation += dt
        self.__tempsAvantAttaque = max(0.0, self.__tempsAvantAttaque - dt)
        self.tempsEtourdi = max(0.0, self.tempsEtourdi - dt)
        self.tempsPeur = max(0.0, self.tempsPeur - dt)
        self.tempsErrance += dt
        self.tempsCharme = max(0.0, self.tempsCharme - dt)
        if self.tempsCharme <= 0:
            self.charmeur = None
        self.recul *= math.exp(-config.amortissementRecul * dt)
        if self.recul.length_squared() < 1e-4:
            self.recul = pygame.Vector2()

    def recupTempsAnimation(self) -> float:
        return self.__tempsAnimation

    def definirTempsAnimation(self, temps: float) -> None:
        """Réseau : le client reprend l'animation calculée par l'hôte"""
        self.__tempsAnimation = float(temps)

    def repousser(self, direction: pygame.Vector2, force: float) -> None:
        if direction.length_squared() > 0:
            self.recul = pygame.Vector2(direction).normalize() * force

    def figeParLaLumiere(self) -> bool:
        """True si le monstre ne peut pas bouger quand la lampe l'éclaire"""
        return False

    # region Charme et brûlure
    immuniseCharme = False

    def charmer(self, joueur, duree: float) -> bool:
        if self.immuniseCharme or self.health <= 0:
            return False
        self.tempsCharme, self.charmeur = duree, joueur
        return True

    def estCharme(self) -> bool:
        return self.tempsCharme > 0

    def bruler(self, duree: float) -> None:
        self.tempsBrulure = max(self.tempsBrulure, duree)

    def degatsBrulure(self, dt: float) -> int:
        """Dégâts de brûlure à infliger cette image (entiers, le reste est gardé pour plus tard)"""
        if self.tempsBrulure <= 0:
            return 0
        self.tempsBrulure -= dt
        self.__brulure += config.degatsBrulure * dt
        degats = int(self.__brulure)
        self.__brulure -= degats
        return degats

    def chasse(self, autre: "Ennemi") -> bool:
        """True si ce monstre s'en prend à cet autre monstre quand il le touche"""
        if self.estCharme():
            return not autre.estCharme() and not isinstance(autre, Etranger)
        return False
    # endregion

    # region Particularités (redéfinies par certains monstres)
    def estCache(self) -> bool:
        """True si le monstre est invisible (sous terre...) : ni image, ni yeux, ni flash"""
        return False

    def estTouchable(self) -> bool:
        """False si les balles le traversent"""
        return not self.estCache()

    def estSilencieux(self) -> bool:
        """True si on ne doit pas l'entendre (une mimique déguisée ne se trahit pas)"""
        return False

    def traverseMurs(self) -> bool:
        return False

    def lueur(self) -> tuple[float, tuple, float] | None:
        """Lumière émise par le monstre : (rayon en cases, couleur, intensité), ou None"""
        return None

    def signaler(self, signal: str) -> None:
        self.__signaux.append(signal)

    def consommerSignaux(self) -> list[str]:
        signaux, self.__signaux = self.__signaux, []
        return signaux
    # endregion

    # region Étourdissement et peur
    def etourdir(self, duree: float) -> None:
        self.tempsEtourdi = max(self.tempsEtourdi, duree)

    def estEtourdi(self) -> bool:
        return self.tempsEtourdi > 0

    def effrayer(self, duree: float) -> None:
        self.tempsPeur = max(self.tempsPeur, duree)
    # endregion

    def recupererImage(self):
        if self.health <= 0:
            return super().recupererImage()

        numeroImage = int(self.__tempsAnimation / config.dureeImageEnnemi) % len(self.images)
        return self.images[numeroImage]

    def voit(self, other: Entite, grille: list[list[int]]) -> bool:
        """
        :param other: Deuxieme character
        :param grille: Obstacle
        :return: Booléen correspondant à la non-présence d'obstacle entre les deux character
        """
        if getattr(other, "estInvisible", None) and other.estInvisible():
            return False  # l'Ombre a disparu
        distanceOther = self.getPosition().distance_to(other.getPosition())
        if distanceOther >= self.distanceVue:
            return False  # trop loin : inutile de lancer le rayon
        distance, x, y = self.jeterRayon(grille, other.getPosition())
        return distance > distanceOther

    def peutAttaquer(self) -> bool:
        """
        :return: booléen correspondant à la capacité à attaquer
        """
        return self.__tempsAvantAttaque <= 0 and not self.estEtourdi()

    def attaqueAutorisee(self, contexte: ContexteIA) -> bool:
        """Certains monstres n'attaquent que dans certaines conditions (voir le Rôdeur)"""
        return True

    def attaque(self, other: Character) -> bool:
        """
        :param other: Character destinataire de l'attaque
        :return: Booléen correspondant a l'execution de l'attaque
        """
        if self.peutAttaquer():
            other.subirDegats(self.degatAttaque)
            self.__tempsAvantAttaque = self.tempsEntreDeuxAttaque
            return True
        return False

    def move(self, direction: pygame.Vector2, dt: float) -> None:
        """
        :param direction: direction du déplacement
        :param dt: temps écoulé depuis la dernière frame
        """
        self.setPosition(self.getPosition() + direction * self.speed * dt)

    # region IA
    def decider(self, contexte: ContexteIA, dt: float) -> tuple[pygame.Vector2, float]:
        """
        Choisit où aller cette image.
        :return: (direction normalisée ou nulle, vitesse en cases par seconde)
        """
        if self.estEtourdi():
            return pygame.Vector2(), 0.0
        if self.estCharme() and self.charmeur is not None:
            return self._comportementCharme(contexte)
        return self._comportement(contexte, dt)

    def _plusProcheMonstre(self, contexte: ContexteIA, filtre, distanceMax: float):
        meilleur, meilleureDistance = None, distanceMax
        for autre in contexte.monstres:
            if autre is self or autre.estMort() or autre.estCache() or not filtre(autre):
                continue
            distance = self.getPosition().distance_to(autre.getPosition())
            if distance < meilleureDistance:
                meilleur, meilleureDistance = autre, distance
        return meilleur

    def _comportementCharme(self, contexte: ContexteIA) -> tuple[pygame.Vector2, float]:
        """Charmé : il se bat contre les autres monstres, ou suit son charmeur"""
        self.etat = CHARME
        proie = self._plusProcheMonstre(contexte, self.chasse, 6)
        if proie is not None:
            return self._aller(contexte, proie.getPosition()), self.speed
        if self.getPosition().distance_to(self.charmeur.getPosition()) > 1.2:
            return self._aller(contexte, self.charmeur.getPosition()), self.speed
        return pygame.Vector2(), 0.0

    def _comportement(self, contexte: ContexteIA, dt: float) -> tuple[pygame.Vector2, float]:
        if self.voit(contexte.joueur, contexte.grille):
            self.etat = TRAQUE
            return self._aller(contexte, contexte.joueur.getPosition()), self.speed
        entendu = self._entend(contexte)
        if entendu is not None:
            self.etat, self.cibleEnquete = ENQUETE, entendu
        if self.etat == ENQUETE and self.cibleEnquete is not None:
            if self.getPosition().distance_to(self.cibleEnquete) < 0.4:
                self.etat, self.cibleEnquete = ERRANCE, None
            else:
                return self._aller(contexte, self.cibleEnquete), self.speed
        self.etat = ERRANCE
        return self._errer(contexte), self.speed * config.vitesseErrance

    def _aller(self, contexte: ContexteIA, cible: pygame.Vector2) -> pygame.Vector2:
        """Direction à prendre pour rejoindre la cible en suivant les couloirs"""
        cible = pygame.Vector2(cible)
        ici = case(self.getPosition())
        if ici == case(cible):
            point = cible
        else:
            suivante = prochaineCase(contexte.cartes.depuis(case(cible)), ici)
            if suivante is None:
                point = cible  # cible inaccessible : on tente la ligne droite
            else:
                point = pygame.Vector2(suivante) + pygame.Vector2(0.5, 0.5)
        ecart = point - self.getPosition()
        return ecart.normalize() if ecart.length_squared() > 1e-6 else pygame.Vector2()

    def _fuir(self, contexte: ContexteIA, danger: pygame.Vector2) -> pygame.Vector2:
        """Direction qui éloigne du danger en suivant les couloirs"""
        ici = case(self.getPosition())
        suivante = prochaineCase(contexte.cartes.depuis(case(danger)), ici, fuir=True)
        if suivante is None:
            return pygame.Vector2()
        ecart = pygame.Vector2(suivante) + pygame.Vector2(0.5, 0.5) - self.getPosition()
        return ecart.normalize() if ecart.length_squared() > 1e-6 else pygame.Vector2()

    def _errer(self, contexte: ContexteIA) -> pygame.Vector2:
        """Erre de case en case : choisit une destination proche, puis une autre"""
        ici = case(self.getPosition())
        if self.cibleErrance is None or self.cibleErrance == ici or self.tempsErrance > 8:
            champ = contexte.cartes.depuis(ici)
            choix = [(x, y) for x in range(len(champ)) for y in range(len(champ[0])) if 3 <= champ[x][y] <= 7]
            self.cibleErrance = self.aleatoire.choice(choix) if choix else None
            self.tempsErrance = 0.0
        if self.cibleErrance is None:
            return pygame.Vector2()
        return self._aller(contexte, pygame.Vector2(self.cibleErrance) + pygame.Vector2(0.5, 0.5))

    def _entend(self, contexte: ContexteIA) -> pygame.Vector2 | None:
        """Position du bruit récent le plus proche que le monstre entend, ou None"""
        if self.ouie <= 0:
            return None
        meilleur, meilleureDistance = None, float("inf")
        for position, rayon in contexte.bruits:
            distance = self.getPosition().distance_to(position)
            if distance <= rayon * self.ouie and distance < meilleureDistance:
                meilleur, meilleureDistance = pygame.Vector2(position), distance
        return meilleur

    def distanceMarche(self, contexte: ContexteIA) -> int:
        """Distance au joueur en cases, en suivant les couloirs (-1 si inaccessible)"""
        return distanceDepuis(contexte.cartes.depuis(case(contexte.joueur.getPosition())), case(self.getPosition()))
    # endregion


def rectCollision(taille: tuple[float, float]) -> pygame.rect.Rect:
    return pygame.rect.Rect(0, 0, taille[0] * config.tailleCaseRendu[0], taille[1] * config.tailleCaseRendu[1])


class Fantome(Ennemi):
    def __init__(self, position: pygame.Vector2):
        super().__init__("Fantome",
                         config.vieFantome, config.vitesseFantome, position,
                         [
                             config.fantome_img1_path,
                             config.fantome_img2_path,
                             config.fantome_img3_path
                         ], config.ennemi_imgMort_path,
                         rectCollision(config.tailleCollisionFantome),
                         pygame.Vector2(0, 1),
                         config.degatFantome, config.tempsEntreDeuxAttaqueFantome,
                         config.distanceVueFantome)

    def figeParLaLumiere(self) -> bool:
        # Le fantôme ne bouge que quand on ne le regarde pas
        return True

    def _comportement(self, contexte: ContexteIA, dt: float) -> tuple[pygame.Vector2, float]:
        if contexte.eclaire(self.getPosition()):
            self.etat = FIGE
            return pygame.Vector2(), 0.0
        return super()._comportement(contexte, dt)


class MonstreVert(Ennemi):
    ouie = config.ouieMonstreVert

    def __init__(self, position: pygame.Vector2):
        super().__init__("Monstre vert",
                         config.vieMonstreVert, config.vitesseMonstreVert, position,
                         [
                             config.monstre_vert_img1_path,
                             config.monstre_vert_img2_path,
                             config.monstre_vert_img3_path
                         ], config.ennemi_imgMort_path,
                         rectCollision(config.tailleCollisionMonstreVert),
                         pygame.Vector2(0, 1),
                         config.degatMonstreVert, config.tempsEntreDeuxAttaqueMonstreVert,
                         config.distanceVueMonstreVert)


class Rodeur(Ennemi):
    """Suit le joueur à distance dans le noir, fuit la lumière, et charge dès que la lampe s'éteint"""
    ouie = config.ouieRodeur

    def __init__(self, position: pygame.Vector2):
        super().__init__("Rodeur", config.vieRodeur, config.vitesseRodeur, position, sprites.imagesMonstre("Rodeur"),
                         config.ennemi_imgMort_path, rectCollision(config.tailleCollisionRodeur), pygame.Vector2(0, 1),
                         config.degatRodeur, config.tempsEntreDeuxAttaqueRodeur, 99)

    def attaqueAutorisee(self, contexte: ContexteIA) -> bool:
        # Il ne frappe jamais dans la lumière
        return contexte.lampeEteinte or not contexte.eclaire(self.getPosition())

    def _comportement(self, contexte: ContexteIA, dt: float) -> tuple[pygame.Vector2, float]:
        joueur = contexte.joueur.getPosition()
        if contexte.lampeEteinte:
            self.etat = CHARGE
            return self._aller(contexte, joueur), config.vitesseChargeRodeur
        if contexte.eclaire(self.getPosition()):
            self.effrayer(config.dureePeurRodeur)
        if self.tempsPeur > 0:
            self.etat = FUITE
            return self._fuir(contexte, joueur), self.speed
        distance = self.distanceMarche(contexte)
        proche, loin = config.distanceGardeRodeur
        if distance < 0 or distance > loin:
            self.etat = TRAQUE
            return self._aller(contexte, joueur), self.speed
        if distance < proche:
            self.etat = FUITE
            return self._fuir(contexte, joueur), self.speed * 0.6
        self.etat = GARDE  # il attend, tapi dans le noir
        return pygame.Vector2(), 0.0


class Hurleur(Ennemi):
    """Lent et fragile, mais s'il est éclairé il crie et attire tous les monstres sur le joueur"""

    def __init__(self, position: pygame.Vector2):
        super().__init__("Hurleur", config.vieHurleur, config.vitesseHurleur, position, sprites.imagesMonstre("Hurleur"),
                         config.ennemi_imgMort_path, rectCollision(config.tailleCollisionHurleur), pygame.Vector2(0, 1),
                         config.degatHurleur, config.tempsEntreDeuxAttaqueHurleur, config.distanceVueHurleur)
        self.tempsPreparation = 0.0
        self.rechargeCri = 0.0
        self.__criPret = False

    def mettreAJour(self, dt: float) -> None:
        super().mettreAJour(dt)
        self.rechargeCri = max(0.0, self.rechargeCri - dt)

    def etourdir(self, duree: float) -> None:
        super().etourdir(duree)
        if self.etat == PREPARATION:  # un flash interrompt le cri
            self.etat = ERRANCE
            self.rechargeCri = config.rechargeCri / 2

    def consommerCri(self) -> bool:
        """True une seule fois, quand le cri part"""
        cri, self.__criPret = self.__criPret, False
        return cri

    def _comportement(self, contexte: ContexteIA, dt: float) -> tuple[pygame.Vector2, float]:
        if self.etat == PREPARATION:
            self.tempsPreparation -= dt
            if self.tempsPreparation <= 0:
                self.__criPret = True
                self.rechargeCri = config.rechargeCri
                self.etat = TRAQUE
            return pygame.Vector2(), 0.0
        if self.rechargeCri <= 0 and contexte.eclaire(self.getPosition()) and self.voit(contexte.joueur, contexte.grille):
            self.etat = PREPARATION
            self.tempsPreparation = config.dureePreparationCri
            return pygame.Vector2(), 0.0
        return super()._comportement(contexte, dt)


class Araignee(Ennemi):
    """Rapide et fragile, chasse en meute et fuit la lumière rouge des fusées"""
    ouie = config.ouieAraignee

    def chasse(self, autre: "Ennemi") -> bool:
        return super().chasse(autre) or isinstance(autre, Rat)

    def __init__(self, position: pygame.Vector2):
        super().__init__("Araignee", config.vieAraignee, config.vitesseAraignee, position, sprites.imagesMonstre("Araignee"),
                         config.ennemi_imgMort_path, rectCollision(config.tailleCollisionAraignee), pygame.Vector2(0, 1),
                         config.degatAraignee, config.tempsEntreDeuxAttaqueAraignee, config.distanceVueAraignee)

    def _comportement(self, contexte: ContexteIA, dt: float) -> tuple[pygame.Vector2, float]:
        for fusee in contexte.fusees:
            if self.getPosition().distance_to(fusee) < config.rayonLumiereFusee * 0.9:
                self.etat = FUITE
                return self._fuir(contexte, fusee), self.speed
        return super()._comportement(contexte, dt)


class Mimique(Ennemi):
    """Se fait passer pour un objet à ramasser, et se jette sur qui s'en approche"""

    def __init__(self, position: pygame.Vector2):
        super().__init__("Mimique", config.vieMimique, config.vitesseMimique, position, sprites.imagesMonstre("Mimique"),
                         config.ennemi_imgMort_path, rectCollision(config.tailleCollisionMimique), pygame.Vector2(0, 1),
                         config.degatMimique, config.tempsEntreDeuxAttaqueMimique, config.distanceVueMimique)
        self.etat = DEGUISE
        chemin = self.aleatoire.choice([config.bandage_img_path, config.torche_img_path, config.munition_img_path])
        objet = chargerImage(chemin)
        # Les monstres sont affichés plus grands que les objets : le déguisement compense
        self.__deguisement = pygame.transform.scale(objet, (max(1, int(objet.get_width() / config.zoomPersonnage)),
                                                            max(1, int(objet.get_height() / config.zoomPersonnage))))
        self.tempsFrenesie = 0.0
        self.tempsSansProie = 0.0

    def mettreAJour(self, dt: float) -> None:
        super().mettreAJour(dt)
        self.tempsFrenesie = max(0.0, self.tempsFrenesie - dt)

    def estDeguisee(self) -> bool:
        return self.etat == DEGUISE and self.health > 0

    def estSilencieux(self) -> bool:
        return self.estDeguisee()

    def recupererImage(self):
        if self.estDeguisee():
            return self.__deguisement
        return super().recupererImage()

    def devoiler(self) -> None:
        if self.etat != DEGUISE:
            return
        self.etat = TRAQUE
        self.tempsFrenesie = config.dureeFrenesieMimique
        self.tempsSansProie = 0.0
        self.signaler("devoilee")

    def subirDegats(self, montant: int) -> None:
        super().subirDegats(montant)
        self.devoiler()  # une balle la démasque

    def etourdir(self, duree: float) -> None:
        super().etourdir(duree)
        self.devoiler()  # le flash aussi

    def _comportement(self, contexte: ContexteIA, dt: float) -> tuple[pygame.Vector2, float]:
        joueur = contexte.joueur.getPosition()
        if self.etat == DEGUISE:
            if self.getPosition().distance_to(joueur) >= config.distanceReveilMimique:
                return pygame.Vector2(), 0.0
            self.devoiler()
        if self.voit(contexte.joueur, contexte.grille):
            self.tempsSansProie = 0.0
        else:
            self.tempsSansProie += dt
            if self.tempsSansProie > config.delaiRedeguisementMimique:
                self.etat = DEGUISE  # elle reprend sa forme d'objet, là où elle est
                return pygame.Vector2(), 0.0
        direction, vitesse = super()._comportement(contexte, dt)
        if self.tempsFrenesie > 0 and self.etat == TRAQUE:
            vitesse = config.vitesseFrenesieMimique
        return direction, vitesse


def _caseLibre(grille, position) -> bool:
    x, y = case(position)
    return 0 <= x < len(grille) and 0 <= y < len(grille[0]) and not estBloquant(grille[x][y])


class _Traverseur(Ennemi):
    """Monstre qui se déplace en ligne droite, à travers les murs"""

    def _errerToutDroit(self, contexte: ContexteIA) -> pygame.Vector2:
        grille = contexte.grille
        if self.cibleErrance is None or self.getPosition().distance_to(self.cibleErrance) < 0.3 or self.tempsErrance > 10:
            libres = [(x, y) for x in range(len(grille)) for y in range(len(grille[0])) if not estBloquant(grille[x][y])]
            self.cibleErrance = pygame.Vector2(self.aleatoire.choice(libres)) + pygame.Vector2(0.5, 0.5) if libres else None
            self.tempsErrance = 0.0
        if self.cibleErrance is None:
            return pygame.Vector2()
        ecart = pygame.Vector2(self.cibleErrance) - self.getPosition()
        return ecart.normalize() if ecart.length_squared() > 1e-6 else pygame.Vector2()


class Fouisseur(_Traverseur):
    """Nage sous terre à travers les murs, surgit sous les pieds du joueur, puis replonge"""
    ouie = config.ouieFouisseur

    def __init__(self, position: pygame.Vector2):
        super().__init__("Fouisseur", config.vieFouisseur, config.vitesseFouisseur, position, sprites.imagesMonstre("Fouisseur"),
                         config.ennemi_imgMort_path, rectCollision(config.tailleCollisionFouisseur), pygame.Vector2(0, 1),
                         config.degatFouisseur, config.tempsEntreDeuxAttaqueFouisseur, 8)
        self.etat = SOUS_TERRE
        self.tempsPhase = 0.0

    def estCache(self) -> bool:
        return self.etat == SOUS_TERRE and self.health > 0

    def estTouchable(self) -> bool:
        return self.etat not in (SOUS_TERRE, EMERGENCE)

    def traverseMurs(self) -> bool:
        return self.etat == SOUS_TERRE

    def attaqueAutorisee(self, contexte: ContexteIA) -> bool:
        return self.etat not in (SOUS_TERRE, EMERGENCE)

    def _comportement(self, contexte: ContexteIA, dt: float) -> tuple[pygame.Vector2, float]:
        joueur = contexte.joueur.getPosition()
        if self.etat == EMERGENCE:
            self.tempsPhase -= dt
            if self.tempsPhase <= 0:
                self.etat = TRAQUE
                self.tempsPhase = config.dureeSurfaceFouisseur
                self.signaler("surgi")
            return pygame.Vector2(), 0.0

        if self.etat == SOUS_TERRE:
            ecart = joueur - self.getPosition()
            if ecart.length() < config.distanceSurgissement and _caseLibre(contexte.grille, self.getPosition()):
                # Il se place au centre de la case : il ne surgira jamais dans un mur
                self.setPosition(pygame.Vector2(case(self.getPosition())) + pygame.Vector2(0.5, 0.5))
                self.etat = EMERGENCE
                self.tempsPhase = config.dureeSurgissement
                self.signaler("emerge")
                return pygame.Vector2(), 0.0
            entendu = self._entend(contexte)
            if ecart.length() < 10:
                cible = joueur
            elif entendu is not None:
                cible = entendu
            else:
                return self._errerToutDroit(contexte), self.speed * 0.7
            ecart = cible - self.getPosition()
            return (ecart.normalize() if ecart.length_squared() > 1e-6 else pygame.Vector2()), self.speed

        # À la surface : il chasse un moment, puis replonge
        self.tempsPhase -= dt
        if self.tempsPhase <= 0:
            self.etat = SOUS_TERRE
            self.signaler("plonge")
            return pygame.Vector2(), 0.0
        direction, _ = super()._comportement(contexte, dt)
        return direction, config.vitesseSurfaceFouisseur


class FeuFollet(_Traverseur):
    """Lueur bleue qui flotte à travers les murs, attirée par les lampes : elle vole leur lumière"""

    def __init__(self, position: pygame.Vector2):
        super().__init__("Feu follet", config.vieFeuFollet, config.vitesseFeuFollet, position, sprites.imagesMonstre("FeuFollet"),
                         config.ennemi_imgMort_path, rectCollision(config.tailleCollisionFeuFollet), pygame.Vector2(0, 1),
                         0, 1.0, 0)
        self.lumiereVolee = 0.0  # part de pile volée (en pile entière)

    def traverseMurs(self) -> bool:
        return True

    def estTouchable(self) -> bool:
        return False  # les balles le traversent : seul le flash le dissipe

    def lueur(self) -> tuple[float, tuple, float] | None:
        if self.health <= 0:
            return None
        t = self.recupTempsAnimation()
        intensite = 0.75 + 0.2 * math.sin(t * 5.3) * math.sin(t * 1.7)
        return config.rayonLumiereFeuFollet * (1 + 0.6 * min(1.0, self.lumiereVolee)), config.couleurFeuFollet, intensite

    def attaque(self, other: Character) -> bool:
        if not super().attaque(other):
            return False
        vol = min(other.opacite, config.volFeuFollet * config.opaciteMax)
        other.opacite -= vol
        self.lumiereVolee += vol / config.opaciteMax
        self.effrayer(config.dureeFuiteFeuFollet)  # repu, il s'enfuit
        return True

    def _comportement(self, contexte: ContexteIA, dt: float) -> tuple[pygame.Vector2, float]:
        joueur = contexte.joueur.getPosition()
        ecart = joueur - self.getPosition()
        if self.tempsPeur > 0:
            self.etat = FUITE
            return (-ecart.normalize() if ecart.length_squared() > 1e-6 else pygame.Vector2()), config.vitesseFuiteFeuFollet
        if ecart.length() < config.distanceAttirance and not contexte.lampeEteinte:
            self.etat = TRAQUE
            return (ecart.normalize() if ecart.length_squared() > 1e-6 else pygame.Vector2()), self.speed
        self.etat = ERRANCE
        return self._errerToutDroit(contexte), self.speed * 0.6


class Rat(Ennemi):
    """Proie du labyrinthe : fuit la lumière et les prédateurs, n'ose mordre qu'en bande"""
    ouie = 0.5

    def __init__(self, position: pygame.Vector2):
        super().__init__("Rat", config.vieRat, config.vitesseRat, position, sprites.imagesMonstre("Rat"),
                         config.ennemi_imgMort_path, rectCollision(config.tailleCollisionRat), pygame.Vector2(0, 1),
                         config.degatRat, config.tempsEntreDeuxAttaqueRat, 4)
        self.courageux = False
        # Plus petit que les autres monstres
        self.images = [pygame.transform.scale(image, (40, 40)) for image in self.images]

    def attaqueAutorisee(self, contexte: ContexteIA) -> bool:
        return self.courageux

    def _comportement(self, contexte: ContexteIA, dt: float) -> tuple[pygame.Vector2, float]:
        joueur = contexte.joueur.getPosition()
        predateur = self._plusProcheMonstre(contexte, lambda autre: isinstance(autre, (Goule, Araignee)), 2.5)
        if predateur is not None:
            self.etat = FUITE
            return self._fuir(contexte, predateur.getPosition()), self.speed
        bande = sum(1 for autre in contexte.monstres
                    if isinstance(autre, Rat) and not autre.estMort() and autre.getPosition().distance_to(self.getPosition()) < 2)
        self.courageux = bande >= config.couragRat and not contexte.eclaire(self.getPosition())
        distance = self.getPosition().distance_to(joueur)
        if self.courageux and distance < 4:
            self.etat = TRAQUE
            return self._aller(contexte, joueur), self.speed
        if distance < 2.5 or contexte.eclaire(self.getPosition()):
            self.etat = FUITE
            return self._fuir(contexte, joueur), self.speed
        self.etat = ERRANCE
        return self._errer(contexte), self.speed * 0.4


class Goule(Ennemi):
    """
    Charognarde : dévore les cadavres et chasse les autres monstres. Elle ignore les joueurs,
    sauf si on l'attaque ou si elle meurt de faim.
    """
    ouie = 0.6

    def __init__(self, position: pygame.Vector2):
        super().__init__("Goule", config.vieGoule, config.vitesseGoule, position, sprites.imagesMonstre("Goule"),
                         config.ennemi_imgMort_path, rectCollision(config.tailleCollisionGoule), pygame.Vector2(0, 1),
                         config.degatGoule, config.tempsEntreDeuxAttaqueGoule, 6)
        self.faim = self.aleatoire.uniform(0, 20)
        self.tempsColere = 0.0
        self.cibleRepas = None

    def mettreAJour(self, dt: float) -> None:
        super().mettreAJour(dt)
        self.faim += dt
        self.tempsColere = max(0.0, self.tempsColere - dt)

    def affamee(self) -> bool:
        return self.faim > config.faimGoule

    def hostile(self) -> bool:
        return self.tempsColere > 0 or self.affamee()

    def subirDegats(self, montant: int) -> None:
        super().subirDegats(montant)
        self.tempsColere = 15.0  # on l'a attaquée : elle s'en souviendra

    def manger(self) -> None:
        self.faim = 0.0
        self.soigner(config.soinRepasGoule)

    def chasse(self, autre: Ennemi) -> bool:
        if super().chasse(autre):
            return True
        if isinstance(autre, (Goule, Gardien, Etranger)) or autre.estCharme():
            return False
        return isinstance(autre, Rat) or self.faim > 25 or autre.health < autre.healthMax * 0.5

    def attaqueAutorisee(self, contexte: ContexteIA) -> bool:
        return self.hostile()

    def _comportement(self, contexte: ContexteIA, dt: float) -> tuple[pygame.Vector2, float]:
        if self.hostile() and self.voit(contexte.joueur, contexte.grille):
            self.etat = TRAQUE
            return self._aller(contexte, contexte.joueur.getPosition()), self.speed * (1.25 if self.affamee() else 1)
        # Un cadavre à portée : festin
        cadavres = [pygame.Vector2(c) for c in contexte.cadavres if self.getPosition().distance_to(c) < 7]
        if cadavres and self.faim > 5:
            cible = min(cadavres, key=lambda c: self.getPosition().distance_to(c))
            if self.getPosition().distance_to(cible) < 0.35:
                self.etat = REPAS
                self.cibleRepas = cible
                self.signaler("repas")
                return pygame.Vector2(), 0.0
            self.etat = CHASSE
            return self._aller(contexte, cible), self.speed
        proie = self._plusProcheMonstre(contexte, self.chasse, 7)
        if proie is not None:
            self.etat = CHASSE
            return self._aller(contexte, proie.getPosition()), self.speed * 1.15
        if self.hostile():
            return super()._comportement(contexte, dt)
        self.etat = ERRANCE
        return self._errer(contexte), self.speed * config.vitesseErrance


class Gardien(Ennemi):
    """Le boss du dernier chapitre : il charge, frappe le sol, appelle ses araignées et garde la clé"""
    immuniseCharme = True
    ouie = 1.0

    def __init__(self, position: pygame.Vector2):
        super().__init__("Gardien", config.vieGardien, config.vitesseGardien, position, sprites.imagesMonstre("Gardien"),
                         config.ennemi_imgMort_path, rectCollision(config.tailleCollisionGardien), pygame.Vector2(0, 1),
                         config.degatGardien, config.tempsEntreDeuxAttaqueGardien, 9)
        self.images = [pygame.transform.scale(image, (120, 120)) for image in self.images]
        self.tempsPreparation = 0.0
        self.tempsCharge = 0.0
        self.directionCharge = pygame.Vector2()
        self.rechargeCharge = 3.0
        self.rechargeOnde = config.rechargeOndeGardien
        self.invocations = 0

    def mettreAJour(self, dt: float) -> None:
        super().mettreAJour(dt)
        self.rechargeCharge = max(0.0, self.rechargeCharge - dt)
        self.rechargeOnde = max(0.0, self.rechargeOnde - dt)

    def enrage(self) -> bool:
        return self.health < self.healthMax * 0.25

    def etourdir(self, duree: float) -> None:
        super().etourdir(duree * 0.25)  # un flash ne l'éblouit qu'un instant

    def subirDegats(self, montant: int) -> None:
        super().subirDegats(montant)
        # Il appelle ses araignées à 66 % puis à 33 % de sa vie
        while self.health > 0 and self.invocations < 2 and self.health < self.healthMax * (0.66 - 0.33 * self.invocations):
            self.invocations += 1
            self.signaler("invocation")

    def _comportement(self, contexte: ContexteIA, dt: float) -> tuple[pygame.Vector2, float]:
        joueur = contexte.joueur.getPosition()
        vitesse = self.speed * (1.4 if self.enrage() else 1.0)
        if self.etat == PREPARATION:
            self.tempsPreparation -= dt
            if self.tempsPreparation <= 0:
                self.etat = CHARGE
                self.tempsCharge = 1.3
            return pygame.Vector2(), 0.0
        if self.etat == CHARGE:
            self.tempsCharge -= dt
            if self.tempsCharge <= 0:
                self.etat = TRAQUE
                self.rechargeCharge = 2.5 if self.enrage() else 5.0
            return self.directionCharge, config.vitesseChargeGardien
        distance = self.getPosition().distance_to(joueur)
        if distance < config.porteeOndeGardien and self.rechargeOnde <= 0:
            self.rechargeOnde = config.rechargeOndeGardien * (0.6 if self.enrage() else 1)
            self.signaler("onde")
        if 2 < distance < 7 and self.rechargeCharge <= 0 and self.voit(contexte.joueur, contexte.grille):
            self.etat = PREPARATION
            self.tempsPreparation = config.dureePreparationCharge
            self.directionCharge = (joueur - self.getPosition()).normalize()
            return pygame.Vector2(), 0.0
        self.etat = TRAQUE
        return self._aller(contexte, joueur), vitesse


class Etranger(Ennemi):
    """
    Silhouette encapuchonnée qui observe de loin. Inoffensive. Éclairez-la assez longtemps
    et elle disparaît en laissant une rune ; approchez-la dans le noir et elle se dérobe.
    """
    immuniseCharme = True

    def __init__(self, position: pygame.Vector2):
        super().__init__("Etranger", 9999, 0, position, sprites.imagesMonstre("Etranger"), config.ennemi_imgMort_path,
                         rectCollision(config.tailleCollisionEtranger), pygame.Vector2(0, 1), 0, 99, 0)
        self.regard = 0.0
        self.rune = 0

    def estSilencieux(self) -> bool:
        return True

    def estTouchable(self) -> bool:
        return False

    def attaqueAutorisee(self, contexte: ContexteIA) -> bool:
        return False

    def etourdir(self, duree: float) -> None:
        pass

    def _comportement(self, contexte: ContexteIA, dt: float) -> tuple[pygame.Vector2, float]:
        self.etat = GARDE
        if contexte.eclaire(self.getPosition()):
            self.regard += dt
            if self.regard >= config.dureeRegardEtranger:
                self.regard = -99.0
                self.signaler("rune")
        elif self.getPosition().distance_to(contexte.joueur.getPosition()) < 1.6 and self.regard >= 0:
            self.signaler("fuite")
        return pygame.Vector2(), 0.0


TYPES_MONSTRES = {"Fantome": Fantome, "MonstreVert": MonstreVert, "Rodeur": Rodeur, "Hurleur": Hurleur,
                  "Araignee": Araignee, "Mimique": Mimique, "Fouisseur": Fouisseur, "FeuFollet": FeuFollet,
                  "Rat": Rat, "Goule": Goule, "Gardien": Gardien, "Etranger": Etranger}


def nomType(ennemi: Ennemi) -> str:
    """Clé de TYPES_MONSTRES d'un monstre (pour le recréer sur un autre ordinateur)"""
    return next(nom for nom, classe in TYPES_MONSTRES.items() if type(ennemi) is classe)
