import pygame, math

import config
from model.Character import Character
from model.Items import Items, TypeItem
from model.lampe import Lampe
from model.visibilite import ecartAngle, lancerRayon


class Player(Character):
    def __init__(self, position: pygame.Vector2) -> None:

        collisionRectJoueur = pygame.rect.Rect(0, 0, config.tailleCollisionJoueur[0] * config.tailleCaseRendu[0],
                                               config.tailleCollisionJoueur[1] * config.tailleCaseRendu[1])
        super().__init__("Player", config.vieJoueur, config.vitesseJoueur, position, config.player_img_path,
                         collisionRectJoueur, pygame.Vector2(0, 1))

        self.munition_total = config.nombreMaxBalles
        self.munition_barillet = config.barrilet_capacity

        self.__directionAnimation = "down"
        self.directionVue = pygame.Vector2(0, 1)
        self.__enMouvement = False
        self.__tempsAnimation = 0.0  # temps de jeu depuis le début du pas en cours
        self.__tempsRecharge = 0.0  # temps restant avant la fin du rechargement (0 : pas de rechargement)

        self.opacite = config.opaciteMax  # charge de la pile de la lampe
        self.lampe = Lampe()

        # Nouvelles mécaniques : endurance, pouvoirs, inventaire, clé
        self.endurance = float(config.enduranceMax)
        self.__essouffle = False
        self.__tempsDepuisCourse = 0.0
        self.rechargeFlash = 0.0
        self.fusees = config.fuseesDepart
        self.leurres = config.leurresDepart
        self.aCle = False
        self.__tempsDepuisReductionOpacite = 0.0

        def charger_image(chemin):
            image = pygame.image.load(chemin).convert_alpha()

            return pygame.transform.scale(
                image, config.tailleCharacter
            )

        # Animation vers le bas
        bas = [
            charger_image(config.player_bas_path),
            charger_image(config.player_bas_marche1_path),
            charger_image(config.player_bas_marche2_path)
        ]

        # Animation vers la droite
        droite = [
            charger_image(config.player_droite_path),
            charger_image(config.player_droite_marche1_path),
            charger_image(config.player_droite_marche2_path)
        ]

        gauche = [
            pygame.transform.flip(image, True, False)
            for image in droite
        ]

        self.__animations = {
            "down": bas,
            "right": droite,
            "left": gauche,
            "up": bas}

    def move(self, direction_input: str, dt: float) -> None:
        if direction_input not in self.__animations:
            return

        if not self.__enMouvement or direction_input != self.__directionAnimation:
            self.__tempsAnimation = 0.0

        self.__directionAnimation = direction_input
        self.__enMouvement = True

        # Déplacement
        x, y = self.getPosition()

        if direction_input == "up":
            self.direction = pygame.Vector2(0, -1)
            y -= self.speed * dt

        elif direction_input == "down":
            self.direction = pygame.Vector2(0, 1)
            y += self.speed * dt

        elif direction_input == "left":
            self.direction = pygame.Vector2(-1, 0)
            x -= self.speed * dt

        elif direction_input == "right":
            self.direction = pygame.Vector2(1, 0)
            x += self.speed * dt

        self.setPosition(pygame.Vector2(x, y))

    def arreter(self):
        self.__enMouvement = False

    # region Réseau : l'état d'animation voyage entre l'hôte et les clients
    def recupAnimation(self) -> tuple[str, bool, float]:
        return self.__directionAnimation, self.__enMouvement, self.__tempsAnimation

    def definirAnimation(self, direction: str, enMouvement: bool, temps: float) -> None:
        if direction in self.__animations:
            self.__directionAnimation = direction
        self.__enMouvement = bool(enMouvement)
        self.__tempsAnimation = float(temps)

    def recupTempsRecharge(self) -> float:
        return self.__tempsRecharge

    def definirTempsRecharge(self, temps: float) -> None:
        self.__tempsRecharge = max(0.0, float(temps))

    def definirEndurance(self, endurance: float, essouffle: bool) -> None:
        self.endurance = float(endurance)
        self.__essouffle = bool(essouffle)
    # endregion

    def mettreAJourAnimation(self, dt: float) -> None:
        """À appeler une fois par image : fait avancer l'animation de marche"""
        if self.__enMouvement:
            self.__tempsAnimation += dt

    def mettreAJourOpacite(self, dt: float) -> None:
        self.__tempsDepuisReductionOpacite += dt
        if self.__tempsDepuisReductionOpacite >= config.tempsReductionOpacite:
            self.opacite = max(0, self.opacite - config.montantReductionOpacite)
            self.__tempsDepuisReductionOpacite = 0.0

    def chargeLampe(self) -> float:
        """Charge de la pile entre 0 et 1"""
        return self.opacite / config.opaciteMax

    def porteeLampe(self) -> float:
        """Portée de la lampe (en cases) : elle diminue avec les blessures"""
        return config.porteeLampeMin + (config.porteeLampeMax - config.porteeLampeMin) * self.health / self.healthMax

    def angleVue(self) -> float:
        return math.atan2(self.directionVue.y, self.directionVue.x)

    def eclaire(self, position: pygame.Vector2, grille: list[list[int]]) -> bool:
        """
        :return: True si la position est dans le faisceau de la lampe allumée (et pas derrière un mur)
        """
        if self.lampe.estCoupee():
            return False
        ecart = pygame.Vector2(position) - self.getPosition()
        distance = ecart.length()
        if distance == 0:
            return True
        if distance > self.porteeLampe():
            return False
        angle = math.atan2(ecart.y, ecart.x)
        if abs(ecartAngle(self.angleVue(), angle)) > config.largeurLampe / 2:
            return False
        _, mur = lancerRayon(grille, self.getPosition(), angle, distance)
        return not mur

    # region Endurance
    def peutCourir(self) -> bool:
        return not self.__essouffle and self.endurance > 0

    def mettreAJourEndurance(self, dt: float, court: bool) -> None:
        """
        :param court: True si le joueur court cette image (il doit aussi bouger)
        """
        if court and self.peutCourir():
            self.endurance = max(0.0, self.endurance - config.consommationCourse * dt)
            self.__tempsDepuisCourse = 0.0
            if self.endurance <= 0:
                self.__essouffle = True
            return
        self.__tempsDepuisCourse += dt
        if self.__tempsDepuisCourse >= config.delaiRecuperationEndurance:
            self.endurance = min(float(config.enduranceMax), self.endurance + config.recuperationEndurance * dt)
        if self.__essouffle and self.endurance >= config.enduranceMinCourse:
            self.__essouffle = False

    def estEssouffle(self) -> bool:
        return self.__essouffle
    # endregion

    # region Flash
    def peutFlasher(self) -> bool:
        return self.rechargeFlash <= 0 and self.chargeLampe() >= config.coutFlash

    def flasher(self) -> bool:
        """Surcharge la lampe : consomme de la pile et lance la recharge du pouvoir"""
        if not self.peutFlasher():
            return False
        self.opacite = max(0, self.opacite - config.coutFlash * config.opaciteMax)
        self.rechargeFlash = config.rechargeFlash
        return True

    def mettreAJourPouvoirs(self, dt: float) -> None:
        self.rechargeFlash = max(0.0, self.rechargeFlash - dt)
    # endregion

    def augmenterOpacite(self) -> None:
        self.opacite = min(config.opaciteMax, self.opacite + config.montantAugmentationOpacite)
        self.__tempsDepuisReductionOpacite = 0.0

    def appliquerItem(self, item: Items) -> None:
        if item.typeItem == TypeItem.BANDAGE:
            self.soigner(config.soinBandage)
        elif item.typeItem == TypeItem.PILE:
            self.augmenterOpacite()
        elif item.typeItem == TypeItem.MUNITION:
            self.munition_total = min(self.munition_total + config.nombreBallesAjouterItem, config.nombreMaxBalles)
        elif item.typeItem == TypeItem.FUSEE:
            self.fusees += 1
        elif item.typeItem == TypeItem.LEURRE:
            self.leurres += 1
        elif item.typeItem == TypeItem.CLE:
            self.aCle = True

    def recupererImage(self):
        images = self.__animations[self.__directionAnimation]
        if not self.__enMouvement:
            numeroImage = 0
        else:
            numeroImage = 1 + int(self.__tempsAnimation / config.dureeImageJoueur) % 2

        return images[int(numeroImage)]

    def peutRecharger(self) -> bool:
        return not self.enRecharge() and self.munition_total > 0 and self.munition_barillet < config.barrilet_capacity

    def commencerRecharge(self) -> bool:
        """
        :return: True si le rechargement commence (barillet incomplet, réserve non vide, pas déjà en cours)
        """
        if not self.peutRecharger():
            return False
        self.__tempsRecharge = config.temps_de_recharge
        return True

    def enRecharge(self) -> bool:
        return self.__tempsRecharge > 0

    def progressionRecharge(self) -> float:
        """0 : rechargement commencé (ou aucun), 1 : terminé"""
        if not self.enRecharge():
            return 0.0
        return 1 - self.__tempsRecharge / config.temps_de_recharge

    def mettreAJourRecharge(self, dt: float) -> bool:
        """
        :return: True à l'image où le rechargement se termine (le barillet est alors rempli)
        """
        if not self.enRecharge():
            return False
        self.__tempsRecharge -= dt
        if self.__tempsRecharge <= 0:
            self.__tempsRecharge = 0.0
            self.recharger()
            return True
        return False

    def recharger(self):
        besoin = config.barrilet_capacity - self.munition_barillet
        if self.munition_total >= besoin:
            self.munition_total -= config.barrilet_capacity - self.munition_barillet
            self.munition_barillet = config.barrilet_capacity
        else:
            self.munition_barillet += self.munition_total
            self.munition_total = 0

    def envoyerRayonLampe(self, grille: list[list[int]], nombreRayon: int, fov: float) -> list[
        tuple[float, float, float]]:
        """
        :param grille: Grille des murs
        :param nombreRayon: Nombre de rayons envoyé
        :param fov: Ecartement des rayons
        :return: liste des poinr de collision avec leurs disances respectives
        """
        # Calcul de la direction du joueur en radian
        x, y = self.directionVue
        angle = 0
        if x != 0:
            angle = math.atan(y / x) + int(x > 0) * math.pi + math.pi
        elif y > 0:
            angle = math.pi / 2
        elif y < 0:
            angle = - math.pi / 2

        # Envoient des rayons dans toutes les directions du champ de vision
        res = [self.jeterRayon(grille, angle - fov / 2 + i * fov / nombreRayon) for i in range(nombreRayon)]

        return res
