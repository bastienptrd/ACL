import random

import sprites
from model.Character import *
from model.chemin import CartesDistances, distanceDepuis, prochaineCase
from model.Entite import chargerImage

# États de l'IA des monstres
ERRANCE, TRAQUE, ENQUETE, FUITE, FIGE, PREPARATION, CHARGE, GARDE = (
    "errance", "traque", "enquete", "fuite", "fige", "preparation", "charge", "garde")


class ContexteIA:
    """Ce que les monstres savent du monde pour décider où aller"""

    def __init__(self, joueur, grille, cartes: CartesDistances, eclaire=None, lampeEteinte: bool = False,
                 bruits: list = (), fusees: list = ()) -> None:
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
        return self._comportement(contexte, dt)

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


TYPES_MONSTRES = {"Fantome": Fantome, "MonstreVert": MonstreVert, "Rodeur": Rodeur, "Hurleur": Hurleur,
                  "Araignee": Araignee}
