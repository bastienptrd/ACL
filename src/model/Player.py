import pygame, math

import config
from model.Character import Character
from model.Entite import chargerImage
from model.Items import Items, TypeItem
from model.lampe import Lampe
from model.visibilite import ecartAngle, lancerRayon


class Player(Character):
    def __init__(self, position: pygame.Vector2, classe: str = "survivante") -> None:

        collisionRectJoueur = pygame.rect.Rect(0, 0, config.tailleCollisionJoueur[0] * config.tailleCaseRendu[0],
                                               config.tailleCollisionJoueur[1] * config.tailleCaseRendu[1])
        self.classe = classe if classe in config.classes else "survivante"
        infos = config.classes[self.classe]
        vie = config.vieJoueur if self.classe == "survivante" else infos["vie"]
        super().__init__("Player", vie, config.vitesseJoueur * infos["vitesse"], position, config.player_img_path,
                         collisionRectJoueur, pygame.Vector2(0, 1))

        # Armes : chargeur et réserve de chacune, et celle en main
        self.armes: dict[str, list[int]] = {}
        self.armeActuelle = infos["armes"][0]
        for nom in infos["armes"]:
            self.ajouterArme(nom)
        self.armeActuelle = infos["armes"][0]
        self.tempsAvantTir = 0.0

        # Pouvoir de classe
        self.rechargePouvoir = 0.0
        self.tempsPouvoir = 0.0  # temps restant d'un pouvoir qui dure (second souffle, instinct)

        # À terre (multijoueur) : réanimation par un allié avant de se vider de son sang
        self.progressionReanimation = 0.0
        self.tempsATerre = 0.0

        self.__directionAnimation = "down"
        self.directionVue = pygame.Vector2(0, 1)
        self.__enMouvement = False
        self.__tempsAnimation = 0.0  # temps de jeu depuis le début du pas en cours
        self.__tempsRecharge = 0.0  # temps restant avant la fin du rechargement (0 : pas de rechargement)

        self.opacite = config.opaciteMax  # charge de la pile de la lampe
        self.lampe = Lampe()

        # Nouvelles mécaniques : endurance, pouvoirs, inventaire, clé
        self.enduranceMax = float(infos["endurance"])
        self.endurance = self.enduranceMax
        self.__essouffle = False
        self.__tempsDepuisCourse = 0.0
        self.rechargeFlash = 0.0
        self.fusees = config.fuseesDepart
        self.leurres = config.leurresDepart
        self.aCle = False
        self.__tempsDepuisReductionOpacite = 0.0
        # Roulade : temps restant, direction, et délai avant la suivante
        self.tempsRoulade = 0.0
        self.directionRoulade = pygame.Vector2()
        self.rechargeRoulade = 0.0
        self.esquiveSignalee = False
        self.tempsProtection = 0.0  # PvP : invulnérable juste après la réapparition
        self.directionTir = None  # direction des flèches enfoncées à cet instant (None : on tire où regarde la lampe)
        self.ultime = 0.0  # jauge de l'ultime, de 0 à 100
        self.tempsUltime = 0.0  # durée restante de l'ultime en cours
        self.tempsReapparition = 0.0

        teinte = None if self.classe == "survivante" else [int(255 - (255 - c) * 0.5) for c in infos["couleur"]]

        def charger_image(chemin):
            image = pygame.transform.scale(chargerImage(chemin), config.tailleCharacter)
            if teinte is not None:
                # Chaque classe a sa couleur : on la reconnaît d'un coup d'œil
                image = image.copy()
                image.fill(teinte, special_flags=pygame.BLEND_RGB_MULT)
            return image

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
        if court and self.tempsPouvoir > 0 and config.classes[self.classe]["pouvoir"] == "secondSouffle":
            return  # second souffle : la course ne fatigue pas
        if court and self.peutCourir():
            self.endurance = max(0.0, self.endurance - config.consommationCourse * dt)
            self.__tempsDepuisCourse = 0.0
            if self.endurance <= 0:
                self.__essouffle = True
            return
        self.__tempsDepuisCourse += dt
        if self.__tempsDepuisCourse >= config.delaiRecuperationEndurance:
            self.endurance = min(self.enduranceMax, self.endurance + config.recuperationEndurance * dt)
        if self.__essouffle and self.endurance >= config.enduranceMinCourse:
            self.__essouffle = False

    def estEssouffle(self) -> bool:
        return self.__essouffle
    # endregion

    # region Roulade
    def peutRouler(self) -> bool:
        return (not self.estMort() and self.tempsRoulade <= 0 and self.rechargeRoulade <= 0
                and (self.ultimeActif("coureur") or (not self.__essouffle and self.endurance >= config.coutRoulade)))

    def commencerRoulade(self, direction: pygame.Vector2) -> bool:
        if not self.peutRouler():
            return False
        direction = pygame.Vector2(direction)
        if direction.length_squared() == 0:
            direction = pygame.Vector2(self.directionVue) if self.directionVue.length_squared() else pygame.Vector2(0, 1)
        self.directionRoulade = direction.normalize()
        self.tempsRoulade = config.dureeRoulade
        eclair = self.ultimeActif("coureur")
        self.rechargeRoulade = config.dureeRoulade + (0.15 if eclair else config.rechargeRoulade)
        self.endurance -= 0 if eclair else config.coutRoulade
        self.__tempsDepuisCourse = 0.0  # l'effort retarde la récupération
        self.esquiveSignalee = False
        return True

    def enRoulade(self) -> bool:
        return self.tempsRoulade > 0

    def estInvulnerable(self) -> bool:
        """Le début du roulé : les coups passent à travers"""
        return self.tempsRoulade > config.dureeRoulade - config.dureeInvulnerabiliteRoulade or self.tempsProtection > 0

    def vitesseRoulade(self) -> float:
        return config.vitesseRoulade * (config.bonusRouladeCoureur if self.classe == "coureur" else 1.0)

    def mettreAJourRoulade(self, dt: float) -> None:
        self.tempsRoulade = max(0.0, self.tempsRoulade - dt)
        self.tempsProtection = max(0.0, self.tempsProtection - dt)
        self.rechargeRoulade = max(0.0, self.rechargeRoulade - dt)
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

    # region Ultime
    def nomUltime(self) -> str:
        return config.ultimes[self.classe]["nom"]

    def gagnerUltime(self, quantite: float) -> None:
        if not self.estMort() and self.tempsUltime <= 0:
            self.ultime = min(100.0, self.ultime + quantite)

    def peutUltime(self) -> bool:
        return self.ultime >= 100 and not self.estMort()

    def lancerUltime(self) -> bool:
        if not self.peutUltime():
            return False
        self.ultime = 0.0
        self.tempsUltime = config.ultimes[self.classe]["duree"]
        return True

    def ultimeActif(self, classe: str) -> bool:
        return self.tempsUltime > 0 and self.classe == classe

    def subirDegats(self, montant: int) -> None:
        if self.ultimeActif("boxeur"):
            montant = max(1, round(montant * config.reductionRage))  # la rage fait encaisser
        super().subirDegats(montant)
    # endregion

    def mettreAJourPouvoirs(self, dt: float) -> None:
        self.tempsUltime = max(0.0, self.tempsUltime - dt)
        self.rechargeFlash = max(0.0, self.rechargeFlash - dt)
        self.rechargePouvoir = max(0.0, self.rechargePouvoir - dt)
        self.tempsPouvoir = max(0.0, self.tempsPouvoir - dt)
        self.tempsAvantTir = max(0.0, self.tempsAvantTir - dt)

    # region Pouvoir de classe
    def pouvoir(self) -> str:
        return config.classes[self.classe]["pouvoir"]

    def peutUtiliserPouvoir(self) -> bool:
        return self.rechargePouvoir <= 0 and not self.estMort()

    def utiliserPouvoir(self) -> bool:
        if not self.peutUtiliserPouvoir():
            return False
        infos = config.classes[self.classe]
        self.rechargePouvoir = infos["recharge"]
        self.tempsPouvoir = infos["duree"]
        return True

    def pouvoirActif(self, nom: str) -> bool:
        return self.tempsPouvoir > 0 and self.pouvoir() == nom

    def estInvisible(self) -> bool:
        """L'Ombre a disparu : les monstres ne la voient plus (attaquer la fait réapparaître)"""
        return self.pouvoirActif("disparition")

    def multiplicateurDegats(self) -> float:
        facteur = config.multiplicateurMarque if self.pouvoirActif("marque") else 1.0
        if self.ultimeActif("boxeur") and self.estCorpsACorps():
            facteur *= config.multiplicateurRage
        return facteur
    # endregion

    # region Armes
    def arme(self) -> dict:
        return config.armes[self.armeActuelle]

    def ajouterArme(self, nom: str) -> bool:
        """
        :return: True si c'est une nouvelle arme (sinon, on récupère ses munitions)
        """
        infos = config.armes[nom]
        if nom in self.armes:
            self.armes[nom][1] = min(infos["reserve"], self.armes[nom][1] + infos["capacite"])
            return False
        self.armes[nom] = [infos["capacite"], infos["reserve"]]
        return True

    def changerArme(self, sens: int = 1) -> str:
        """Passe à l'arme suivante de l'inventaire (dans l'ordre des armes)"""
        possedees = [nom for nom in config.ordreArmes if nom in self.armes]
        if len(possedees) > 1:
            index = possedees.index(self.armeActuelle) if self.armeActuelle in possedees else 0
            self.armeActuelle = possedees[(index + sens) % len(possedees)]
            self.__tempsRecharge = 0.0  # changer d'arme interrompt le rechargement
        return self.armeActuelle

    def capaciteArme(self) -> int:
        return self.arme()["capacite"]

    def estCorpsACorps(self) -> bool:
        return self.arme().get("corpsACorps", False)

    @property
    def munition_barillet(self) -> int:
        return self.armes[self.armeActuelle][0] if self.armeActuelle in self.armes else 0

    @munition_barillet.setter
    def munition_barillet(self, valeur: int) -> None:
        self.armes.setdefault(self.armeActuelle, [0, 0])[0] = valeur

    @property
    def munition_total(self) -> int:
        return self.armes[self.armeActuelle][1] if self.armeActuelle in self.armes else 0

    @munition_total.setter
    def munition_total(self, valeur: int) -> None:
        self.armes.setdefault(self.armeActuelle, [0, 0])[1] = valeur
    # endregion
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
            # Des munitions pour chaque arme à feu possédée
            for nom, (chargeur, reserve) in self.armes.items():
                infos = config.armes[nom]
                if infos["capacite"] > 0:
                    self.armes[nom][1] = min(reserve + infos.get("munitions", infos["capacite"]), infos["reserve"])
        elif item.typeItem == TypeItem.ARME:
            if self.ajouterArme(getattr(item, "variante", None) or "revolver"):
                self.armeActuelle = item.variante
                self.__tempsRecharge = 0.0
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
        return (self.capaciteArme() > 0 and not self.enRecharge() and self.munition_total > 0
                and self.munition_barillet < self.capaciteArme())

    def commencerRecharge(self) -> bool:
        """
        :return: True si le rechargement commence (barillet incomplet, réserve non vide, pas déjà en cours)
        """
        if not self.peutRecharger():
            return False
        self.__tempsRecharge = self.arme()["recharge"]
        return True

    def enRecharge(self) -> bool:
        return self.__tempsRecharge > 0

    def progressionRecharge(self) -> float:
        """0 : rechargement commencé (ou aucun), 1 : terminé"""
        if not self.enRecharge():
            return 0.0
        return 1 - self.__tempsRecharge / max(1e-6, self.arme()["recharge"])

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
        capacite = self.capaciteArme()
        besoin = capacite - self.munition_barillet
        if self.munition_total >= besoin:
            self.munition_total -= besoin
            self.munition_barillet = capacite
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
