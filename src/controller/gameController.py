import math
import random

import config
import sons
import pygame

from model.Bullet import Bullet
from model.chemin import CartesDistances
from model.Collision import Collisions
from model.Ennemi import *
from model.Items import Items, TypeItem
from model.Player import Player
from model.decor import genererDecor
from model.maze import Maze
from model.memoireCarte import MemoireCarte
from model.objetsLances import ObjetLance
from model.phenomenes import AUBAINE, HORDE, PANNE, SEISME, Phenomenes
from model.visibilite import estBloquant, lancerRayon, polygoneVisibilite
from moteur import evenements
from moteur.evenements import BusEvenements
from moteur.horloge import Horloge
from view.gameView import GameView

# Modes de partie : seul, hôte d'une partie en réseau (il simule le monde), client (il affiche le monde reçu)
SOLO, HOTE, CLIENT = "solo", "hote", "client"
# Actions déclenchées par un appui (les autres, comme se déplacer, durent tant que la touche est enfoncée)
ACTIONS_PONCTUELLES = ("Tirer", "Recharger", "Flash", "Fusee", "Leurre")
# Pendant le vertige, les directions sont inversées
INVERSES = {"up": "down", "down": "up", "left": "right", "right": "left"}


def tournerVers(direction: pygame.Vector2, cible: pygame.Vector2, angleMax: float) -> pygame.Vector2:
    """
    :param angleMax: rotation maximale autorisée (en degrés)
    :return: direction tournée vers la cible par le plus court chemin, sans dépasser angleMax
    """
    ecart = pygame.Vector2(direction).angle_to(cible)
    ecart = (ecart + 180) % 360 - 180  # entre -180 et 180 : on tourne du côté le plus court
    if abs(ecart) <= angleMax:
        return pygame.Vector2(cible)
    return pygame.Vector2(direction).rotate(angleMax if ecart > 0 else -angleMax)


def nomTouche(action: str) -> str:
    return pygame.key.name(config.touches[action]).upper()


def conseilsRencontre() -> dict[str, str]:
    """Ce qu'on apprend la première fois qu'on croise chaque monstre (on apprend en jouant)"""
    return {
        "Fantome": "Le fantôme se fige dans la lumière. Ne le quittez pas des yeux.",
        "Monstre vert": f"Le monstre vert chasse au bruit. Avancez discrètement ({nomTouche('Discretion')}).",
        "Rodeur": "Quelque chose vous suit dans le noir... Ne laissez pas la lampe s'éteindre.",
        "Hurleur": "Le Hurleur crie quand on l'éclaire et ameute tout le labyrinthe. Abattez-le vite.",
        "Araignee": f"Des araignées ! Elles fuient la lumière des fusées ({nomTouche('Fusee')}).",
        "Mimique": f"Une mimique ! Méfiez-vous des objets... Un flash ({nomTouche('Flash')}) les démasque.",
        "Fouisseur": "Le sol remue... Quand il se fissure sous vos pieds, écartez-vous !",
        "Feu follet": f"Le feu follet vole la lumière des lampes. Seul un flash ({nomTouche('Flash')}) le dissipe.",
    }


def arrondi(valeur: float) -> float:
    return round(float(valeur), 3)


class GameController:
    def __init__(self, vue : GameView, bus : BusEvenements = None, horloge : Horloge = None):
        self.__vue = vue
        self.__bus = bus if bus is not None else BusEvenements()
        self.__horloge = horloge if horloge is not None else Horloge()
        self.__mode = SOLO
        self.__labyrinthe : Maze = None
        self.__collision : Collisions = None
        self.__cartes : CartesDistances = None

        self.__joueurs : list[Player] = []
        self.__indexLocal = 0
        self.__player : Player = None  # le joueur de cet ordinateur
        self.__fin : Entite = None

        self.__listEnnemi : list[Ennemi] = []
        self.__descriptionMonstres = []  # [type, x, y] : envoyé aux clients pour qu'ils créent les mêmes monstres
        self.__listItems : list[Items] = []
        self.__objets : list[ObjetLance] = []
        self.__bruits : list[list] = []  # [position, rayon, age]
        self.__compteurId = 0

        self.__bulletList : list[Bullet] = []
        self.__difficulte = 0
        self.__statistiques = {}
        self.__memoire : MemoireCarte = None
        self.__polygonesLampes : dict[int, list] = {}
        self.__arretImpact = 0.0  # micro-pause quand une balle touche (temps réel restant)
        self.__tempsAvantPas = 0.0
        self.__tempsAvantMessageSortie = 0.0
        self.__rencontres : set[str] = set()
        self.__contexte : ContexteIA = None
        self.__phenomenes = Phenomenes()
        self.__decor : dict = {"torches": []}
        self.__mursOuverts : list[list[int]] = []  # murs abattus par les séismes (envoyés aux clients)
        self.entreesLocalesActives = True  # False pendant le menu d'une partie en réseau (le monde continue)

        # Client : ce qu'il faut envoyer à l'hôte
        self.__actionsEnAttente : list[str] = []
        self.__bruitsEnAttente : list[list] = []

        self.__bus.abonner(evenements.ENNEMI_TOUCHE, self.__surEnnemiTouche)
        self.__bus.abonner(evenements.ENNEMI_MORT, self.__surEnnemiTouche)

    # region Création de la partie
    def __nouvelId(self) -> int:
        self.__compteurId += 1
        return self.__compteurId

    def __creerJoueurs(self, nombre: int, depart: pygame.Vector2) -> None:
        self.__joueurs = []
        for k in range(max(1, nombre)):
            decalage = pygame.Vector2(config.decalagesDepart[k % len(config.decalagesDepart)]) if nombre > 1 else pygame.Vector2()
            self.__joueurs.append(Player(depart + decalage))
        self.__player = self.__joueurs[self.__indexLocal]

    def __preparerMonde(self, positionInitiale: pygame.Vector2) -> None:
        """Ce qui est commun à l'hôte et aux clients une fois le labyrinthe et les joueurs créés"""
        grille = self.__labyrinthe.grille
        positionFin = pygame.Vector2(self.__labyrinthe.recupFin()) + pygame.Vector2(0.5, 0.5)
        # Attention les rectangle doivent être de la taille de rendu pour fonctionner dans Collision voir avec Ethan
        collisionRectFin = pygame.rect.Rect(0, 0, config.tailleCollisionFin[0] * config.tailleCaseRendu[0], config.tailleCollisionFin[1] * config.tailleCaseRendu[1])
        self.__fin = Entite("Fin", positionFin, config.player_bas_path, collisionRectFin)

        self.__collision = Collisions()
        self.__collision.murs_depuis_grille(grille, config.tailleCaseRendu)
        self.__cartes = CartesDistances(grille)
        self.__bulletList = []
        self.__objets = []
        self.__bruits = []
        self.__horloge.reinitialiser()
        self.__statistiques = {"tirs": 0, "touches": 0, "monstresTues": 0, "objets": 0, "distance": 0.0}

        tailleX, tailleY = self.__labyrinthe.recupTaille()
        self.__memoire = MemoireCarte(tailleX, tailleY)
        self.__polygonesLampes = {}
        self.__arretImpact = 0.0
        self.__tempsAvantPas = 0.0
        self.__tempsAvantMessageSortie = 0.0
        self.__rencontres = set()
        self.__actionsEnAttente = []
        self.__bruitsEnAttente = []
        self.entreesLocalesActives = True

        self.__phenomenes = Phenomenes(self.__difficulte, self.__labyrinthe.recupGraine() * 13 + 5)
        self.__mursOuverts = []
        self.__vue.changeGrille(grille)
        self.__decor = genererDecor(grille, self.__labyrinthe.recupGraine(), self.__difficulte)
        self.__vue.changerDecor(self.__decor)
        self.__vue.definirJoueurLocal(self.__player)
        sons.joueurLocal = self.__player
        self.__vue.placerCamera(self.__player.getPosition())
        sons.couperTout()  # nouvelle partie : on coupe les sons de la précédente
        for index in range(len(self.__joueurs)):
            self.__mettreAJourLampe(index, 0)
        self.__contexte = self.__creerContexte()

    def initialiserVariable(self, difficulte : int = 0, graine : int = None, nombreJoueurs : int = 1, mode : str = SOLO) -> None:
        """
        Nouvelle partie simulée sur cet ordinateur (seul ou en hôte d'une partie en réseau)
        :param difficulte: Entier représentant la difficulté
        :param graine: Graine du labyrinthe (aléatoire si None)
        :param nombreJoueurs: nombre de joueurs (le joueur 0 est celui de cet ordinateur)
        """
        self.__mode = mode
        self.__indexLocal = 0
        self.__difficulte = difficulte
        # initialisation du Labyrinthe (avec des boucles pour pouvoir semer les monstres)
        tailleLabyrintheX, tailleLabyrintheY = config.tailleLabyrintheDifficulte[difficulte]
        self.__labyrinthe = Maze(tailleLabyrintheX, tailleLabyrintheY, graine)
        self.__labyrinthe.creerLabyrinthe()
        self.__labyrinthe.remplacerMurObstacles(config.nombreObstacle)
        self.__labyrinthe.ouvrirBoucles(config.nombreBouclesDifficulte[difficulte])
        grille = self.__labyrinthe.grille
        cartes = CartesDistances(grille)
        aleatoire = random.Random(self.__labyrinthe.recupGraine() * 31 + difficulte)

        debutLabyrinthe = self.__labyrinthe.recupDebut()
        finLabytinthe = self.__labyrinthe.recupFin()
        # + 0.5 pour placer le personnage au centre de la case
        positionInitiale = pygame.Vector2(debutLabyrinthe) + pygame.Vector2(0.5, 0.5)
        self.__creerJoueurs(nombreJoueurs, positionInitiale)

        # Les monstres apparaissent loin du départ (en distance de marche)
        champDepart = cartes.depuis(debutLabyrinthe)
        champFin = cartes.depuis(finLabytinthe)
        sol = [(x, y) for x in range(len(grille)) for y in range(len(grille[0])) if champDepart[x][y] >= 0]
        lointaines = [c for c in sol if champDepart[c[0]][c[1]] >= config.distanceApparitionMin and c != finLabytinthe]
        aleatoire.shuffle(lointaines)
        self.__descriptionMonstres = []
        for nom, nombre in config.compositionMonstresDifficulte[difficulte].items():
            for _ in range(nombre):
                if not lointaines:
                    break
                if nom == "Rodeur":
                    # Le rôdeur part du plus loin possible : il viendra à vous
                    lointaines.sort(key=lambda c: champDepart[c[0]][c[1]])
                    x, y = lointaines.pop()
                    aleatoire.shuffle(lointaines)
                else:
                    x, y = lointaines.pop()
                if nom == "Araignee":
                    for k in range(config.araigneesParNid):
                        angle = k * math.tau / config.araigneesParNid
                        self.__descriptionMonstres.append([nom, x + 0.5 + 0.2 * math.cos(angle), y + 0.5 + 0.2 * math.sin(angle)])
                else:
                    self.__descriptionMonstres.append([nom, x + 0.5, y + 0.5])
        self.__listEnnemi = [TYPES_MONSTRES[nom](pygame.Vector2(x, y)) for nom, x, y in self.__descriptionMonstres]

        # Création des items
        typesItems = ([TypeItem.BANDAGE] * config.nombreBandageDifficulte[difficulte] + [TypeItem.PILE] * config.nombrePileDifficulte[difficulte]
                      + [TypeItem.MUNITION] * config.nombreMunitionDifficulte[difficulte] + [TypeItem.FUSEE] * config.nombreFuseeDifficulte[difficulte]
                      + [TypeItem.LEURRE] * config.nombreLeurreDifficulte[difficulte])

        # La clé est loin du départ ET de la sortie : il faut explorer
        candidatesCle = [c for c in sol if c not in (debutLabyrinthe, finLabytinthe) and grille[c[0]][c[1]] == config.caseVide]
        candidatesCle.sort(key=lambda c: min(champDepart[c[0]][c[1]], champFin[c[0]][c[1]]), reverse=True)
        caseCle = aleatoire.choice(candidatesCle[:max(1, len(candidatesCle) // 6)])
        self.__listItems = [Items(TypeItem.CLE, pygame.Vector2(caseCle) + pygame.Vector2(0.5, 0.5))]

        casesItems = [c for c in self.__labyrinthe.choisirCaseItems(len(typesItems) + 1) if c != caseCle][:len(typesItems)]
        for typeItem, (x, y) in zip(typesItems, casesItems):
            self.__listItems.append(Items(typeItem, pygame.Vector2(x + 0.5, y + 0.5)))
        for item in self.__listItems:
            item.id = self.__nouvelId()

        self.__preparerMonde(positionInitiale)
        self.__bus.publier(evenements.MESSAGE, texte="La sortie est scellée. Trouvez la clé.")

    def exporterDebut(self) -> dict:
        """Tout ce qu'un client doit savoir pour construire la même partie"""
        labyrinthe = self.__labyrinthe
        return {"t": "debut", "graine": labyrinthe.recupGraine(), "difficulte": self.__difficulte,
                "nombreJoueurs": len(self.__joueurs), "grille": labyrinthe.grille,
                "debutCase": list(labyrinthe.recupDebut()), "finCase": list(labyrinthe.recupFin()),
                "monstres": [[nom, arrondi(x), arrondi(y)] for nom, x, y in self.__descriptionMonstres]}

    def initialiserClient(self, debut: dict, indexLocal: int) -> None:
        """Construit la partie envoyée par l'hôte : ce client ne simule pas, il affiche et envoie ses mouvements"""
        self.__mode = CLIENT
        self.__indexLocal = indexLocal
        self.__difficulte = debut["difficulte"]
        grille = [list(colonne) for colonne in debut["grille"]]
        self.__labyrinthe = Maze(len(grille), len(grille[0]), debut["graine"], tuple(debut["debutCase"]), tuple(debut["finCase"]))
        self.__labyrinthe.grille = grille
        positionInitiale = pygame.Vector2(debut["debutCase"]) + pygame.Vector2(0.5, 0.5)
        self.__creerJoueurs(debut["nombreJoueurs"], positionInitiale)
        self.__descriptionMonstres = [list(monstre) for monstre in debut["monstres"]]
        self.__listEnnemi = [TYPES_MONSTRES[nom](pygame.Vector2(x, y)) for nom, x, y in self.__descriptionMonstres]
        self.__listItems = []
        self.__preparerMonde(positionInitiale)
    # endregion

    # region Accesseurs
    def recupMode(self) -> str:
        return self.__mode

    def recupJoueur(self) -> Player:
        return self.__player

    def recupJoueurs(self) -> list[Player]:
        return self.__joueurs

    def recupIndexLocal(self) -> int:
        return self.__indexLocal

    def recupFin(self) -> Entite:
        return self.__fin

    def recupLabyrinthe(self) -> Maze:
        return self.__labyrinthe

    def recupEnnemis(self) -> list[Ennemi]:
        return self.__listEnnemi

    def recupItems(self) -> list[Items]:
        return self.__listItems

    def recupObjets(self) -> list[ObjetLance]:
        return self.__objets

    def recupBalles(self) -> list[Bullet]:
        return self.__bulletList

    def recupBruits(self) -> list:
        return [(position, rayon) for position, rayon, _ in self.__bruits]

    def recupDifficulte(self) -> int:
        return self.__difficulte

    def recupTempsPartie(self) -> float:
        return self.__horloge.maintenant()

    def recupPhenomenes(self) -> Phenomenes:
        return self.__phenomenes

    def recupMursOuverts(self) -> list:
        return self.__mursOuverts

    def recupMemoire(self) -> MemoireCarte:
        return self.__memoire

    def recupPolygoneLampe(self) -> list:
        return self.__polygonesLampes.get(self.__indexLocal, [])

    def __vivants(self) -> list[Player]:
        return [joueur for joueur in self.__joueurs if not joueur.estMort()]

    def etatRendu(self) -> dict:
        """Ce dont la vue a besoin pour l'éclairage et l'interface"""
        lampes = []
        for index, joueur in enumerate(self.__joueurs):
            if joueur.estMort():
                continue
            lampes.append({"position": joueur.getPosition(), "polygone": self.__polygonesLampes.get(index, []),
                           "intensite": joueur.lampe.intensite(), "portee": self.__porteeLampe(joueur),
                           "couleur": config.couleursLampes[index % len(config.couleursLampes)]})
        lueurs = []
        for ennemi in self.__listEnnemi:
            lueur = ennemi.lueur() if not ennemi.estMort() else None
            if lueur is not None:
                lueurs.append((ennemi.getPosition(), *lueur))
        return {"polygoneLampe": self.recupPolygoneLampe(),
                "intensiteLampe": self.__player.lampe.intensite(),
                "porteeLampe": self.__porteeLampe(self.__player),
                "lampes": lampes,
                "joueurs": self.__joueurs if len(self.__joueurs) > 1 else [],
                "indexLocal": self.__indexLocal,
                "memoire": self.__memoire,
                "objets": self.__objets,
                "items": self.__listItems,
                "sortieOuverte": self.__player.aCle,
                "phenomene": (self.__phenomenes.actif(), self.__phenomenes.progression(), self.__phenomenes.restant()),
                "lueursMonstres": lueurs,
                "temps": self.__horloge.maintenant()}

    def recupStatistiques(self) -> dict:
        statistiques = dict(self.__statistiques)
        statistiques["temps"] = self.__horloge.maintenant()
        statistiques["graine"] = self.__labyrinthe.recupGraine() if self.__labyrinthe else None
        return statistiques
    # endregion

    # region Monde : lumière, bruit, contexte des monstres
    def __surEnnemiTouche(self, joueur, ennemi, **_) -> None:
        # Le coup se sent : le monstre recule et, seul, le jeu marque un très court arrêt
        if self.__mode == CLIENT:
            return
        ennemi.repousser(ennemi.getPosition() - joueur.getPosition(), config.forceRecul)
        if self.__mode == SOLO:
            self.__arretImpact = config.dureeArretImpact

    def __mettreAJourLampe(self, index: int, dt, simuler: bool = True) -> None:
        """
        Lampe d'un joueur : intensité (scintillement, coupures), zone éclairée et cases découvertes
        :param simuler: False sur un client (l'intensité vient de l'hôte)
        """
        joueur = self.__joueurs[index]
        if joueur.estMort():
            self.__polygonesLampes[index] = []
            return
        intensite = joueur.lampe.mettreAJour(dt, joueur.chargeLampe()) if simuler else joueur.lampe.intensite()
        position = joueur.getPosition()
        casesVues = {(int(position.x) + dx, int(position.y) + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1)}
        if intensite > config.intensiteLampeCoupee:
            self.__polygonesLampes[index] = polygoneVisibilite(self.__labyrinthe.grille, position, joueur.angleVue(),
                                                               config.largeurLampe, config.nombreRayonsLampe,
                                                               self.__porteeLampe(joueur), config.penetrationLumiereMur, casesVues)
        else:
            self.__polygonesLampes[index] = []
        self.__memoire.marquer(casesVues)

    def __porteeLampe(self, joueur: Player) -> float:
        return joueur.porteeLampe() * self.__phenomenes.facteurPortee()

    def faireDuBruit(self, position: pygame.Vector2, rayon: float, visible: bool = True) -> None:
        """Les monstres qui écoutent entendent ce bruit pendant un court instant"""
        if rayon <= 0:
            return
        if self.__mode == CLIENT:
            # Les monstres sont chez l'hôte : on lui envoie le bruit
            self.__bruitsEnAttente.append([arrondi(position[0]), arrondi(position[1]), rayon, visible])
        else:
            self.__bruits.append([pygame.Vector2(position), rayon, 0.0])
        if visible:
            self.__bus.publier(evenements.BRUIT, position=pygame.Vector2(position), rayon=rayon)

    def __enLigneDeVue(self, depuis: pygame.Vector2, vers: pygame.Vector2) -> bool:
        ecart = pygame.Vector2(vers) - depuis
        distance = ecart.length()
        if distance < 1e-6:
            return True
        _, mur = lancerRayon(self.__labyrinthe.grille, depuis, math.atan2(ecart.y, ecart.x), distance)
        return not mur

    def __fuseesAllumees(self) -> list[ObjetLance]:
        return [objet for objet in self.__objets if objet.type == "fusee" and objet.estActif()]

    def eclaire(self, position: pygame.Vector2) -> bool:
        """True si la position est éclairée par la lampe d'un joueur ou par une fusée"""
        for joueur in self.__vivants():
            if joueur.eclaire(position, self.__labyrinthe.grille):
                return True
        for fusee in self.__fuseesAllumees():
            if fusee.position.distance_to(position) <= config.rayonLumiereFusee * 0.85 and self.__enLigneDeVue(fusee.position, position):
                return True
        return False

    def __creerContexte(self) -> ContexteIA:
        cible = self.__player if not self.__player.estMort() else (self.__vivants() or [self.__player])[0]
        return ContexteIA(cible, self.__labyrinthe.grille, self.__cartes, self.eclaire,
                          cible.lampe.estCoupee(), self.recupBruits(),
                          [fusee.position for fusee in self.__fuseesAllumees()])
    # endregion

    def __deplacerAvecCollision(self, ennemi: Ennemi, vitesse: pygame.Vector2, facteur: float, dt) -> None:
        """Déplace un monstre axe par axe : il glisse le long des murs au lieu de s'y bloquer"""
        if ennemi.traverseMurs():
            # Sous terre ou immatériel : il passe à travers les murs, sans sortir du labyrinthe
            tailleX, tailleY = len(self.__labyrinthe.grille), len(self.__labyrinthe.grille[0])
            position = ennemi.getPosition() + vitesse * facteur * dt
            ennemi.setPosition(pygame.Vector2(min(max(position.x, 0.5), tailleX - 0.5), min(max(position.y, 0.5), tailleY - 0.5)))
            return
        for axe in (pygame.Vector2(vitesse.x, 0), pygame.Vector2(0, vitesse.y)):
            anciennePosition = ennemi.getPosition()
            ennemi.setPosition(anciennePosition + axe * facteur * dt)
            if self.__collision.touche_un_mur(ennemi.collisionRect):
                ennemi.setPosition(anciennePosition)

    def __player_mouvement(self, dt) -> pygame.Vector2:
        """
        Déplace le joueur de cet ordinateur selon les touches enfoncées (course, marche discrète) et fait du bruit
        :return: direction demandée par le joueur (vecteur nul s'il ne bouge pas)
        """
        if self.__player.estMort() or not self.entreesLocalesActives:
            self.__player.arreter()
            self.__player.mettreAJourEndurance(dt, False)
            return pygame.Vector2()
        touches = pygame.key.get_pressed()
        mouvements = [("Haut", "up", (0, -1)), ("Bas", "down", (0, 1)), ("Gauche", "left", (-1, 0)), ("Droite", "right", (1, 0))]
        actives = [(direction, vecteur) for action, direction, vecteur in mouvements if touches[config.touches[action]]]
        if self.__phenomenes.commandesInversees():
            actives = [(INVERSES[direction], (-vecteur[0], -vecteur[1])) for direction, vecteur in actives]

        demande = pygame.Vector2()
        for _, vecteur in actives:
            demande += pygame.Vector2(vecteur)

        discret = bool(actives) and touches[config.touches["Discretion"]]
        court = bool(actives) and not discret and touches[config.touches["Courir"]] and self.__player.peutCourir()
        self.__player.mettreAJourEndurance(dt, court)
        facteur = config.multiplicateurCourse if court else config.multiplicateurDiscretion if discret else 1.0

        # En diagonale, chaque axe avance de 1/√2 : même vitesse que tout droit
        dtAxe = dt * facteur / math.sqrt(2) if demande.x != 0 and demande.y != 0 else dt * facteur

        positionDepart = self.__player.getPosition()
        for direction, _ in actives:
            anciennePosition = self.__player.getPosition()
            self.__player.move(direction, dtAxe)
            if self.__collision.touche_un_mur(self.__player.collisionRect):
                self.__player.setPosition(anciennePosition)
                self.__player.arreter()

        # Si aucune touche n'est pressée, le personnage s'arrête
        if not actives:
            self.__player.arreter()
        else:
            if not discret:
                sons.repeter("pas")
            # Chaque pas fait du bruit, sauf en marchant discrètement
            self.__tempsAvantPas -= dt
            if self.__tempsAvantPas <= 0:
                self.__tempsAvantPas = config.intervalleBruitPas
                if not discret:
                    self.faireDuBruit(self.__player.getPosition(), config.bruitCourse if court else config.bruitMarche, visible=court)
        self.__player.mettreAJourAnimation(dt * facteur)
        self.__statistiques["distance"] += self.__player.getPosition().distance_to(positionDepart)
        return demande

    def __orienterLampe(self, dt) -> None:
        """
        La lampe vise avec les flèches (8 directions en combinant deux flèches).
        Elle tourne progressivement vers la direction visée et la garde quand on relâche.
        """
        if self.__player.estMort() or not self.entreesLocalesActives:
            return
        touches = pygame.key.get_pressed()
        visee = pygame.Vector2()
        for action, vecteur in [("Lampe haut", (0, -1)), ("Lampe bas", (0, 1)), ("Lampe gauche", (-1, 0)), ("Lampe droite", (1, 0))]:
            if touches[config.touches[action]]:
                visee += pygame.Vector2(vecteur)
        if visee.length_squared() == 0:
            return  # aucune flèche (ou deux opposées) : la lampe reste où elle est
        self.__player.directionVue = tournerVers(self.__player.directionVue, visee.normalize(), config.vitesseRotationLampe * dt)

    # region Actions des joueurs
    def __executerAction(self, joueur: Player, action: str) -> None:
        if joueur.estMort():
            return
        if action == "Tirer":
            self.__tirer(joueur)
        elif action == "Recharger":
            self.__recharger(joueur)
        elif action == "Flash":
            self.flash(joueur)
        elif action == "Fusee":
            self.__lancer(joueur, "fusee")
        elif action == "Leurre":
            self.__lancer(joueur, "leurre")

    def __tirer(self, joueur: Player) -> None:
        if joueur.munition_barillet != 0:
            joueur.munition_barillet -= 1
            self.__bulletList.append(Bullet(joueur.getPosition(), joueur.directionVue))
            self.__statistiques["tirs"] += 1
            self.__bus.publier(evenements.TIR, joueur=joueur, direction=pygame.Vector2(joueur.directionVue))
            self.faireDuBruit(joueur.getPosition(), config.bruitTir)
            if joueur.munition_barillet == 0:
                self.__bus.publier(evenements.DERNIER_TIR, joueur=joueur)
        else:
            self.__bus.publier(evenements.TIR_VIDE, joueur=joueur)

    def __recharger(self, joueur: Player) -> None:
        if joueur.commencerRecharge():
            self.__bus.publier(evenements.RECHARGE_DEBUT, joueur=joueur)
        elif joueur.munition_total == 0 and not joueur.enRecharge():
            self.__bus.publier(evenements.TIR_VIDE, joueur=joueur)

    def flash(self, joueur: Player = None) -> bool:
        """
        Surcharge de la lampe : éblouit tous les monstres en vue, brûle les fantômes, fait fuir le rôdeur.
        :return: True si le flash a eu lieu
        """
        joueur = joueur or self.__player
        if not joueur.flasher():
            self.__bus.publier(evenements.POUVOIR_INDISPONIBLE, joueur=joueur)
            return False
        position = joueur.getPosition()
        self.__bus.publier(evenements.FLASH, joueur=joueur, position=position)
        self.faireDuBruit(position, config.bruitFlash)
        for ennemi in self.__listEnnemi:
            if ennemi.estMort() or ennemi.estCache() or ennemi.getPosition().distance_to(position) > config.porteeFlash:
                continue
            if isinstance(ennemi, FeuFollet):
                # Le flash dissipe le feu follet : la lumière qu'il avait volée revient au joueur
                joueur.opacite = min(config.opaciteMax, joueur.opacite + ennemi.lumiereVolee * config.opaciteMax)
                self.__blesser(joueur, ennemi, ennemi.health)
                continue
            if not self.__enLigneDeVue(position, ennemi.getPosition()):
                continue
            ennemi.etourdir(config.dureeEtourdissement)
            ennemi.effrayer(config.dureeEtourdissement + 1.5)
            if isinstance(ennemi, Fantome):
                self.__blesser(joueur, ennemi, config.degatsFlashFantome)
        return True

    def __lancer(self, joueur: Player, type: str) -> bool:
        if type == "fusee" and joueur.fusees > 0:
            joueur.fusees -= 1
            evenement = evenements.FUSEE_LANCEE
        elif type == "leurre" and joueur.leurres > 0:
            joueur.leurres -= 1
            evenement = evenements.LEURRE_LANCE
        else:
            self.__bus.publier(evenements.POUVOIR_INDISPONIBLE, joueur=joueur)
            return False
        objet = ObjetLance(type, joueur.getPosition(), joueur.directionVue)
        objet.id = self.__nouvelId()
        self.__objets.append(objet)
        self.__bus.publier(evenement, joueur=joueur, objet=objet)
        return True

    def __blesser(self, joueur: Player, ennemi: Ennemi, degats: int) -> None:
        ennemi.subirDegats(degats)
        self.__statistiques["touches"] += 1
        if ennemi.estMort():
            self.__statistiques["monstresTues"] += 1
            self.__bus.publier(evenements.ENNEMI_MORT, joueur=joueur, ennemi=ennemi)
        else:
            self.__bus.publier(evenements.ENNEMI_TOUCHE, joueur=joueur, ennemi=ennemi)
    # endregion

    def gererEvenement(self, event) -> str:
        """
        :return: nom de la scène suivante ("jeu" pour rester en partie)
        """
        if event.type == pygame.KEYDOWN:
            if self.entreesLocalesActives:
                for action in ACTIONS_PONCTUELLES:
                    if event.key == config.touches[action]:
                        if self.__mode == CLIENT:
                            self.__actionsEnAttente.append(action)  # c'est l'hôte qui l'exécutera
                        else:
                            self.__executerAction(self.__player, action)

            if event.key == pygame.K_ESCAPE:
                return "pause"
            if config.debug and event.key == config.touchePhenomeneDebug and self.__mode != CLIENT:
                # Mode test : déclenche le phénomène suivant tout de suite
                noms = list(config.dureesPhenomenes)
                actif = self.__phenomenes.actif()
                self.declencherPhenomene(noms[(noms.index(actif) + 1) % len(noms)] if actif in noms else noms[0])
            if event.key == config.combinaisonToucheDebug[config.toucheValiderDebug]:
                if config.toucheValiderDebug + 1 == len(config.combinaisonToucheDebug):
                    config.debug = not config.debug
                else:
                    config.toucheValiderDebug += 1
            else:
                config.toucheValiderDebug = 0
        elif event.type == pygame.KEYUP:
            config.toucheValiderDebug = 0

        return "jeu"

    def __mettreAJourObjets(self, dt) -> None:
        grille = self.__labyrinthe.grille
        for objet in self.__objets:
            if objet.mettreAJour(dt, grille):
                self.faireDuBruit(objet.position, config.bruitLeurre)
                self.__bus.publier(evenements.LEURRE_JOUE, joueur=self.__player, position=pygame.Vector2(objet.position))
            self.__calculerLumiereObjet(objet)
        self.__objets = [objet for objet in self.__objets if objet.estActif()]

    def __calculerLumiereObjet(self, objet: ObjetLance) -> None:
        if objet.type == "fusee" and (objet.estEnMouvement() or not objet.polygone):
            objet.polygone = polygoneVisibilite(self.__labyrinthe.grille, objet.position, 0, math.tau, 48,
                                                config.rayonLumiereFusee, config.penetrationLumiereMur)

    def __plusProche(self, position: pygame.Vector2) -> Player | None:
        vivants = self.__vivants()
        return min(vivants, key=lambda joueur: joueur.getPosition().distance_squared_to(position)) if vivants else None

    def __mettreAJourEnnemis(self, dt) -> None:
        contexte = self.__contexte
        conseils = None
        vivants = self.__vivants()
        for ennemi in self.__listEnnemi:
            if ennemi.health <= 0:
                continue
            ennemi.mettreAJour(dt)
            if ennemi.recul.length_squared() > 0:
                self.__deplacerAvecCollision(ennemi, ennemi.recul, 1, dt)

            # Chaque monstre s'occupe du joueur vivant le plus proche
            cible = self.__plusProche(ennemi.getPosition())
            if cible is None:
                continue
            contexte.joueur = cible
            contexte.lampeEteinte = cible.lampe.estCoupee()

            direction, vitesse = ennemi.decider(contexte, dt)
            if vitesse > 0 and direction.length_squared() > 0:
                self.__deplacerAvecCollision(ennemi, direction, vitesse * self.__phenomenes.facteurVitesseMonstres(), dt)
            for signal in ennemi.consommerSignaux():
                self.__bus.publier(evenements.SIGNAL_MONSTRE, ennemi=ennemi, signal=signal)

            distanceLocale = ennemi.getPosition().distance_to(self.__player.getPosition())
            if ennemi.etat in (TRAQUE, CHARGE) and distanceLocale < 6:
                sons.repeter("poursuite", max(0.2, 1 - distanceLocale / 6), sons.cote(self.__player, ennemi))

            if isinstance(ennemi, Hurleur) and ennemi.consommerCri():
                self.__bus.publier(evenements.CRI, joueur=cible, ennemi=ennemi)
                self.faireDuBruit(cible.getPosition(), config.bruitCri, visible=False)
                self.__bus.publier(evenements.MESSAGE, texte="Un hurlement... Tout le labyrinthe sait où vous êtes.")

            for joueur in vivants:
                if joueur.estMort() or not ennemi.toucheEntite(joueur):
                    continue
                contexte.joueur, contexte.lampeEteinte = joueur, joueur.lampe.estCoupee()
                if ennemi.attaqueAutorisee(contexte) and ennemi.attaque(joueur):
                    if isinstance(ennemi, FeuFollet):
                        self.__bus.publier(evenements.LAMPE_VOLEE, joueur=joueur, ennemi=ennemi)
                        continue
                    self.__bus.publier(evenements.JOUEUR_BLESSE, joueur=joueur, source=ennemi)
                    if joueur.estMort() and len(self.__joueurs) > 1:
                        numero = self.__joueurs.index(joueur) + 1
                        self.__bus.publier(evenements.JOUEUR_TOMBE, joueur=joueur)
                        self.__bus.publier(evenements.MESSAGE, texte=f"J{numero} est tombé !")

            # Première rencontre avec ce type de monstre : un conseil, une seule fois par partie
            proche = min((ennemi.getPosition().distance_to(j.getPosition()) for j in vivants), default=99)
            visible = not ennemi.estCache() and not ennemi.estSilencieux()
            if ennemi.name not in self.__rencontres and visible and proche < 4.5 and (
                    proche < 1.5 or ennemi.lueur() is not None or self.eclaire(ennemi.getPosition())):
                self.__rencontres.add(ennemi.name)
                conseils = conseils or conseilsRencontre()
                if ennemi.name in conseils:
                    self.__bus.publier(evenements.MESSAGE, texte=conseils[ennemi.name])

            for bullet in self.__bulletList[:]:
                if not ennemi.estMort() and ennemi.estTouchable() and bullet.toucheEnnemi(ennemi):
                    self.__bulletList.remove(bullet)
                    self.__blesser(self.__plusProche(bullet.getPosition()) or self.__player, ennemi, config.bullet_damage)

    # region Phénomènes
    def declencherPhenomene(self, nom: str) -> None:
        """Déclenche un phénomène tout de suite (tests, mode debug)"""
        self.__phenomenes.declencher(nom)
        self.__declencherPhenomene(nom)

    def __declencherPhenomene(self, nom: str) -> None:
        self.__bus.publier(evenements.PHENOMENE, phenomene=nom)
        self.__bus.publier(evenements.MESSAGE, texte=config.messagesPhenomenes[nom])
        if nom == PANNE:
            for joueur in self.__joueurs:
                joueur.lampe.forcerCoupure(config.dureesPhenomenes[PANNE])
        elif nom == SEISME:
            self.__seisme()
        elif nom == HORDE:
            self.__eclosion()
        elif nom == AUBAINE:
            self.__aubaine()

    def __aleatoire(self) -> random.Random:
        return random.Random(self.__labyrinthe.recupGraine() * 101 + int(self.__horloge.maintenant() * 1000))

    def __casesAutourDesJoueurs(self, minimum: int, maximum: int) -> list[tuple[int, int]]:
        """Cases vides à une distance de marche entre minimum et maximum d'un des joueurs vivants"""
        grille = self.__labyrinthe.grille
        cases = set()
        for joueur in self.__vivants():
            champ = self.__cartes.depuis(case(joueur.getPosition()))
            cases |= {(x, y) for x in range(len(grille)) for y in range(len(grille[0]))
                      if minimum <= champ[x][y] <= maximum and grille[x][y] == config.caseVide}
        return sorted(cases)

    def __seisme(self) -> None:
        """Des murs s'effondrent près des joueurs : de nouveaux passages s'ouvrent"""
        grille = self.__labyrinthe.grille
        tailleX, tailleY = len(grille), len(grille[0])
        torches = {tuple(torche["mur"]) for torche in self.__decor.get("torches", [])}
        positions = [joueur.getPosition() for joueur in self.__vivants()]
        candidats = []
        for i in range(1, tailleX - 1):
            for j in range(1, tailleY - 1):
                if grille[i][j] != config.caseMur or (i, j) in torches:
                    continue
                horizontal = not estBloquant(grille[i - 1][j]) and not estBloquant(grille[i + 1][j])
                vertical = not estBloquant(grille[i][j - 1]) and not estBloquant(grille[i][j + 1])
                if (horizontal or vertical) and any(p.distance_to((i + 0.5, j + 0.5)) < 7 for p in positions):
                    candidats.append((i, j))
        aleatoire = self.__aleatoire()
        aleatoire.shuffle(candidats)
        for i, j in candidats[:aleatoire.randint(*config.mursSeisme)]:
            self.__abattreMur(i, j)
        self.__actualiserMurs()

    def __abattreMur(self, i: int, j: int) -> None:
        self.__labyrinthe.grille[i][j] = config.caseVide
        self.__mursOuverts.append([i, j])
        self.__bus.publier(evenements.MUR_EFFONDRE, position=pygame.Vector2(i + 0.5, j + 0.5))

    def __actualiserMurs(self) -> None:
        """Le labyrinthe a changé : collisions, chemins des monstres et affichage sont recalculés"""
        self.__collision.murs_depuis_grille(self.__labyrinthe.grille, config.tailleCaseRendu)
        self.__cartes = CartesDistances(self.__labyrinthe.grille)
        self.__contexte = self.__creerContexte()
        self.__vue.actualiserGrille()

    def __eclosion(self) -> None:
        """Un nid d'araignées éclot, pas trop loin des joueurs"""
        cases = self.__casesAutourDesJoueurs(6, 12) or self.__casesAutourDesJoueurs(3, 99)
        if not cases:
            return
        x, y = self.__aleatoire().choice(cases)
        for k in range(config.araigneesParNid):
            angle = k * math.tau / config.araigneesParNid
            position = pygame.Vector2(x + 0.5 + 0.2 * math.cos(angle), y + 0.5 + 0.2 * math.sin(angle))
            self.__descriptionMonstres.append(["Araignee", position.x, position.y])
            self.__listEnnemi.append(Araignee(position))

    def __aubaine(self) -> None:
        """Quelques objets utiles apparaissent dans les environs"""
        cases = self.__casesAutourDesJoueurs(3, 10)
        aleatoire = self.__aleatoire()
        aleatoire.shuffle(cases)
        types = [TypeItem.PILE, TypeItem.MUNITION, TypeItem.BANDAGE, TypeItem.FUSEE, TypeItem.LEURRE]
        for x, y in cases[:config.objetsAubaine]:
            item = Items(aleatoire.choice(types), pygame.Vector2(x + 0.5, y + 0.5))
            item.id = self.__nouvelId()
            self.__listItems.append(item)
    # endregion

    def updateJeu(self, dt) -> str:
        """
        Simule une image de jeu (seul ou en hôte)
        :param dt: temps de jeu écoulé (en secondes, déjà borné par l'horloge)
        :return: nom de la scène suivante ("jeu", "finVictoire" ou "finDefaite")
        """
        if self.__arretImpact > 0:
            # Arrêt sur impact : le monde se fige une fraction de seconde
            self.__arretImpact -= dt
            return "jeu"

        for joueur in self.__vivants():
            if joueur.mettreAJourRecharge(dt):
                self.__bus.publier(evenements.RECHARGE_FIN, joueur=joueur)
            joueur.mettreAJourPouvoirs(dt)
            joueur.mettreAJourOpacite(dt)

        nouveau = self.__phenomenes.mettreAJour(dt)
        if nouveau is not None:
            self.__declencherPhenomene(nouveau)

        self.__orienterLampe(dt)
        mouvement = self.__player_mouvement(dt)
        for index in range(len(self.__joueurs)):
            self.__mettreAJourLampe(index, dt)
        self.__mettreAJourObjets(dt)
        for bruit in self.__bruits:
            bruit[2] += dt
        self.__bruits = [bruit for bruit in self.__bruits if bruit[2] <= config.dureeBruit]
        self.__contexte = self.__creerContexte()
        sons.jouerSonsJeu(self.__player, self.__listEnnemi, self.__fin, dt)

        self.__mettreAJourEnnemis(dt)

        for item in self.__listItems[:]:
            preneur = next((joueur for joueur in self.__vivants() if item.toucheEntite(joueur)), None)
            if item.mettreAJour(dt, preneur is not None):
                preneur.appliquerItem(item)
                self.__listItems.remove(item)
                self.__statistiques["objets"] += 1
                self.__bus.publier(evenements.OBJET_RAMASSE, joueur=preneur, typeItem=item.typeItem)
                if item.typeItem == TypeItem.CLE:
                    for joueur in self.__joueurs:
                        joueur.aCle = True  # la clé est à toute l'équipe
                    self.__bus.publier(evenements.SORTIE_OUVERTE, joueur=preneur)
                    self.__bus.publier(evenements.MESSAGE, texte="La clé ! La sortie est ouverte. Fuyez.")
            elif item.progression() > 0 and preneur is self.__player:
                sons.repeter("ramassage")

        for bullet in self.__bulletList[:]:
            bullet.deplacer(dt)
            if self.__collision.bullet_touche_mur(bullet.collisionRect):
                self.__bulletList.remove(bullet)
                self.__bus.publier(evenements.IMPACT_MUR, position=bullet.getPosition())

        self.__vue.mettreAJour(dt, self.__player.getPosition(), mouvement, self.recupPolygoneLampe(),
                               self.__player.lampe.intensite(), self.__objets)

        if not self.__vivants():
            self.__bus.publier(evenements.DEFAITE, statistiques=self.recupStatistiques())
            return "finDefaite"
        self.__tempsAvantMessageSortie = max(0.0, self.__tempsAvantMessageSortie - dt)
        for joueur in self.__vivants():
            if not joueur.toucheEntite(self.__fin):
                continue
            if joueur.aCle:
                self.__bus.publier(evenements.VICTOIRE, statistiques=self.recupStatistiques())
                return "finVictoire"
            if self.__tempsAvantMessageSortie <= 0:
                self.__tempsAvantMessageSortie = 3.0
                self.__bus.publier(evenements.SORTIE_SCELLEE, joueur=joueur)
                self.__bus.publier(evenements.MESSAGE, texte="La sortie est scellée. Il vous faut la clé.")
        return "jeu"

    # region Réseau : hôte
    def exporterEtat(self) -> dict:
        """Photo du monde envoyée aux clients (nombres arrondis, listes plutôt que dictionnaires : c'est compact)"""
        joueurs = []
        for joueur in self.__joueurs:
            direction, enMouvement, tempsAnimation = joueur.recupAnimation()
            position, vue = joueur.getPosition(), joueur.directionVue
            joueurs.append([arrondi(position.x), arrondi(position.y), arrondi(vue.x), arrondi(vue.y), joueur.health,
                            arrondi(joueur.opacite), arrondi(joueur.lampe.intensite()), direction, enMouvement,
                            arrondi(tempsAnimation), joueur.munition_barillet, joueur.munition_total,
                            arrondi(joueur.endurance), joueur.estEssouffle(), arrondi(joueur.rechargeFlash),
                            joueur.fusees, joueur.leurres, arrondi(joueur.recupTempsRecharge())])
        ennemis = []
        for ennemi in self.__listEnnemi:
            position = ennemi.getPosition()
            ennemis.append([arrondi(position.x), arrondi(position.y), ennemi.health, ennemi.etat,
                            arrondi(ennemi.tempsEtourdi), arrondi(ennemi.recupTempsAnimation()),
                            arrondi(getattr(ennemi, "tempsPreparation", getattr(ennemi, "tempsPhase", 0.0))),
                            nomType(ennemi), arrondi(getattr(ennemi, "lumiereVolee", 0.0))])
        return {"t": "etat", "temps": arrondi(self.__horloge.maintenant()), "j": joueurs, "e": ennemis,
                "i": [[item.id, item.typeItem.value, arrondi(item.getPosition().x), arrondi(item.getPosition().y),
                       arrondi(item.progression())] for item in self.__listItems],
                "b": [[arrondi(b.getPosition().x), arrondi(b.getPosition().y), arrondi(b.direction.x), arrondi(b.direction.y)]
                      for b in self.__bulletList],
                "o": [[objet.id, objet.type, arrondi(objet.position.x), arrondi(objet.position.y), arrondi(objet.tempsRestant)]
                      for objet in self.__objets],
                "cle": self.__player.aCle, "stats": self.recupStatistiques(),
                "ph": [self.__phenomenes.actif(), arrondi(self.__phenomenes.restant()), self.__phenomenes.duree()],
                "murs": self.__mursOuverts}

    def recevoirJoueurDistant(self, index: int, message: dict) -> None:
        """Mouvements, bruits et actions envoyés par le client qui contrôle le joueur index"""
        if not 0 <= index < len(self.__joueurs):
            return
        joueur = self.__joueurs[index]
        if joueur.estMort():
            return
        joueur.setPosition(pygame.Vector2(message["x"], message["y"]))
        vue = pygame.Vector2(message["dvx"], message["dvy"])
        if vue.length_squared() > 0:
            joueur.directionVue = vue.normalize()
        joueur.definirAnimation(message["dir"], message["mvt"], message["anim"])
        joueur.definirEndurance(message["end"], message["ess"])
        for x, y, rayon, visible in message.get("bruits", []):
            self.faireDuBruit(pygame.Vector2(x, y), rayon, visible=False)  # le client a déjà affiché son onde
        for action in message.get("appuis", []):
            if action in ACTIONS_PONCTUELLES:
                self.__executerAction(joueur, action)

    def deconnecterJoueur(self, index: int) -> None:
        """Un client est parti : son personnage s'effondre (il ne reviendra pas)"""
        if 0 <= index < len(self.__joueurs) and not self.__joueurs[index].estMort():
            self.__joueurs[index].health = 0
            self.__bus.publier(evenements.MESSAGE, texte=f"J{index + 1} s'est déconnecté.")
    # endregion

    # region Réseau : client
    def appliquerEtat(self, etat: dict) -> None:
        """Recopie l'état reçu de l'hôte (sauf le déplacement du joueur local, calculé ici pour ne sentir aucun retard)"""
        for index, donnees in enumerate(etat["j"][:len(self.__joueurs)]):
            (x, y, dvx, dvy, vie, opacite, intensite, direction, enMouvement, tempsAnimation, barillet, reserve,
             endurance, essouffle, rechargeFlash, fusees, leurres, tempsRecharge) = donnees
            joueur = self.__joueurs[index]
            if index != self.__indexLocal or joueur.estMort() or vie <= 0:
                joueur.setPosition(pygame.Vector2(x, y))
                joueur.directionVue = pygame.Vector2(dvx, dvy) if dvx or dvy else joueur.directionVue
                joueur.definirAnimation(direction, enMouvement, tempsAnimation)
                joueur.definirEndurance(endurance, essouffle)
            joueur.health = vie
            joueur.opacite = opacite
            joueur.lampe.definirIntensite(intensite)
            joueur.munition_barillet, joueur.munition_total = barillet, reserve
            joueur.rechargeFlash, joueur.fusees, joueur.leurres = rechargeFlash, fusees, leurres
            joueur.definirTempsRecharge(tempsRecharge)
            joueur.aCle = etat["cle"]

        for index, (x, y, vie, etatIA, etourdi, tempsAnimation, preparation, nom, lumiereVolee) in enumerate(etat["e"]):
            if index >= len(self.__listEnnemi):
                # Monstre apparu en cours de partie chez l'hôte (éclosion)
                self.__listEnnemi.append(TYPES_MONSTRES[nom](pygame.Vector2(x, y)))
            ennemi = self.__listEnnemi[index]
            ennemi.setPosition(pygame.Vector2(x, y))
            ennemi.health, ennemi.etat, ennemi.tempsEtourdi = vie, etatIA, etourdi
            ennemi.definirTempsAnimation(tempsAnimation)
            if isinstance(ennemi, Hurleur):
                ennemi.tempsPreparation = preparation
            elif isinstance(ennemi, Fouisseur):
                ennemi.tempsPhase = preparation
            elif isinstance(ennemi, FeuFollet):
                ennemi.lumiereVolee = lumiereVolee

        nom, restant, duree = etat.get("ph", [None, 0, 0])
        self.__phenomenes.definir(nom, restant, duree)
        murs = etat.get("murs", [])
        if len(murs) > len(self.__mursOuverts):
            for i, j in murs[len(self.__mursOuverts):]:
                self.__labyrinthe.grille[i][j] = config.caseVide
                self.__mursOuverts.append([i, j])
            self.__actualiserMurs()

        items = {item.id: item for item in self.__listItems}
        nouveaux = []
        for identifiant, type, x, y, progression in etat["i"]:
            item = items.get(identifiant)
            if item is None:
                item = Items(TypeItem(type), pygame.Vector2(x, y))
                item.id = identifiant
            item.definirProgression(progression)
            nouveaux.append(item)
        self.__listItems = nouveaux

        self.__bulletList = [Bullet(pygame.Vector2(x, y), pygame.Vector2(dx, dy)) for x, y, dx, dy in etat["b"]]

        objets = {objet.id: objet for objet in self.__objets}
        nouveauxObjets = []
        for identifiant, type, x, y, tempsRestant in etat["o"]:
            objet = objets.get(identifiant)
            if objet is None:
                objet = ObjetLance(type, pygame.Vector2(x, y), pygame.Vector2())
                objet.id = identifiant
            if objet.position.distance_squared_to((x, y)) > 1e-6:
                objet.polygone = []  # elle a bougé : on recalculera sa lumière
            objet.position = pygame.Vector2(x, y)
            objet.tempsRestant = tempsRestant
            nouveauxObjets.append(objet)
        self.__objets = nouveauxObjets
        self.__statistiques = {cle: valeur for cle, valeur in etat.get("stats", {}).items() if cle not in ("temps", "graine")}

    def updateClient(self, dt) -> str:
        """Une image côté client : déplacement local, lumières et affichage (le reste vient de l'hôte)"""
        self.__horloge.avancer(dt)
        self.__orienterLampe(dt)
        mouvement = self.__player_mouvement(dt)
        for index in range(len(self.__joueurs)):
            self.__mettreAJourLampe(index, dt, simuler=False)
        for objet in self.__objets:
            self.__calculerLumiereObjet(objet)
        sons.jouerSonsJeu(self.__player, self.__listEnnemi, self.__fin, dt)
        self.__vue.mettreAJour(dt, self.__player.getPosition(), mouvement, self.recupPolygoneLampe(),
                               self.__player.lampe.intensite(), self.__objets)
        return "jeu"

    def etatPourHote(self) -> dict:
        """Ce que le client envoie à l'hôte : son déplacement, ses bruits et ses actions depuis le dernier envoi"""
        joueur = self.__player
        direction, enMouvement, tempsAnimation = joueur.recupAnimation()
        message = {"t": "joueur", "x": arrondi(joueur.getPosition().x), "y": arrondi(joueur.getPosition().y),
                   "dvx": arrondi(joueur.directionVue.x), "dvy": arrondi(joueur.directionVue.y),
                   "dir": direction, "mvt": enMouvement, "anim": arrondi(tempsAnimation),
                   "end": arrondi(joueur.endurance), "ess": joueur.estEssouffle(),
                   "bruits": self.__bruitsEnAttente, "appuis": self.__actionsEnAttente}
        self.__bruitsEnAttente, self.__actionsEnAttente = [], []
        return message
    # endregion

    def dessiner(self) -> None:
        # Dessine le plateau de jeu avec les character (la caméra est mise à jour dans updateJeu)
        autres = [joueur for joueur in self.__joueurs if joueur is not self.__player]
        self.__vue.dessiner([self.__player] + autres + [self.__fin] + self.__listItems + self.__bulletList + self.__listEnnemi,
                            self.etatRendu())
