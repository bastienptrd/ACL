import math
import random

import config
import sons
import pygame

from model.Bullet import Bullet
from model.chemin import CartesDistances
from model.Collision import Collisions
from model.Ennemi import *
from model import cartes as generateursCartes
from model.directeur import ACTION_FIN_REPIT, ACTION_REPIT, ACTION_TRAQUE, Directeur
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
ACTIONS_PONCTUELLES = ("Tirer", "Recharger", "Flash", "Fusee", "Leurre", "Pouvoir", "Arme suivante", "Signaler", "Ultime")
# Armes qu'on peut trouver dans le labyrinthe
ARMES_TROUVABLES = tuple(nom for nom in config.ordreArmes if nom not in config.armesNonTrouvables)


def choisirArme(aleatoire) -> str:
    """Tire une arme au hasard : les plus folles sont les plus rares"""
    poids = [config.poidsRaretes[config.armes[nom].get("rarete", 0)] / sum(1 for autre in ARMES_TROUVABLES
             if config.armes[autre].get("rarete", 0) == config.armes[nom].get("rarete", 0)) for nom in ARMES_TROUVABLES]
    return aleatoire.choices(ARMES_TROUVABLES, weights=poids)[0]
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
        "Rat": "Des rats. Seuls, ils fuient. En bande, ils mordent.",
        "Goule": "Une goule. Elle préfère les cadavres et les autres monstres... Ne la provoquez pas.",
        "Gardien": "LE GARDIEN. Il garde la clé. Esquivez ses charges, fuyez quand il frappe le sol.",
        "Etranger": "Une silhouette vous observe... Éclairez-la sans détourner la lampe.",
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
        self.__cadavres : list[list] = []  # [position, temps restant] : la nourriture des goules
        self.__tempsAvantNaissance = config.intervalleNaissanceRats
        self.__prochainSignal = {}
        self.__elan = pygame.Vector2()
        self.__rechargeTeleporteur = 0.0
        self.__eboulements: list = []  # [position, temps restant]
        self.__tempsAvantEboulement = random.uniform(*config.intervalleEboulement)
        self.__tempsAvantTombe = config.intervalleTombe
        self.__monstresTombes = 0
        self.__vague = 0
        self.__tempsAvantVague = config.pauseEntreVagues
        self.__monstresVague: list = []
        self.__brulureLave: dict = {}
        self.__ralenti = 0.0
        self.__noms: list[str] = []
        self.__carte = "labyrinthe"
        self.__extrasCarte: dict = {}
        self.__modeJeu = "coop"
        self.__scores: list[int] = []
        self.__tempsAvantArmePvp = 0.0
        self.__directeur = Directeur(self.__difficulte)
        self.__vieAvant: dict = {}  # pour mesurer les dégâts subis à chaque image
        self.__tempsAvantAide = config.intervalleAide
        self.__aidesRestantes = config.aidesMaxDifficulte[self.__difficulte]
        self.__series: dict = {}  # id(joueur) -> [éliminations enchaînées, temps de la dernière]
        self.__chapitre : int | None = None  # chapitre de l'histoire (None : partie libre)
        self.__tirAllie = False
        self.__tirsMaintenus : dict[int, bool] = {}  # armes automatiques : la détente reste enfoncée
        self.__campagne = None  # fragments et runes déjà trouvés (pour cacher les nouveaux)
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

    def __creerJoueurs(self, nombre: int, depart: pygame.Vector2, classes: list = None) -> None:
        self.__joueurs = []
        classes = list(classes or [])
        for k in range(max(1, nombre)):
            decalage = pygame.Vector2(config.decalagesDepart[k % len(config.decalagesDepart)]) if nombre > 1 else pygame.Vector2()
            self.__joueurs.append(Player(depart + decalage, classes[k] if k < len(classes) else "survivante"))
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
        self.__cadavres = []
        self.__tirsMaintenus = {}
        self.__tempsAvantNaissance = config.intervalleNaissanceRats
        self.__prochainSignal = {}
        self.__elan = pygame.Vector2()
        self.__rechargeTeleporteur = 0.0
        self.__eboulements: list = []  # [position, temps restant]
        self.__tempsAvantEboulement = random.uniform(*config.intervalleEboulement)
        self.__tempsAvantTombe = config.intervalleTombe
        self.__monstresTombes = 0
        self.__vague = 0
        self.__tempsAvantVague = config.pauseEntreVagues
        self.__monstresVague: list = []
        self.__brulureLave: dict = {}
        self.__ralenti = 0.0
        self.__sanctuaires: list = []  # [position, temps restant]
        self.__explosionsDifferees: list = []  # [délai, position, tireur]
        self.__zonesClient: list = []
        self.__soinsCumules: dict = {}
        self.__directeur = Directeur(self.__difficulte)
        self.__vieAvant: dict = {}  # pour mesurer les dégâts subis à chaque image
        self.__tempsAvantAide = config.intervalleAide
        self.__aidesRestantes = config.aidesMaxDifficulte[self.__difficulte]
        self.__series: dict = {}  # id(joueur) -> [éliminations enchaînées, temps de la dernière]
        self.__vue.changerBiome(self.biome())
        self.__vue.changeGrille(grille)
        self.__decor = genererDecor(grille, self.__labyrinthe.recupGraine(), self.__difficulte,
                                    config.nombreLampadaires if self.__carte == "ville" else None)
        self.__vue.changerDecor(self.__decor)
        self.__vue.definirJoueurLocal(self.__player)
        sons.joueurLocal = self.__player
        self.__vue.placerCamera(self.__player.getPosition())
        sons.couperTout()  # nouvelle partie : on coupe les sons de la précédente
        for index in range(len(self.__joueurs)):
            self.__mettreAJourLampe(index, 0)
        self.__contexte = self.__creerContexte()

    def definirCampagne(self, campagne) -> None:
        """Ce que les joueurs ont déjà découvert : on ne cache que les fragments et runes manquants"""
        self.__campagne = campagne

    def __composition(self, difficulte: int) -> dict:
        if self.__modeJeu != "coop":
            return {"Rat": 3}  # en PvP, les vrais monstres, ce sont les autres joueurs
        if self.__chapitre is None and self.__carte != "labyrinthe":
            # Chaque carte a sa faune, plus ou moins nombreuse selon la difficulté
            facteur = (0.7, 1.0, 1.35)[difficulte]
            return {nom: (nombre if nom == "Etranger" else max(1, round(nombre * facteur)))
                    for nom, nombre in config.cartes[self.__carte].get("monstres", {}).items()}
        if self.__chapitre is None:
            composition = dict(config.compositionMonstresDifficulte[difficulte])
            composition.update({"Rat": 4 + 2 * difficulte, "Goule": 1})
            return composition
        composition = {}
        for nom, nombre in config.chapitres[self.__chapitre]["monstres"].items():
            if nom not in ("Gardien", "Etranger") and nombre > 0:
                nombre = max(1, nombre + (difficulte - 1) * (2 if nom == "Rat" else 1))
            composition[nom] = nombre
        return composition

    def initialiserVariable(self, difficulte : int = 0, graine : int = None, nombreJoueurs : int = 1, mode : str = SOLO,
                            classes : list = None, chapitre : int = None, tirAllie : bool = False,
                            carte : str = "labyrinthe", modeJeu : str = "coop") -> None:
        """
        Nouvelle partie simulée sur cet ordinateur (seul ou en hôte d'une partie en réseau)
        :param difficulte: Entier représentant la difficulté
        :param graine: Graine du labyrinthe (aléatoire si None)
        :param nombreJoueurs: nombre de joueurs (le joueur 0 est celui de cet ordinateur)
        :param classes: classe de chaque joueur
        :param chapitre: chapitre de l'histoire (None : partie libre)
        :param tirAllie: les balles blessent aussi les coéquipiers
        """
        self.__noms = []
        self.__mode = mode
        self.__indexLocal = 0
        self.__difficulte = difficulte
        self.__chapitre = chapitre if chapitre is not None and 0 <= chapitre < len(config.chapitres) else None
        self.__tirAllie = bool(tirAllie)
        self.__modeJeu = modeJeu if modeJeu in config.modesJeu and nombreJoueurs > 1 else "coop"
        if self.__modeJeu != "coop":
            self.__chapitre = None  # le PvP se joue hors de l'histoire
            carte = carte if carte != "labyrinthe" else "arene"
        self.__carte = carte if carte in config.cartes and self.__chapitre is None else "labyrinthe"
        self.__extrasCarte = {}
        # initialisation du Labyrinthe (avec des boucles pour pouvoir semer les monstres)
        if self.__carte != "labyrinthe":
            largeur, hauteur = config.cartes[self.__carte]["taille"]
            agrandissement = config.agrandissementCartesDifficulte[difficulte]
            tailleLabyrintheX, tailleLabyrintheY = largeur + agrandissement, hauteur + agrandissement
        elif self.__chapitre is None:
            tailleLabyrintheX, tailleLabyrintheY = config.tailleLabyrintheDifficulte[difficulte]
        else:
            largeur, hauteur = config.chapitres[self.__chapitre]["taille"]
            tailleLabyrintheX, tailleLabyrintheY = max(9, largeur + 2 * (difficulte - 1)), max(9, hauteur + 2 * (difficulte - 1))
        self.__labyrinthe = Maze(tailleLabyrintheX, tailleLabyrintheY, graine)
        if self.__carte == "labyrinthe":
            self.__labyrinthe.creerLabyrinthe()
            self.__labyrinthe.remplacerMurObstacles(config.nombreObstacle)
            self.__labyrinthe.ouvrirBoucles(config.nombreBouclesDifficulte[difficulte])
        else:
            grilleCarte, debutCarte, finCarte, self.__extrasCarte = generateursCartes.generer(
                self.__carte, tailleLabyrintheX, tailleLabyrintheY, self.__labyrinthe.recupGraine())
            self.__labyrinthe = Maze(tailleLabyrintheX, tailleLabyrintheY, self.__labyrinthe.recupGraine(), debutCarte, finCarte)
            self.__labyrinthe.grille = grilleCarte
        grille = self.__labyrinthe.grille
        cartes = CartesDistances(grille)
        aleatoire = random.Random(self.__labyrinthe.recupGraine() * 31 + difficulte)

        debutLabyrinthe = self.__labyrinthe.recupDebut()
        finLabytinthe = self.__labyrinthe.recupFin()
        # + 0.5 pour placer le personnage au centre de la case
        positionInitiale = pygame.Vector2(debutLabyrinthe) + pygame.Vector2(0.5, 0.5)
        self.__creerJoueurs(nombreJoueurs, positionInitiale, classes)
        self.__scores = [0] * nombreJoueurs
        self.__tempsAvantArmePvp = config.intervalleArmesPvp

        # Les monstres apparaissent loin du départ (en distance de marche)
        champDepart = cartes.depuis(debutLabyrinthe)
        champFin = cartes.depuis(finLabytinthe)
        sol = [(x, y) for x in range(len(grille)) for y in range(len(grille[0])) if champDepart[x][y] >= 0]
        lointaines = [c for c in sol if champDepart[c[0]][c[1]] >= config.distanceApparitionMin and c != finLabytinthe]
        aleatoire.shuffle(lointaines)
        self.__descriptionMonstres = []
        composition = self.__composition(difficulte)
        campagne = self.__campagne
        rune = self.__chapitre if self.__chapitre is not None and self.__chapitre < config.nombreRunes else None
        if "Etranger" in composition and (rune is None or (campagne is not None and rune in campagne.runes)
                                          or aleatoire.random() > config.chanceEtranger):
            composition["Etranger"] = 0  # l'Étranger ne hante pas toutes les parties
        for nom, nombre in composition.items():
            for _ in range(nombre):
                if not lointaines:
                    break
                if nom in ("Rodeur", "Gardien", "Etranger"):
                    # Le rôdeur part du plus loin possible : il viendra à vous
                    lointaines.sort(key=lambda c: champDepart[c[0]][c[1]])
                    x, y = lointaines.pop()
                    aleatoire.shuffle(lointaines)
                else:
                    x, y = lointaines.pop()
                if nom in ("Araignee", "Rat"):
                    # Les araignées viennent en nid, les rats en bande
                    taille = config.araigneesParNid if nom == "Araignee" else min(3, nombre)
                    for k in range(taille):
                        angle = k * math.tau / taille
                        self.__descriptionMonstres.append([nom, x + 0.5 + 0.2 * math.cos(angle), y + 0.5 + 0.2 * math.sin(angle)])
                    if nom == "Rat":
                        break  # une seule bande par case : les rats suivants vont ailleurs
                else:
                    self.__descriptionMonstres.append([nom, x + 0.5, y + 0.5])
            if nom == "Rat":
                restants = composition[nom] - min(3, composition[nom])
                while restants > 0 and lointaines:
                    x, y = lointaines.pop()
                    for k in range(min(3, restants)):
                        self.__descriptionMonstres.append([nom, x + 0.3 + 0.2 * k, y + 0.5])
                    restants -= 3
        self.__listEnnemi = [self.__creerMonstre(nom, x, y) for nom, x, y in self.__descriptionMonstres]
        for ennemi in self.__listEnnemi:
            if isinstance(ennemi, Etranger):
                ennemi.rune = rune

        # Création des items
        typesItems = ([TypeItem.BANDAGE] * config.nombreBandageDifficulte[difficulte] + [TypeItem.PILE] * config.nombrePileDifficulte[difficulte]
                      + [TypeItem.MUNITION] * config.nombreMunitionDifficulte[difficulte] + [TypeItem.FUSEE] * config.nombreFuseeDifficulte[difficulte]
                      + [TypeItem.LEURRE] * config.nombreLeurreDifficulte[difficulte])

        # La clé est loin du départ ET de la sortie : il faut explorer
        candidatesCle = [c for c in sol if c not in (debutLabyrinthe, finLabytinthe) and grille[c[0]][c[1]] == config.caseVide]
        candidatesCle.sort(key=lambda c: min(champDepart[c[0]][c[1]], champFin[c[0]][c[1]]), reverse=True)
        caseCle = aleatoire.choice(candidatesCle[:max(1, len(candidatesCle) // 6)])
        gardien = any(isinstance(ennemi, Gardien) for ennemi in self.__listEnnemi)
        if gardien:
            typesItems += [TypeItem.MUNITION] * config.munitionsEnPlusGardien  # de quoi venir à bout du boss
        # Avec le Gardien, c'est lui qui a la clé : il faudra la lui prendre
        # Avec le Gardien, c'est lui qui a la clé ; au colisée, elle tombe après la dernière vague
        sansCle = gardien or self.__carte == "colisee" or self.__modeJeu != "coop"
        self.__listItems = [] if sansCle else [Items(TypeItem.CLE, pygame.Vector2(caseCle) + pygame.Vector2(0.5, 0.5))]

        # Armes à trouver, et peut-être une page du journal (une par partie au plus)
        speciaux = [Items(TypeItem.ARME, pygame.Vector2(), choisirArme(aleatoire))
                    for _ in range(config.armesTrouvablesDifficulte[difficulte] * (3 if self.__modeJeu != "coop" else 1))]
        fragment = campagne.fragmentManquant() if campagne is not None else 0
        if fragment is not None:
            speciaux.append(Items(TypeItem.FRAGMENT, pygame.Vector2(), fragment))
        typesItems = [(typeItem, None) for typeItem in typesItems] + [(item.typeItem, item.variante) for item in speciaux]

        casesItems = [c for c in self.__labyrinthe.choisirCaseItems(len(typesItems) + 1) if c != caseCle][:len(typesItems)]
        for (typeItem, variante), (x, y) in zip(typesItems, casesItems):
            self.__listItems.append(Items(typeItem, pygame.Vector2(x + 0.5, y + 0.5), variante))
        for item in self.__listItems:
            item.id = self.__nouvelId()

        self.__preparerMonde(positionInitiale)
        if gardien:
            self.__bus.publier(evenements.MESSAGE, texte="Le Gardien a la clé. Il faudra la lui arracher.")
        elif self.__chapitre is not None:
            self.__bus.publier(evenements.MESSAGE, texte=f"Chapitre {self.__chapitre + 1} : {config.chapitres[self.__chapitre]['titre']}. Trouvez la clé.")
        elif self.__carte != "labyrinthe":
            self.__bus.publier(evenements.MESSAGE, texte=f"{config.cartes[self.__carte]['titre']} : {config.cartes[self.__carte]['description']}")
        else:
            self.__bus.publier(evenements.MESSAGE, texte="La sortie est scellée. Trouvez la clé.")

    def __creerMonstre(self, nom: str, x: float, y: float) -> Ennemi:
        """
        Crée un monstre ajusté à la difficulté (vie et dégâts) ; le Gardien s'adapte en plus au nombre de joueurs.
        Fait de la même façon chez l'hôte et chez les clients (pour la barre de vie du boss).
        """
        ennemi = TYPES_MONSTRES[nom](pygame.Vector2(x, y))
        facteurVie = config.vieMonstresDifficulte[self.__difficulte]
        if isinstance(ennemi, Gardien):
            nombre = max(1, len(self.__joueurs))
            facteurVie *= config.vieGardienParJoueurs[min(nombre, len(config.vieGardienParJoueurs)) - 1]
        ennemi.healthMax = max(1, round(ennemi.healthMax * facteurVie))
        ennemi.health = ennemi.healthMax
        ennemi.degatAttaque = max(1, round(ennemi.degatAttaque * config.degatsMonstresDifficulte[self.__difficulte]))
        return ennemi

    def definirNoms(self, noms: list[str]) -> None:
        """Pseudos des joueurs, dans l'ordre (J1 = l'hôte)"""
        self.__noms = [str(nom)[:config.longueurMaxPseudo] for nom in noms]

    def nomJoueur(self, joueur: Player) -> str:
        index = self.__joueurs.index(joueur) if joueur in self.__joueurs else 0
        return self.__noms[index] if index < len(self.__noms) and self.__noms[index] else f"J{index + 1}"

    def recupNoms(self) -> list[str]:
        return [self.nomJoueur(joueur) for joueur in self.__joueurs]

    def exporterDebut(self) -> dict:
        """Tout ce qu'un client doit savoir pour construire la même partie"""
        labyrinthe = self.__labyrinthe
        return {"t": "debut", "graine": labyrinthe.recupGraine(), "difficulte": self.__difficulte,
                "nombreJoueurs": len(self.__joueurs), "grille": labyrinthe.grille,
                "debutCase": list(labyrinthe.recupDebut()), "finCase": list(labyrinthe.recupFin()),
                "monstres": [[nom, arrondi(x), arrondi(y)] for nom, x, y in self.__descriptionMonstres],
                "classes": [joueur.classe for joueur in self.__joueurs], "chapitre": self.__chapitre,
                "tirAllie": self.__tirAllie, "noms": self.__noms, "carte": self.__carte, "modeJeu": self.__modeJeu,
                "extras": self.__extrasCarte}

    def initialiserClient(self, debut: dict, indexLocal: int) -> None:
        """Construit la partie envoyée par l'hôte : ce client ne simule pas, il affiche et envoie ses mouvements"""
        self.__mode = CLIENT
        self.__indexLocal = indexLocal
        self.__difficulte = debut["difficulte"]
        self.__chapitre = debut.get("chapitre")
        self.__tirAllie = bool(debut.get("tirAllie", False))
        self.__noms = [str(nom) for nom in debut.get("noms", [])]
        self.__carte = debut.get("carte", "labyrinthe") if debut.get("carte") in config.cartes else "labyrinthe"
        self.__extrasCarte = debut.get("extras", {})
        self.__modeJeu = debut.get("modeJeu", "coop") if debut.get("modeJeu") in config.modesJeu else "coop"
        grille = [list(colonne) for colonne in debut["grille"]]
        self.__labyrinthe = Maze(len(grille), len(grille[0]), debut["graine"], tuple(debut["debutCase"]), tuple(debut["finCase"]))
        self.__labyrinthe.grille = grille
        positionInitiale = pygame.Vector2(debut["debutCase"]) + pygame.Vector2(0.5, 0.5)
        self.__creerJoueurs(debut["nombreJoueurs"], positionInitiale, debut.get("classes"))
        self.__scores = [0] * debut["nombreJoueurs"]
        self.__descriptionMonstres = [list(monstre) for monstre in debut["monstres"]]
        self.__listEnnemi = [self.__creerMonstre(nom, x, y) for nom, x, y in self.__descriptionMonstres]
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

    def recupChapitre(self) -> int | None:
        return self.__chapitre

    def tirAllie(self) -> bool:
        return self.__tirAllie

    def recupCadavres(self) -> list:
        return [position for position, _ in self.__cadavres]

    def biome(self) -> dict:
        if self.__chapitre is None:
            return config.cartes[self.__carte]["biome"]
        if self.__chapitre is None:
            return config.chapitres[0]["biome"]
        return config.chapitres[self.__chapitre]["biome"]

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
                "tousLesJoueurs": self.__joueurs,
                "noms": self.recupNoms(),
                "pvp": (self.__modeJeu, self.__scores, [self.equipe(j) for j in self.__joueurs],
                        self.__player.tempsReapparition if self.__player.estMort() else 0.0) if self.__modeJeu != "coop" else None,
                "titreCarte": config.chapitres[self.__chapitre]["titre"] if self.__chapitre is not None and 0 <= self.__chapitre < len(config.chapitres)
                else config.cartes[self.__carte]["titre"],
                "memoire": self.__memoire,
                "objets": self.__objets,
                "items": self.__listItems,
                "sortieOuverte": self.__player.aCle,
                "phenomene": (self.__phenomenes.actif(), self.__phenomenes.progression(), self.__phenomenes.restant()),
                "lueursMonstres": lueurs,
                "instinct": self.__player.pouvoirActif("instinct") or any(j.ultimeActif("survivante") for j in self.__joueurs),
                "zones": self.zonesUltimes() if self.__mode != CLIENT else [(x, y, r, tuple(c), t) for x, y, r, c, t in self.__zonesClient],
                "aTerre": [(joueur.getPosition(), joueur.progressionReanimation / config.tempsReanimation,
                            1 - joueur.tempsATerre / config.tempsSaignement)
                           for joueur in self.__joueurs if joueur.estMort() and len(self.__joueurs) > 1 and self.__modeJeu == "coop"],
                "boss": next((ennemi for ennemi in self.__listEnnemi if isinstance(ennemi, Gardien) and not ennemi.estMort()
                              and ennemi.getPosition().distance_to(self.__player.getPosition()) < 9), None),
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
        if joueur is None:
            return
        ennemi.repousser(ennemi.getPosition() - joueur.getPosition(), config.forceRecul)
        if self.__mode == SOLO and joueur is self.__player:
            self.__arretImpact = config.dureeArretImpact  # seulement pour les coups du joueur, pas les combats de monstres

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
        brume = config.porteeMarais if self.__carte == "marais" else 1.0  # la brume du marais ne se lève jamais
        return joueur.porteeLampe() * min(self.__phenomenes.facteurPortee(), brume)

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
        if self.caseSous(ennemi.getPosition()) == config.caseBoue:
            facteur *= config.vitesseBoue
        for axe in (pygame.Vector2(vitesse.x, 0), pygame.Vector2(0, vitesse.y)):
            anciennePosition = ennemi.getPosition()
            ennemi.setPosition(anciennePosition + axe * facteur * dt)
            if self.__collision.touche_un_mur(ennemi.collisionRect):
                ennemi.setPosition(anciennePosition)

    def __directionDemandee(self) -> pygame.Vector2:
        """Direction des touches de déplacement enfoncées (inversée pendant le vertige)"""
        touches = pygame.key.get_pressed()
        demande = pygame.Vector2()
        for action, vecteur in (("Haut", (0, -1)), ("Bas", (0, 1)), ("Gauche", (-1, 0)), ("Droite", (1, 0))):
            if touches[config.touches[action]]:
                demande += pygame.Vector2(vecteur)
        return -demande if self.__phenomenes.commandesInversees() else demande

    def rouler(self, joueur: Player, direction: pygame.Vector2) -> bool:
        """Roulade d'esquive (le déplacement lui-même est fait par l'ordinateur du joueur)"""
        if not joueur.commencerRoulade(direction):
            return False
        self.__bus.publier(evenements.ROULADE, joueur=joueur, position=joueur.getPosition(), direction=joueur.directionRoulade)
        return True

    def __rouler(self, dt) -> pygame.Vector2:
        """Le joueur local roule : il glisse vite dans sa direction, les murs l'arrêtent axe par axe"""
        joueur = self.__player
        deplacement = joueur.directionRoulade * joueur.vitesseRoulade() * dt
        for axe in (pygame.Vector2(deplacement.x, 0), pygame.Vector2(0, deplacement.y)):
            if axe.length_squared() == 0:
                continue
            ancienne = joueur.getPosition()
            joueur.setPosition(ancienne + axe)
            if self.__collision.touche_un_mur(joueur.collisionRect):
                joueur.setPosition(ancienne)
        joueur.mettreAJourAnimation(dt * 2)
        self.__statistiques["distance"] += deplacement.length()
        return pygame.Vector2(joueur.directionRoulade)

    def caseSous(self, position: pygame.Vector2) -> int:
        grille = self.__labyrinthe.grille
        x, y = int(position.x), int(position.y)
        return grille[x][y] if 0 <= x < len(grille) and 0 <= y < len(grille[0]) else config.caseMur

    def __glisser(self, demande: pygame.Vector2, facteur: float, dt, actives) -> None:
        """Sur la glace : l'élan ne change que lentement, on glisse et on freine mal"""
        joueur = self.__player
        voulu = demande.normalize() * joueur.speed * facteur if demande.length_squared() else pygame.Vector2()
        self.__elan += (voulu - self.__elan) * min(1.0, config.frottementGlace * dt)
        for axe in (pygame.Vector2(self.__elan.x * dt, 0), pygame.Vector2(0, self.__elan.y * dt)):
            if axe.length_squared() == 0:
                continue
            ancienne = joueur.getPosition()
            joueur.setPosition(ancienne + axe)
            if self.__collision.touche_un_mur(joueur.collisionRect):
                joueur.setPosition(ancienne)
                if axe.x:
                    self.__elan.x = 0
                else:
                    self.__elan.y = 0
        if actives:
            joueur.move(actives[0][0], 0)  # garde l'animation de marche dans la bonne direction

    def __teleporter(self, joueur: Player, dt) -> None:
        """Laboratoire : marcher sur un disque bleu envoie sur son jumeau"""
        self.__rechargeTeleporteur = max(0.0, self.__rechargeTeleporteur - dt)
        if self.__rechargeTeleporteur > 0 or self.caseSous(joueur.getPosition()) != config.caseTeleporteur:
            return
        ici = (int(joueur.getPosition().x), int(joueur.getPosition().y))
        for a, b in self.__extrasCarte.get("teleporteurs", []):
            a, b = tuple(a), tuple(b)
            if ici in (a, b):
                arrivee = b if ici == a else a
                depart = joueur.getPosition()
                joueur.setPosition(pygame.Vector2(arrivee) + pygame.Vector2(0.5, 0.5))
                self.__rechargeTeleporteur = config.rechargeTeleporteur
                self.__elan = pygame.Vector2()
                self.__bus.publier(evenements.TELEPORTATION, joueur=joueur, depart=depart, arrivee=joueur.getPosition())
                return

    def __player_mouvement(self, dt) -> pygame.Vector2:
        """
        Déplace le joueur de cet ordinateur selon les touches enfoncées (course, marche discrète) et fait du bruit
        :return: direction demandée par le joueur (vecteur nul s'il ne bouge pas)
        """
        if self.__player.estMort() or not self.entreesLocalesActives:
            self.__player.arreter()
            self.__player.mettreAJourEndurance(dt, False)
            return pygame.Vector2()
        if self.__player.enRoulade():
            return self.__rouler(dt)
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
        souffle = self.__player.pouvoirActif("secondSouffle")
        if souffle:
            facteur *= config.multiplicateurSecondSouffle  # second souffle du coureur : vite et sans bruit
        if self.__player.ultimeActif("coureur"):
            facteur *= config.vitesseEclair
        sol = self.caseSous(self.__player.getPosition())
        if sol == config.caseBoue:
            facteur *= config.vitesseBoue

        # En diagonale, chaque axe avance de 1/√2 : même vitesse que tout droit
        dtAxe = dt * facteur / math.sqrt(2) if demande.x != 0 and demande.y != 0 else dt * facteur

        positionDepart = self.__player.getPosition()
        if sol == config.caseGlace:
            self.__glisser(demande, facteur, dt, actives)
        else:
            for direction, _ in actives:
                anciennePosition = self.__player.getPosition()
                self.__player.move(direction, dtAxe)
                if self.__collision.touche_un_mur(self.__player.collisionRect):
                    self.__player.setPosition(anciennePosition)
                    self.__player.arreter()
            self.__elan = (self.__player.getPosition() - positionDepart) / dt if dt > 0 else pygame.Vector2()
        self.__teleporter(self.__player, dt)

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
                if not discret and not souffle:
                    bruit = (config.bruitCourse if court else config.bruitMarche) * (config.bruitForet if self.__carte == "foret" else 1.0)
                    self.faireDuBruit(self.__player.getPosition(), bruit, visible=court)
        self.__player.mettreAJourAnimation(dt * facteur)
        self.__statistiques["distance"] += self.__player.getPosition().distance_to(positionDepart)
        return demande

    def __orienterLampe(self, dt) -> None:
        """
        La lampe vise avec les flèches (8 directions en combinant deux flèches).
        Elle tourne progressivement vers la direction visée et la garde quand on relâche.
        """
        if self.__player.estMort() or not self.entreesLocalesActives:
            self.__player.directionTir = None
            return
        touches = pygame.key.get_pressed()
        visee = pygame.Vector2()
        for action, vecteur in [("Lampe haut", (0, -1)), ("Lampe bas", (0, 1)), ("Lampe gauche", (-1, 0)), ("Lampe droite", (1, 0))]:
            if touches[config.touches[action]]:
                visee += pygame.Vector2(vecteur)
        if visee.length_squared() == 0:
            self.__player.directionTir = None
            return  # aucune flèche (ou deux opposées) : la lampe reste où elle est
        # On tire tout de suite vers la flèche enfoncée, sans attendre que la lampe ait fini de tourner
        self.__player.directionTir = visee.normalize()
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
        elif action == "Pouvoir":
            self.utiliserPouvoir(joueur)
        elif action == "Arme suivante":
            joueur.changerArme()
            self.__bus.publier(evenements.ARME_CHANGEE, joueur=joueur, arme=joueur.armeActuelle)
        elif action == "Signaler":
            self.signaler(joueur)
        elif action == "Ultime":
            self.lancerUltime(joueur)

    def signaler(self, joueur: Player) -> None:
        """
        Marque l'endroit que vise la lampe pour toute l'équipe. Si un monstre ou un objet visible
        se trouve sur la ligne de visée, le signal le désigne (« Rat ! », « Munitions »).
        """
        maintenant = self.__horloge.maintenant()
        if maintenant < self.__prochainSignal.get(id(joueur), 0.0):
            return
        self.__prochainSignal[id(joueur)] = maintenant + config.rechargeSignal
        origine = joueur.getPosition()
        direction = pygame.Vector2(joueur.directionVue)
        if direction.length_squared() == 0:
            direction = pygame.Vector2(1, 0)
        direction = direction.normalize()
        distance, _ = lancerRayon(self.__labyrinthe.grille, origine, math.atan2(direction.y, direction.x), config.porteeSignal)
        distance = max(0.3, distance - 0.15)
        cible, genre, texte, meilleur = origine + direction * distance, "ici", "Ici !", distance + 1
        candidats = [(ennemi, "monstre") for ennemi in self.__listEnnemi
                     if not ennemi.estMort() and not ennemi.estCache() and ennemi.etat != CHARME]
        candidats += [(item, "objet") for item in self.__listItems]
        for chose, sorte in candidats:
            ecart = chose.getPosition() - origine
            avance = ecart.dot(direction)
            if 0 < avance <= distance + 0.3 and (ecart - direction * avance).length() < config.toleranceSignal and avance < meilleur:
                meilleur, cible, genre, texte = avance, chose.getPosition(), sorte, self.__nomSignal(chose)
        self.__bus.publier(evenements.SIGNAL_JOUEUR, joueur=joueur, position=cible, genre=genre, texte=texte)

    @staticmethod
    def __nomSignal(chose) -> str:
        if isinstance(chose, Items):
            if chose.typeItem == TypeItem.ARME and chose.variante in config.armes:
                return config.armes[chose.variante]["nom"]
            return config.nomsObjetsSignal.get(chose.typeItem.value, "Objet")
        if chose.etat == DEGUISE:
            return "Objet ?"  # la Mimique trompe le signal... presque : un indice pour qui fait attention
        return config.nomsMonstres.get(nomType(chose), "Monstre") + " !"

    def __directionVisee(self, joueur: Player, portee: float) -> pygame.Vector2:
        """
        Direction du tir : la flèche enfoncée (sinon la lampe), puis l'aide à la visée qui se cale
        sur la cible la plus proche de cette direction (dans un cône, à portée et en ligne de vue).
        """
        base = pygame.Vector2(joueur.directionTir) if joueur.directionTir else pygame.Vector2(joueur.directionVue)
        if base.length_squared() == 0:
            base = pygame.Vector2(1, 0)
        base = base.normalize()
        position = joueur.getPosition()
        cibles = [e.getPosition() for e in self.__listEnnemi
                  if not e.estMort() and e.estTouchable() and not e.estCache() and e.etat != CHARME and e.etat != DEGUISE]
        if self.__modeJeu != "coop":
            cibles += [j.getPosition() for j in self.__vivants() if j is not joueur and self.__peutBlesserJoueur(joueur, j)
                       and not j.estInvisible()]
        meilleure, score = None, float("inf")
        for cible in cibles:
            ecart = cible - position
            distance = ecart.length()
            if distance < 0.05 or distance > portee:
                continue
            angle = abs(base.angle_to(ecart))
            angle = min(angle, 360 - angle)
            if angle > config.angleAideVisee or not self.__enLigneDeVue(position, cible):
                continue
            valeur = angle + distance * 4  # on préfère ce qui est dans l'axe, puis ce qui est proche
            if valeur < score:
                meilleure, score = ecart.normalize(), valeur
        direction = meilleure or base
        joueur.directionVue = pygame.Vector2(direction)  # la lampe suit le tir
        return direction

    def __tirer(self, joueur: Player) -> None:
        if joueur.tempsAvantTir > 0:
            return
        if joueur.estInvisible():
            joueur.tempsPouvoir = 0.0  # attaquer trahit l'Ombre
        arme = joueur.arme()
        if joueur.estCorpsACorps():
            joueur.tempsAvantTir = arme["cadence"]
            self.__frapper(joueur)
            return
        if joueur.munition_barillet == 0:
            self.__bus.publier(evenements.TIR_VIDE, joueur=joueur)
            return
        joueur.munition_barillet -= 1
        joueur.tempsAvantTir = arme["cadence"]
        position = joueur.getPosition()
        visee = self.__directionVisee(joueur, arme["portee"])
        for k in range(max(1, arme["projectiles"])):
            # Plombs du fusil à pompe en éventail, légère imprécision des armes automatiques
            ecart = 0.0
            if arme["dispersion"]:
                if arme["projectiles"] > 1:
                    ecart = -arme["dispersion"] / 2 + arme["dispersion"] * k / (arme["projectiles"] - 1)
                ecart += random.uniform(-arme["dispersion"], arme["dispersion"]) * 0.15
            balle = Bullet(position, visee.rotate(ecart), joueur.armeActuelle, joueur)
            balle.damage = round(balle.damage * joueur.multiplicateurDegats())
            self.__bulletList.append(balle)
        self.__statistiques["tirs"] += 1
        self.__bus.publier(evenements.TIR, joueur=joueur, direction=pygame.Vector2(joueur.directionVue), arme=joueur.armeActuelle)
        self.faireDuBruit(position, arme["bruit"] if joueur.armeActuelle != "revolver" else config.bruitTir,
                          visible=arme["bruit"] > 3)
        if joueur.munition_barillet == 0:
            self.__bus.publier(evenements.DERNIER_TIR, joueur=joueur)

    def __frapper(self, joueur: Player) -> None:
        """Coup de poing : touche ce qui est juste devant"""
        degats = config.degatsPoingsBoxeur if joueur.classe == "boxeur" else joueur.arme()["degats"]
        degats = round(degats * joueur.multiplicateurDegats())
        joueur.tempsPouvoir = 0.0 if joueur.estInvisible() else joueur.tempsPouvoir
        portee = joueur.arme()["portee"]
        position = joueur.getPosition()
        devant = position + self.__directionVisee(joueur, portee + 0.6) * portee * 0.6
        self.__bus.publier(evenements.COUP_POING, joueur=joueur, position=devant)
        self.faireDuBruit(position, joueur.arme()["bruit"], visible=False)
        for ennemi in self.__listEnnemi:
            if ennemi.estMort() or not ennemi.estTouchable() or ennemi.getPosition().distance_to(devant) > portee * 0.75:
                continue
            ennemi.repousser(ennemi.getPosition() - position, config.forceRecul * 1.6)
            self.__blesser(joueur, ennemi, degats)
        for autre in self.__vivants():
            if autre is not joueur and self.__peutBlesserJoueur(joueur, autre) and autre.getPosition().distance_to(devant) < portee * 0.75:
                self.__blesserJoueur(autre, degats // 2 if self.__modeJeu == "coop" else degats, joueur)

    def utiliserPouvoir(self, joueur: Player = None) -> bool:
        """Pouvoir de la classe du joueur (touche Pouvoir)"""
        joueur = joueur or self.__player
        if not joueur.utiliserPouvoir():
            self.__bus.publier(evenements.POUVOIR_INDISPONIBLE, joueur=joueur)
            return False
        pouvoir = joueur.pouvoir()
        position = joueur.getPosition()
        self.__bus.publier(evenements.POUVOIR, joueur=joueur, pouvoir=pouvoir, position=position)
        if pouvoir == "uppercut":
            self.faireDuBruit(position, 6)
            for ennemi in self.__listEnnemi:
                if ennemi.estMort() or not ennemi.estTouchable() or ennemi.getPosition().distance_to(position) > config.porteeUppercut:
                    continue
                ennemi.etourdir(config.dureeEtourdissementUppercut)
                ennemi.repousser(ennemi.getPosition() - position, config.forceUppercut)
                self.__blesser(joueur, ennemi, config.degatsUppercut)
            for autre in self.__vivants():
                if autre is not joueur and self.__peutBlesserJoueur(joueur, autre) and autre.getPosition().distance_to(position) < config.porteeUppercut:
                    self.__blesserJoueur(autre, 25, joueur)
        elif pouvoir == "charme":
            cible = None
            for ennemi in sorted(self.__listEnnemi, key=lambda e: e.getPosition().distance_to(position)):
                if (ennemi.estMort() or ennemi.estCache() or ennemi.immuniseCharme or ennemi.estSilencieux()
                        or ennemi.getPosition().distance_to(position) > config.porteeCharme):
                    continue
                if self.__enLigneDeVue(position, ennemi.getPosition()):
                    cible = ennemi
                    break
            replique = random.choice(config.repliquesDarren)
            if cible is None:
                joueur.rechargePouvoir = 1.0
                replique = "... Y a personne pour apprécier mon charme ici ?"
            else:
                cible.charmer(joueur, config.dureeCharme)
                self.__bus.publier(evenements.MONSTRE_CHARME, joueur=joueur, ennemi=cible)
            self.__bus.publier(evenements.BULLE, joueur=joueur, texte=replique)
        elif pouvoir == "nova":
            self.faireDuBruit(position, 7)
            for ennemi in self.__listEnnemi:
                if not ennemi.estMort() and ennemi.estTouchable() and ennemi.getPosition().distance_to(position) <= config.porteeNova:
                    ennemi.bruler(config.dureeBrulureNova)
                    ennemi.repousser(ennemi.getPosition() - position, 4)
                    self.__blesser(joueur, ennemi, config.degatsNova)
            self.__bus.publier(evenements.EXPLOSION, position=pygame.Vector2(position), rayon=config.porteeNova, aspiration=False)
        elif pouvoir == "lumiereSacree":
            self.__bus.publier(evenements.FLASH, joueur=joueur, position=position)
            for ennemi in self.__listEnnemi:
                if ennemi.estMort() or ennemi.getPosition().distance_to(position) > config.porteeLumiereSacree:
                    continue
                ennemi.etourdir(config.dureeAveuglementSacre)
                if isinstance(ennemi, (Fantome, FeuFollet, Etranger)):
                    self.__blesser(joueur, ennemi, config.degatsSacresSpectres)
            for autre in self.__vivants():
                if autre.getPosition().distance_to(position) <= config.porteeLumiereSacree:
                    autre.soigner(config.soinLumiereSacree)
        elif pouvoir == "soin":
            for autre in self.__joueurs:
                if autre.getPosition().distance_to(position) > config.porteeTrousse:
                    continue
                if autre.estMort():
                    if autre.tempsATerre < config.tempsSaignement:
                        self.__reanimer(autre, joueur)
                else:
                    autre.soigner(config.soinTrousse)
        return True

    # region Ultimes
    def lancerUltime(self, joueur: Player = None) -> bool:
        """L'ultime de la classe (touche Ultime), quand la jauge est pleine"""
        joueur = joueur or self.__player
        if not joueur.lancerUltime():
            self.__bus.publier(evenements.POUVOIR_INDISPONIBLE, joueur=joueur)
            return False
        position = joueur.getPosition()
        classe = joueur.classe
        self.__bus.publier(evenements.ULTIME, joueur=joueur, classe=classe, position=position)
        self.__bus.publier(evenements.MESSAGE, texte=f"{self.nomJoueur(joueur)} : {joueur.nomUltime()} !")
        if classe == "survivante":
            # La clé et la sortie apparaissent pour toute l'équipe (signaux et carte)
            for item in self.__listItems:
                if item.typeItem == TypeItem.CLE:
                    self.__bus.publier(evenements.SIGNAL_JOUEUR, joueur=joueur, position=item.getPosition(), genre="objet", texte="La clé !")
            self.__bus.publier(evenements.SIGNAL_JOUEUR, joueur=joueur, position=self.__fin.getPosition(), genre="ici", texte="Sortie")
        elif classe == "darren":
            charmes = 0
            for ennemi in self.__listEnnemi:
                if (not ennemi.estMort() and not ennemi.estCache() and not ennemi.immuniseCharme and not ennemi.estSilencieux()
                        and ennemi.getPosition().distance_to(position) <= config.porteeCharmeMasse):
                    ennemi.charmer(joueur, config.ultimes["darren"]["duree"])
                    self.__bus.publier(evenements.MONSTRE_CHARME, joueur=joueur, ennemi=ennemi)
                    charmes += 1
            self.__bus.publier(evenements.BULLE, joueur=joueur, texte="Mesdames, messieurs, monstres... je suis à vous." if charmes else "Personne ? Vraiment ?")
        elif classe == "medecin":
            for autre in self.__joueurs:
                if autre.estMort() and autre.getPosition().distance_to(position) <= config.porteeAura and autre.tempsATerre < config.tempsSaignement:
                    self.__reanimer(autre, joueur)
        elif classe == "pyromane":
            proches = sorted((e for e in self.__listEnnemi if not e.estMort() and e.estTouchable()
                              and e.getPosition().distance_to(position) < 6), key=lambda e: e.getPosition().distance_to(position))
            for k in range(config.explosionsPluie):
                if proches:
                    cible = proches[k % len(proches)].getPosition()
                else:
                    cible = position + pygame.Vector2(1.8, 0).rotate(k * 360 / config.explosionsPluie)
                self.__explosionsDifferees.append([0.2 + k * 0.22, pygame.Vector2(cible), joueur])
        elif classe == "chasseuse":
            for k in range(config.flechesBarrage):
                fleche = Bullet(position, pygame.Vector2(1, 0).rotate(k * 360 / config.flechesBarrage), "arbalete", joueur, config.degatsBarrage)
                self.__bulletList.append(fleche)
            self.__bus.publier(evenements.TIR, joueur=joueur, direction=pygame.Vector2(joueur.directionVue), arme="arbalete")
        elif classe == "ombre":
            proches = [e for e in self.__listEnnemi if not e.estMort() and e.estTouchable() and not e.estCache()
                       and e.getPosition().distance_to(position) <= config.porteeAssassinat]
            if self.__modeJeu != "coop":
                proches += [j for j in self.__vivants() if j is not joueur and self.__peutBlesserJoueur(joueur, j)
                            and j.getPosition().distance_to(position) <= config.porteeAssassinat]
            if proches:
                cible = min(proches, key=lambda c: c.getPosition().distance_to(position))
                arrivee = cible.getPosition() - (cible.getPosition() - position).normalize() * 0.35 \
                    if cible.getPosition() != position else cible.getPosition()
                if not estBloquant(self.caseSous(arrivee)):
                    joueur.setPosition(arrivee)
                self.__bus.publier(evenements.TELEPORTATION, joueur=joueur, depart=position, arrivee=joueur.getPosition())
                if isinstance(cible, Player):
                    self.__blesserJoueur(cible, config.degatsAssassinat // 2, joueur)
                else:
                    self.__blesser(joueur, cible, config.degatsAssassinat)
            joueur.tempsPouvoir = config.ultimes["ombre"]["duree"] if joueur.classe == "ombre" else 0  # elle redisparaît
        elif classe == "exorciste":
            self.__sanctuaires.append([pygame.Vector2(position), config.ultimes["exorciste"]["duree"]])
        return True

    def __mettreAJourUltimes(self, dt) -> None:
        """Effets qui durent : aura du médecin, sanctuaire de l'exorciste, pluie de feu"""
        soins = {}  # soin reçu par chaque joueur cette image (aura et sanctuaire)
        for joueur in self.__joueurs:
            if joueur.ultimeActif("medecin"):
                for autre in self.__vivants():
                    if autre.getPosition().distance_to(joueur.getPosition()) <= config.porteeAura:
                        soins[id(autre)] = soins.get(id(autre), 0.0) + config.soinAura * dt
        for sanctuaire in self.__sanctuaires[:]:
            sanctuaire[1] -= dt
            if sanctuaire[1] <= 0:
                self.__sanctuaires.remove(sanctuaire)
                continue
            centre = sanctuaire[0]
            for ennemi in self.__listEnnemi:
                if ennemi.estMort() or ennemi.traverseMurs() and not isinstance(ennemi, (Fantome, FeuFollet)):
                    continue
                distance = ennemi.getPosition().distance_to(centre)
                if distance < config.rayonSanctuaire:
                    ennemi.repousser(ennemi.getPosition() - centre if distance > 0.01 else pygame.Vector2(1, 0), 5)
                    if isinstance(ennemi, (Fantome, FeuFollet, Etranger)):
                        ennemi.bruler(0.5)  # la lumière sacrée consume les spectres
            for joueur in self.__vivants():
                if joueur.getPosition().distance_to(centre) < config.rayonSanctuaire:
                    soins[id(joueur)] = soins.get(id(joueur), 0.0) + config.soinSanctuaire * dt
        for joueur in self.__vivants():
            # Les fractions de point de vie s'accumulent d'une image à l'autre
            cumul = self.__soinsCumules.get(id(joueur), 0.0) + soins.get(id(joueur), 0.0)
            if cumul >= 1:
                joueur.soigner(int(cumul))
                cumul -= int(cumul)
            self.__soinsCumules[id(joueur)] = cumul
        for explosion in self.__explosionsDifferees[:]:
            explosion[0] -= dt
            if explosion[0] <= 0:
                self.__explosionsDifferees.remove(explosion)
                self.__exploser(explosion[1], config.rayonPluie, config.degatsPluie, explosion[2])

    def zonesUltimes(self) -> list:
        """Zones à dessiner au sol : (x, y, rayon, couleur, temps restant)"""
        zones = [(s[0].x, s[0].y, config.rayonSanctuaire, (250, 240, 190), s[1]) for s in self.__sanctuaires]
        for joueur in self.__joueurs:
            if joueur.ultimeActif("medecin"):
                zones.append((joueur.getPosition().x, joueur.getPosition().y, config.porteeAura, (140, 240, 150), joueur.tempsUltime))
        return zones
    # endregion

    def __blesserJoueur(self, joueur: Player, degats: int, source, forcer: bool = False) -> None:
        """Un joueur blessé par un autre (tir allié, PvP) ou par le décor (lave, éboulement : forcer)"""
        if joueur.estMort() or joueur.estInvulnerable():
            return
        joueur.subirDegats(degats)
        if isinstance(source, Player) and source is not joueur:
            source.gagnerUltime(degats * config.ultimeParDegat)
        self.__bus.publier(evenements.JOUEUR_BLESSE, joueur=joueur, source=source)
        if joueur.estMort():
            self.__surJoueurTombe(joueur, source)

    def __esquive(self, joueur: Player, source) -> None:
        """Un coup évité en roulant : signalé une fois par roulade, et au ralenti quand on joue seul"""
        if joueur.esquiveSignalee or (isinstance(source, Ennemi) and not source.peutAttaquer()):
            return
        joueur.esquiveSignalee = True
        self.__bus.publier(evenements.ESQUIVE, joueur=joueur, source=source)
        if self.__mode == SOLO:
            self.__ralenti = config.dureeRalentiEsquive

    def __surJoueurTombe(self, joueur: Player, source=None) -> None:
        joueur.tempsATerre = 0.0
        joueur.progressionReanimation = 0.0
        if len(self.__joueurs) <= 1:
            return
        if self.__modeJeu != "coop":
            # PvP : un point pour le tueur (un suicide en coûte un), et on revient quelques secondes plus tard
            joueur.tempsReapparition = config.tempsReapparition
            if isinstance(source, Player) and source in self.__joueurs and source is not joueur:
                self.__scores[self.__joueurs.index(source)] += 1
                self.__bus.publier(evenements.MESSAGE, texte=f"{self.nomJoueur(source)} a éliminé {self.nomJoueur(joueur)} !")
            else:
                index = self.__joueurs.index(joueur)
                self.__scores[index] = max(0, self.__scores[index] - 1)
                self.__bus.publier(evenements.MESSAGE, texte=f"{self.nomJoueur(joueur)} s'est éliminé tout seul...")
            self.__bus.publier(evenements.JOUEUR_TOMBE, joueur=joueur)
            return
        numero = self.__joueurs.index(joueur) + 1
        self.__bus.publier(evenements.JOUEUR_TOMBE, joueur=joueur)
        if isinstance(source, Player) and source in self.__joueurs:
            self.__bus.publier(evenements.MESSAGE, texte=f"{self.nomJoueur(source)} a abattu {self.nomJoueur(joueur)} ! Traître !")
        else:
            self.__bus.publier(evenements.MESSAGE, texte=f"{self.nomJoueur(joueur)} est à terre ! Restez près de lui pour le relever.")

    def __reanimer(self, joueur: Player, sauveteur: Player) -> None:
        joueur.health = max(1, int(joueur.healthMax * config.vieApresReanimation))
        joueur.progressionReanimation = 0.0
        joueur.tempsATerre = 0.0
        self.__bus.publier(evenements.JOUEUR_REANIME, joueur=joueur, sauveteur=sauveteur)
        self.__bus.publier(evenements.MESSAGE, texte=f"{self.nomJoueur(sauveteur)} a relevé {self.nomJoueur(joueur)} !")

    def __mettreAJourPvp(self, dt) -> None:
        """Réapparitions loin des adversaires, et des armes qui tombent régulièrement"""
        for joueur in self.__joueurs:
            if not joueur.estMort():
                continue
            joueur.tempsReapparition -= dt
            if joueur.tempsReapparition > 0:
                continue
            cases = [c for c in self.__casesAutourDesJoueurs(0, 99) if self.__labyrinthe.grille[c[0]][c[1]] == config.caseVide]
            adversaires = [j for j in self.__vivants() if self.__peutBlesserJoueur(j, joueur)]
            if cases:
                case = max(cases, key=lambda c: min((pygame.Vector2(c).distance_to(a.getPosition()) for a in adversaires), default=0)
                           + random.random() * 2)
                joueur.setPosition(pygame.Vector2(case) + pygame.Vector2(0.5, 0.5))
            joueur.health = joueur.healthMax
            joueur.tempsProtection = config.protectionReapparition
            joueur.armes = {nom: [config.armes[nom]["capacite"], config.armes[nom]["reserve"]] for nom in config.classes[joueur.classe]["armes"]}
            joueur.armeActuelle = config.classes[joueur.classe]["armes"][0]
            self.__bus.publier(evenements.JOUEUR_REANIME, joueur=joueur, sauveteur=joueur)
        self.__tempsAvantArmePvp -= dt
        if self.__tempsAvantArmePvp <= 0:
            self.__tempsAvantArmePvp = config.intervalleArmesPvp
            cases = [c for c in self.__casesAutourDesJoueurs(3, 12) if self.__labyrinthe.grille[c[0]][c[1]] == config.caseVide]
            if cases:
                x, y = random.choice(cases)
                arme = Items(TypeItem.ARME, pygame.Vector2(x + 0.5, y + 0.5), choisirArme(random))
                arme.id = self.__nouvelId()
                self.__listItems.append(arme)
                self.__bus.publier(evenements.MESSAGE, texte=f"Une arme est tombée : {config.armes[arme.variante]['nom']} !")

    def __mettreAJourReanimations(self, dt) -> None:
        """Un joueur à terre se relève si un allié reste près de lui, sinon il se vide de son sang"""
        if self.__modeJeu != "coop":
            self.__mettreAJourPvp(dt)
            return
        if len(self.__joueurs) <= 1:
            return
        for joueur in self.__joueurs:
            if not joueur.estMort():
                continue
            joueur.tempsATerre += dt
            if joueur.tempsATerre >= config.tempsSaignement:
                joueur.progressionReanimation = 0.0
                continue
            sauveteurs = [autre for autre in self.__vivants()
                          if autre.getPosition().distance_to(joueur.getPosition()) < config.distanceReanimation]
            if not sauveteurs:
                joueur.progressionReanimation = max(0.0, joueur.progressionReanimation - dt)
                continue
            vitesse = max(2.0 if autre.classe == "medecin" else 1.0 for autre in sauveteurs)
            joueur.progressionReanimation += dt * vitesse
            if joueur.progressionReanimation >= config.tempsReanimation:
                self.__reanimer(joueur, sauveteurs[0])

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

    def __blesser(self, joueur, ennemi: Ennemi, degats: int) -> None:
        """
        :param joueur: qui a frappé (un joueur, ou un monstre quand ils se battent entre eux)
        """
        if ennemi.estMort():
            return
        ennemi.subirDegats(degats)
        parUnJoueur = isinstance(joueur, Player)
        if parUnJoueur:
            self.__statistiques["touches"] += 1
            joueur.gagnerUltime(degats * config.ultimeParDegat + (config.ultimeParElimination if ennemi.estMort() else 0))
        if ennemi.estMort():
            if parUnJoueur:
                self.__statistiques["monstresTues"] += 1
                self.__serie(joueur)
            self.__bus.publier(evenements.ENNEMI_MORT, joueur=joueur, ennemi=ennemi, degats=degats)
            self.__surMortMonstre(ennemi)
        else:
            self.__bus.publier(evenements.ENNEMI_TOUCHE, joueur=joueur, ennemi=ennemi, degats=degats)

    def __serie(self, joueur: Player) -> None:
        """Éliminations enchaînées : l'adrénaline soigne un peu et redonne du souffle"""
        maintenant = self.__horloge.maintenant()
        serie = self.__series.get(id(joueur))
        if serie is not None and maintenant - serie[1] <= config.delaiSerie:
            serie[0] += 1
            serie[1] = maintenant
        else:
            serie = [1, maintenant]
            self.__series[id(joueur)] = serie
        if serie[0] >= 2:
            joueur.soigner(min(config.soinSerieMax, config.soinSerie * (serie[0] - 1)))
            joueur.endurance = min(joueur.enduranceMax, joueur.endurance + config.enduranceSerie)
            self.__bus.publier(evenements.SERIE, joueur=joueur, nombre=serie[0])

    def __surMortMonstre(self, ennemi: Ennemi) -> None:
        position = ennemi.getPosition()
        self.__cadavres.append([position, config.dureeCadavre])
        if isinstance(ennemi, Gardien):
            # Le Gardien lâche la clé
            cle = Items(TypeItem.CLE, position)
            cle.id = self.__nouvelId()
            self.__listItems.append(cle)
            self.__bus.publier(evenements.MESSAGE, texte="Le Gardien s'effondre et lâche une clé brûlante !")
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

            if event.key == config.touches["Roulade"] and self.entreesLocalesActives:
                self.rouler(self.__player, self.__directionDemandee())
            if event.key == config.touches["Carte"] and self.entreesLocalesActives:
                self.__vue.carteVisible = True
            if event.key == pygame.K_ESCAPE:
                self.__vue.carteVisible = False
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
            if event.key == config.touches["Carte"]:
                self.__vue.carteVisible = False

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
        contexte.monstres = self.__listEnnemi
        contexte.cadavres = self.recupCadavres()
        conseils = None
        vivants = self.__vivants()
        facteurVitesse = self.__phenomenes.facteurVitesseMonstres()
        if self.__directeur.enRepit():
            facteurVitesse *= config.vitesseMonstresRepit
        for ennemi in list(self.__listEnnemi):
            if ennemi.health <= 0:
                continue
            ennemi.mettreAJour(dt)
            if ennemi.recul.length_squared() > 0:
                self.__deplacerAvecCollision(ennemi, ennemi.recul, 1, dt)
            brulure = ennemi.degatsBrulure(dt)
            if brulure:
                self.__blesser(self.__plusProche(ennemi.getPosition()) or self.__player, ennemi, brulure)
                if ennemi.estMort():
                    continue

            # Chaque monstre s'occupe du joueur vivant le plus proche (qu'il peut voir)
            visibles = [j for j in vivants if not j.estInvisible()]
            cible = min(visibles or vivants, key=lambda j: j.getPosition().distance_squared_to(ennemi.getPosition()), default=None)
            if cible is None:
                continue
            contexte.joueur = cible
            contexte.lampeEteinte = cible.lampe.estCoupee()

            direction, vitesse = ennemi.decider(contexte, dt)
            if vitesse > 0 and direction.length_squared() > 0:
                self.__deplacerAvecCollision(ennemi, direction, vitesse * facteurVitesse, dt)
            for signal in ennemi.consommerSignaux():
                self.__surSignal(ennemi, signal)
                self.__bus.publier(evenements.SIGNAL_MONSTRE, ennemi=ennemi, signal=signal)
            if ennemi.estMort():
                continue

            distanceLocale = ennemi.getPosition().distance_to(self.__player.getPosition())
            if ennemi.etat in (TRAQUE, CHARGE) and distanceLocale < 6 and not isinstance(ennemi, (Rat, Etranger)):
                sons.repeter("poursuite", max(0.2, 1 - distanceLocale / 6), sons.cote(self.__player, ennemi))

            if isinstance(ennemi, Hurleur) and ennemi.consommerCri():
                self.__bus.publier(evenements.CRI, joueur=cible, ennemi=ennemi)
                self.faireDuBruit(cible.getPosition(), config.bruitCri, visible=False)
                self.__bus.publier(evenements.MESSAGE, texte="Un hurlement... Tout le labyrinthe sait où vous êtes.")

            # Les monstres se battent entre eux (goules affamées, araignées contre rats, monstres charmés)
            if ennemi.peutAttaquer():
                for autre in self.__listEnnemi:
                    if autre is ennemi or autre.estMort() or autre.estCache() or not ennemi.chasse(autre):
                        continue
                    if ennemi.toucheEntite(autre) and ennemi.attaque(autre):
                        autre.health = min(autre.health + ennemi.degatAttaque, autre.healthMax)  # attaque() a déjà blessé
                        degats = config.degatGouleMonstres if isinstance(ennemi, Goule) else max(ennemi.degatAttaque, 15)
                        self.__bus.publier(evenements.COMBAT_MONSTRES, ennemi=ennemi, cible=autre)
                        self.__blesser(ennemi, autre, degats)
                        break

            if not ennemi.estCharme():
                for joueur in vivants:
                    if joueur.estMort() or not ennemi.toucheEntite(joueur):
                        continue
                    if joueur.estInvulnerable():
                        self.__esquive(joueur, ennemi)
                        continue
                    if joueur.estInvisible():
                        continue
                    contexte.joueur, contexte.lampeEteinte = joueur, joueur.lampe.estCoupee()
                    if ennemi.attaqueAutorisee(contexte) and ennemi.attaque(joueur):
                        if isinstance(ennemi, FeuFollet):
                            self.__bus.publier(evenements.LAMPE_VOLEE, joueur=joueur, ennemi=ennemi)
                            continue
                        self.__bus.publier(evenements.JOUEUR_BLESSE, joueur=joueur, source=ennemi)
                        if joueur.estMort():
                            self.__surJoueurTombe(joueur, ennemi)

            # Première rencontre avec ce type de monstre : un conseil, une seule fois par partie
            proche = min((ennemi.getPosition().distance_to(j.getPosition()) for j in vivants), default=99)
            visible = not ennemi.estCache() and (not ennemi.estSilencieux() or isinstance(ennemi, Etranger))
            if ennemi.name not in self.__rencontres and visible and proche < 4.5 and (
                    proche < 1.5 or ennemi.lueur() is not None or self.eclaire(ennemi.getPosition())):
                self.__rencontres.add(ennemi.name)
                conseils = conseils or conseilsRencontre()
                if ennemi.name in conseils:
                    self.__bus.publier(evenements.MESSAGE, texte=conseils[ennemi.name])

    def __surSignal(self, ennemi: Ennemi, signal: str) -> None:
        """Ce que les monstres déclenchent dans le monde"""
        position = ennemi.getPosition()
        if signal == "repas" and isinstance(ennemi, Goule):
            for cadavre in self.__cadavres:
                if cadavre[0].distance_to(position) < 0.6:
                    self.__cadavres.remove(cadavre)
                    ennemi.manger()
                    break
        elif signal == "invocation":
            self.__bus.publier(evenements.MESSAGE, texte="Le Gardien rugit : ses araignées accourent !")
            for k in range(config.araigneesParNid):
                angle = k * math.tau / config.araigneesParNid
                point = position + pygame.Vector2(math.cos(angle), math.sin(angle)) * 0.25
                self.__descriptionMonstres.append(["Araignee", point.x, point.y])
                self.__listEnnemi.append(self.__creerMonstre("Araignee", point.x, point.y))
        elif signal == "onde":
            # Le Gardien frappe le sol : tout ce qui est proche est blessé et projeté
            self.faireDuBruit(position, 8)
            for joueur in self.__vivants():
                if joueur.getPosition().distance_to(position) < config.porteeOndeGardien:
                    if joueur.estInvulnerable():
                        self.__esquive(joueur, ennemi)
                        continue
                    joueur.subirDegats(18)
                    self.__bus.publier(evenements.JOUEUR_BLESSE, joueur=joueur, source=ennemi)
                    if joueur.estMort():
                        self.__surJoueurTombe(joueur, ennemi)
            for autre in self.__listEnnemi:
                if autre is not ennemi and not autre.estMort() and autre.getPosition().distance_to(position) < config.porteeOndeGardien:
                    autre.repousser(autre.getPosition() - position, 5)
        elif signal == "rune" and isinstance(ennemi, Etranger):
            ennemi.health = 0  # il s'efface sans laisser de cadavre
            rune = Items(TypeItem.RUNE, position, ennemi.rune)
            rune.id = self.__nouvelId()
            self.__listItems.append(rune)
            self.__bus.publier(evenements.MESSAGE, texte="La silhouette s'efface. Une pierre tiède est restée là.")
        elif signal == "fuite" and isinstance(ennemi, Etranger):
            cases = self.__casesAutourDesJoueurs(6, 14)
            if cases:
                ennemi.setPosition(pygame.Vector2(self.__aleatoire().choice(cases)) + pygame.Vector2(0.5, 0.5))

    def __mettreAJourEcosysteme(self, dt) -> None:
        """Les cadavres pourrissent, les rats se reproduisent"""
        for cadavre in self.__cadavres:
            cadavre[1] -= dt
        self.__cadavres = [cadavre for cadavre in self.__cadavres if cadavre[1] > 0]
        self.__tempsAvantNaissance -= dt
        if self.__tempsAvantNaissance > 0:
            return
        self.__tempsAvantNaissance = config.intervalleNaissanceRats
        if self.__directeur.enRepit():
            return
        rats = [ennemi for ennemi in self.__listEnnemi if isinstance(ennemi, Rat) and not ennemi.estMort()]
        if 2 <= len(rats) < config.ratsMax:
            parent = self.__aleatoire().choice(rats)
            position = parent.getPosition() + pygame.Vector2(0.1, 0.05)
            self.__descriptionMonstres.append(["Rat", position.x, position.y])
            self.__listEnnemi.append(self.__creerMonstre("Rat", position.x, position.y))

    def __mettreAJourBalles(self, dt) -> None:
        """Les balles avancent, touchent les monstres (et les alliés si le tir allié est activé), et leurs effets s'appliquent"""
        vivants = self.__vivants()
        for bullet in self.__bulletList[:]:
            if bullet not in self.__bulletList:
                continue
            self.__guiderBalle(bullet, dt)
            avant = bullet.getPosition()
            bullet.deplacer(dt)
            if self.caseSous(bullet.getPosition()) == config.caseGaz:
                case = (int(bullet.getPosition().x), int(bullet.getPosition().y))
                self.__retirerBalle(bullet, bullet.getPosition())
                self.__exploserGaz(case[0], case[1], None)  # le gaz n'épargne personne
                continue
            if self.__collision.bullet_touche_mur(bullet.collisionRect):
                if bullet.boomerang and not bullet.retour:
                    bullet.setPosition(avant)
                    bullet.retour = True
                    continue
                if bullet.rebonds > 0:
                    self.__rebondir(bullet, avant)
                    continue
                self.__retirerBalle(bullet, avant)
                if bullet.arme != "lanceFlammes" and not bullet.explosion:
                    self.__bus.publier(evenements.IMPACT_MUR, position=bullet.getPosition())
                continue
            if bullet.estEpuisee():
                self.__retirerBalle(bullet, bullet.getPosition())
                continue
            if bullet.boomerang and bullet.retour and isinstance(bullet.proprietaire, Player) \
                    and bullet.getPosition().distance_to(bullet.proprietaire.getPosition()) < 0.3:
                self.__retirerBalle(bullet, bullet.getPosition())  # rattrapé au vol
                continue
            tireur = bullet.proprietaire if isinstance(bullet.proprietaire, Player) else (self.__plusProche(bullet.getPosition()) or self.__player)
            detruite = False
            for ennemi in self.__listEnnemi:
                if ennemi.estMort() or not ennemi.estTouchable() or not bullet.toucheEnnemi(ennemi):
                    continue
                self.__toucherMonstre(bullet, tireur, ennemi)
                if bullet.percant:
                    bullet.touches.add(id(ennemi))
                else:
                    detruite = True
                    break
            if not detruite:
                for joueur in vivants:
                    if joueur is bullet.proprietaire or joueur.estMort() or id(joueur) in bullet.touches \
                            or not bullet.collisionRect.colliderect(joueur.collisionRect):
                        continue
                    if bullet.soignant:
                        # Le pistolet soigneur répare les coéquipiers au lieu de les blesser
                        joueur.soigner(bullet.soignant)
                        self.__bus.publier(evenements.POUVOIR, joueur=joueur, pouvoir="soin", position=joueur.getPosition())
                    elif self.__peutBlesserJoueur(bullet.proprietaire, joueur):
                        self.__blesserJoueur(joueur, bullet.damage, bullet.proprietaire)
                    else:
                        continue
                    bullet.touches.add(id(joueur))
                    detruite = not bullet.percant
                    break
            if detruite:
                self.__retirerBalle(bullet, bullet.getPosition())

    def __peutBlesserJoueur(self, tireur, cible: Player) -> bool:
        """Tir allié activé, ou adversaire en PvP (jamais un coéquipier en 2 contre 2)"""
        if self.__modeJeu == "chacun":
            return tireur is not cible
        if self.__modeJeu == "equipes":
            return isinstance(tireur, Player) and tireur in self.__joueurs and self.equipe(tireur) != self.equipe(cible)
        return self.__tirAllie

    def equipe(self, joueur: Player) -> int:
        """2 contre 2 : J1 et J3 contre J2 et J4"""
        return self.__joueurs.index(joueur) % 2 if joueur in self.__joueurs else 0

    def modeJeu(self) -> str:
        return self.__modeJeu

    def recupScores(self) -> list[int]:
        return list(self.__scores)

    def resultatPour(self, index: int) -> str:
        """Fin d'une partie PvP : victoire ou défaite de ce joueur"""
        gagnant = self.__gagnantPvp()
        if gagnant is None:
            return "jeu"
        if self.__modeJeu == "equipes":
            return "finVictoire" if index % 2 == gagnant else "finDefaite"
        return "finVictoire" if index == gagnant else "finDefaite"

    def __gagnantPvp(self) -> int | None:
        """Index du joueur (ou de l'équipe) qui a atteint le score, ou None"""
        objectif = config.killsVictoirePvp.get(self.__modeJeu)
        if objectif is None:
            return None
        if self.__modeJeu == "equipes":
            totaux = [sum(score for i, score in enumerate(self.__scores) if i % 2 == equipe) for equipe in (0, 1)]
            return next((equipe for equipe in (0, 1) if totaux[equipe] >= objectif), None)
        return next((i for i, score in enumerate(self.__scores) if score >= objectif), None)

    def __guiderBalle(self, bullet: Bullet, dt) -> None:
        """Têtes chercheuses et boomerangs : la balle tourne vers sa cible"""
        cible = None
        if bullet.boomerang:
            if not bullet.retour and bullet.distance >= bullet.portee:
                bullet.retour = True
            if bullet.retour and isinstance(bullet.proprietaire, Player):
                cible = bullet.proprietaire.getPosition()
            vitesseRotation = 540
        elif bullet.chercheur:
            proches = [e for e in self.__listEnnemi if not e.estMort() and e.estTouchable() and id(e) not in bullet.touches
                       and e.getPosition().distance_to(bullet.getPosition()) < 6]
            if proches:
                cible = min(proches, key=lambda e: e.getPosition().distance_squared_to(bullet.getPosition())).getPosition()
            vitesseRotation = bullet.chercheur
        if cible is None:
            return
        voulu = cible - bullet.getPosition()
        if voulu.length_squared() == 0:
            return
        angle = bullet.direction.angle_to(voulu)
        angle = (angle + 180) % 360 - 180
        pas = vitesseRotation * dt
        bullet.direction = bullet.direction.rotate(max(-pas, min(pas, angle)))

    def __rebondir(self, bullet: Bullet, avant: pygame.Vector2) -> None:
        """Ricochet : on inverse l'axe qui a heurté le mur"""
        bullet.rebonds -= 1
        deplacement = bullet.getPosition() - avant
        rect = bullet.collisionRect.copy()
        bullet.setPosition(avant + pygame.Vector2(deplacement.x, 0))
        touchX = self.__collision.bullet_touche_mur(bullet.collisionRect)
        bullet.setPosition(avant)
        if touchX:
            bullet.direction.x = -bullet.direction.x
        else:
            bullet.direction.y = -bullet.direction.y
        bullet.touches.clear()
        self.__bus.publier(evenements.IMPACT_MUR, position=avant)

    def __retirerBalle(self, bullet: Bullet, position: pygame.Vector2) -> None:
        """La balle disparaît : explosion, éclats... et le boomerang revient toujours dans la main"""
        if bullet in self.__bulletList:
            self.__bulletList.remove(bullet)
        if bullet.boomerang and isinstance(bullet.proprietaire, Player) and "boomerang" in bullet.proprietaire.armes:
            bullet.proprietaire.armes["boomerang"][0] = 1
        tireur = bullet.proprietaire if isinstance(bullet.proprietaire, Player) else self.__player
        if bullet.explosion:
            self.__exploser(position, bullet.explosion, bullet.damage, tireur, bullet.aspiration)
        if bullet.fragmentation:
            for k in range(bullet.fragmentation):
                direction = pygame.Vector2(1, 0).rotate(k * 360 / bullet.fragmentation + random.uniform(-10, 10))
                eclat = Bullet(position - direction * 0.05, direction, "eclat", bullet.proprietaire)
                eclat.touches = set(bullet.touches)
                self.__bulletList.append(eclat)

    def __exploser(self, position: pygame.Vector2, rayon: float, degats: int, tireur, aspiration: float = 0) -> None:
        """Explosion : dégâts décroissants avec la distance, et un trou noir aspire tout vers son centre"""
        self.__bus.publier(evenements.EXPLOSION, position=pygame.Vector2(position), rayon=rayon, aspiration=bool(aspiration))
        self.faireDuBruit(position, 10)
        for ennemi in self.__listEnnemi:
            if ennemi.estMort() or not ennemi.estTouchable():
                continue
            distance = ennemi.getPosition().distance_to(position)
            if distance > rayon:
                continue
            if aspiration:
                ennemi.repousser(position - ennemi.getPosition(), aspiration)
            else:
                ennemi.repousser(ennemi.getPosition() - position, 4)
            self.__blesser(tireur, ennemi, max(1, round(degats * (1 - 0.6 * distance / rayon))))
        for joueur in self.__vivants():
            distance = joueur.getPosition().distance_to(position)
            if distance <= rayon and (tireur is None or joueur is tireur or self.__peutBlesserJoueur(tireur, joueur)):
                # On peut se faire sauter soi-même (à moitié)
                part = 0.35 if joueur is tireur else 1.0
                self.__blesserJoueur(joueur, max(1, round(degats * part * (1 - 0.6 * distance / rayon))), tireur)

    def __toucherMonstre(self, bullet: Bullet, tireur, ennemi: Ennemi) -> None:
        if bullet.effet == "etourdir":
            ennemi.etourdir(bullet.dureeEffet)
        elif bullet.effet == "bruler":
            ennemi.bruler(bullet.dureeEffet)
        if bullet.repousser:
            ennemi.repousser(bullet.direction, bullet.repousser)
        self.__blesser(tireur, ennemi, bullet.damage)
        if bullet.vampire and isinstance(tireur, Player) and not tireur.estMort():
            tireur.soigner(max(1, round(bullet.damage * bullet.vampire)))
        if bullet.chaine:
            # L'arc saute de monstre en monstre, en s'affaiblissant
            touches, courant, degats = {id(ennemi)}, ennemi, bullet.damage
            points = [ennemi.getPosition()]
            for _ in range(bullet.chaine):
                degats = max(1, round(degats * config.attenuationChaine))
                suivants = [e for e in self.__listEnnemi if id(e) not in touches and not e.estMort() and e.estTouchable()
                            and e.getPosition().distance_to(courant.getPosition()) < config.porteeChaine]
                if not suivants:
                    break
                courant = min(suivants, key=lambda e: e.getPosition().distance_squared_to(courant.getPosition()))
                touches.add(id(courant))
                points.append(courant.getPosition())
                self.__blesser(tireur, courant, degats)
            if len(points) > 1:
                self.__bus.publier(evenements.ARC_ELECTRIQUE, points=[[p.x, p.y] for p in points])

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
            self.__listEnnemi.append(self.__creerMonstre("Araignee", position.x, position.y))

    # region Mécaniques des cartes
    def __mettreAJourCarte(self, dt) -> None:
        """Lave, éboulements de la grotte, tombes du cimetière, vagues du colisée"""
        vivants = self.__vivants()
        # Lave : brûle les joueurs (sauf en roulant par-dessus) et enflamme les monstres
        for index, joueur in enumerate(self.__joueurs):
            if joueur.estMort() or joueur.enRoulade() or self.caseSous(joueur.getPosition()) != config.caseLave:
                self.__brulureLave[index] = 0.0
                continue
            self.__brulureLave[index] = self.__brulureLave.get(index, 0.0) + config.degatsLave * dt
            if self.__brulureLave[index] >= 1:
                degats = int(self.__brulureLave[index])
                self.__brulureLave[index] -= degats
                self.__blesserJoueur(joueur, degats, None, forcer=True)
        if self.__carte in ("volcan",):
            for ennemi in self.__listEnnemi:
                if not ennemi.estMort() and not ennemi.traverseMurs() and self.caseSous(ennemi.getPosition()) == config.caseLave:
                    ennemi.bruler(1.0)
        if self.__carte == "grotte":
            self.__mettreAJourEboulements(dt, vivants)
        elif self.__carte == "cimetiere":
            self.__mettreAJourTombes(dt, vivants)
        elif self.__carte == "colisee":
            self.__mettreAJourVagues(dt, vivants)

    def __mettreAJourEboulements(self, dt, vivants) -> None:
        self.__tempsAvantEboulement -= dt
        if self.__tempsAvantEboulement <= 0 and vivants:
            self.__tempsAvantEboulement = random.uniform(*config.intervalleEboulement)
            cible = random.choice(vivants)
            for _ in range(10):
                position = cible.getPosition() + pygame.Vector2(random.uniform(-1.5, 1.5), random.uniform(-1.5, 1.5))
                if not estBloquant(self.caseSous(position)):
                    self.__eboulements.append([position, config.delaiEboulement])
                    self.__bus.publier(evenements.EBOULEMENT, position=position, delai=config.delaiEboulement)
                    break
        for eboulement in self.__eboulements[:]:
            eboulement[1] -= dt
            if eboulement[1] > 0:
                continue
            self.__eboulements.remove(eboulement)
            position = eboulement[0]
            self.__bus.publier(evenements.EXPLOSION, position=position, rayon=config.rayonEboulement, aspiration=False)
            for joueur in vivants:
                if joueur.getPosition().distance_to(position) <= config.rayonEboulement:
                    self.__blesserJoueur(joueur, config.degatsEboulement, None, forcer=True)
            for ennemi in self.__listEnnemi:
                if not ennemi.estMort() and ennemi.estTouchable() and ennemi.getPosition().distance_to(position) <= config.rayonEboulement:
                    self.__blesser(None, ennemi, config.degatsEboulement)

    def __mettreAJourTombes(self, dt, vivants) -> None:
        self.__tempsAvantTombe -= dt
        if self.__tempsAvantTombe > 0 or self.__monstresTombes >= config.monstresTombesMax or not vivants:
            return
        self.__tempsAvantTombe = config.intervalleTombe
        tombes = [tuple(t) for t in self.__extrasCarte.get("tombes", [])]
        proches = [t for t in tombes if 3 <= min(j.getPosition().distance_to(pygame.Vector2(t) + pygame.Vector2(0.5, 0.5)) for j in vivants) <= 9]
        if not proches:
            return
        x, y = random.choice(proches)
        for dx, dy in ((0, 1), (1, 0), (0, -1), (-1, 0)):
            if not estBloquant(self.__labyrinthe.grille[x + dx][y + dy]):
                nom = "Goule" if random.random() < 0.3 else "Fantome"
                self.__ajouterMonstre(nom, x + dx + 0.5, y + dy + 0.5)
                self.__monstresTombes += 1
                self.faireDuBruit(pygame.Vector2(x + 0.5, y + 0.5), 5)
                self.__bus.publier(evenements.MESSAGE, texte="Une tombe s'ouvre, quelque part tout près...")
                return

    def __mettreAJourVagues(self, dt, vivants) -> None:
        if self.__vague > len(config.vaguesColisee):
            return
        if any(not ennemi.estMort() for ennemi in self.__monstresVague):
            return
        self.__tempsAvantVague -= dt
        if self.__tempsAvantVague > 0:
            return
        self.__tempsAvantVague = config.pauseEntreVagues
        if self.__vague == len(config.vaguesColisee):
            # Dernière vague vaincue : la clé tombe au centre
            centre = self.__extrasCarte.get("centre", (len(self.__labyrinthe.grille) // 2, len(self.__labyrinthe.grille[0]) // 2))
            cle = Items(TypeItem.CLE, pygame.Vector2(centre) + pygame.Vector2(0.5, 0.5))
            cle.id = self.__nouvelId()
            self.__listItems.append(cle)
            self.__bus.publier(evenements.MESSAGE, texte="La foule invisible rugit : la clé tombe au centre de l'arène !")
            self.__vague += 1
            return
        composition = config.vaguesColisee[self.__vague]
        self.__vague += 1
        self.__bus.publier(evenements.MESSAGE, texte=f"Vague {self.__vague} / {len(config.vaguesColisee)} : les grilles se lèvent !")
        bords = self.__casesAutourDesJoueurs(5, 99) or self.__casesAutourDesJoueurs(2, 99)
        self.__monstresVague = []
        for nom, nombre in composition.items():
            nombre = max(1, round(nombre * (0.75, 1.0, 1.3)[self.__difficulte]))
            for _ in range(nombre):
                x, y = random.choice(bords)
                self.__monstresVague.append(self.__ajouterMonstre(nom, x + 0.5, y + 0.5))

    def __ajouterMonstre(self, nom: str, x: float, y: float) -> Ennemi:
        """Un monstre qui apparaît en cours de partie (les clients le créent en le voyant arriver dans l'état)"""
        ennemi = self.__creerMonstre(nom, x, y)
        self.__descriptionMonstres.append([nom, x, y])
        self.__listEnnemi.append(ennemi)
        return ennemi

    def __exploserGaz(self, x: int, y: int, tireur) -> None:
        """Mine : une poche de gaz touchée par une balle ou une flamme explose, et toutes les cases voisines avec"""
        grille = self.__labyrinthe.grille
        aTraiter, consumees = [(x, y)], []
        while aTraiter:
            cx, cy = aTraiter.pop()
            if not (0 <= cx < len(grille) and 0 <= cy < len(grille[0])) or grille[cx][cy] != config.caseGaz:
                continue
            grille[cx][cy] = config.caseVide
            consumees.append((cx, cy))
            self.__mursOuverts.append([cx, cy])
            aTraiter += [(cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)]
        for k, (cx, cy) in enumerate(consumees):
            if k % 2 == 0:
                self.__exploser(pygame.Vector2(cx + 0.5, cy + 0.5), config.rayonExplosionGaz, config.degatsExplosionGaz, tireur)
        self.__actualiserMurs()
    # endregion

    def __mettreAJourDirecteur(self, dt) -> None:
        """Le directeur règle le rythme : répit quand on est submergé, traque quand tout est trop calme"""
        vivants = self.__vivants()
        degats = 0
        for index, joueur in enumerate(self.__joueurs):
            avant = self.__vieAvant.get(index, joueur.health)
            degats += max(0, avant - joueur.health)
            self.__vieAvant[index] = joueur.health
        if degats:
            self.__directeur.blessure(degats)
        poursuivants = sum(1 for ennemi in self.__listEnnemi
                           if not ennemi.estMort() and ennemi.etat in (TRAQUE, CHARGE, CHASSE) and not ennemi.estCharme()
                           and any(ennemi.getPosition().distance_to(j.getPosition()) < config.distancePoursuite for j in vivants))
        vieMinimale = min((j.health / j.healthMax for j in vivants), default=1.0)
        for action in self.__directeur.mettreAJour(dt, poursuivants, vieMinimale):
            if action == ACTION_REPIT:
                self.__phenomenes.reporter(config.dureeRepit[self.__difficulte])
                self.__bus.publier(evenements.MESSAGE, texte="Le labyrinthe semble retenir son souffle...")
            elif action == ACTION_TRAQUE and vivants:
                cible = self.__aleatoire().choice(vivants)
                self.faireDuBruit(cible.getPosition(), config.rayonTraque, visible=False)
                self.__bus.publier(evenements.MESSAGE, texte="Un hurlement lointain... Quelque chose vous a flairé.")
        self.__aider(dt, vivants)

    def __aider(self, dt, vivants) -> None:
        """
        Filet de sécurité : sans munitions ou presque mort, et rien à ramasser, un objet « tombe » non loin.
        Limité par partie (moins d'aide en difficile), pour ne jamais rester bloqué sans rendre le jeu facile.
        """
        self.__tempsAvantAide -= dt
        if self.__tempsAvantAide > 0 or self.__aidesRestantes <= 0 or not vivants:
            return
        self.__tempsAvantAide = config.intervalleAide
        restants = {item.typeItem for item in self.__listItems}
        besoin = None
        for joueur in vivants:
            armesAFeu = [nom for nom in joueur.armes if not config.armes[nom].get("corpsACorps")]
            if armesAFeu and all(sum(joueur.armes[nom]) == 0 for nom in armesAFeu) and TypeItem.MUNITION not in restants:
                besoin = (joueur, TypeItem.MUNITION)
            elif joueur.health / joueur.healthMax < config.vieBasseDirecteur and TypeItem.BANDAGE not in restants:
                besoin = (joueur, TypeItem.BANDAGE)
            if besoin:
                break
        if besoin is None:
            return
        joueur, typeItem = besoin
        cases = [c for c in self.__casesAutourDesJoueurs(3, 7)
                 if c[0] != int(joueur.getPosition().x) or c[1] != int(joueur.getPosition().y)]
        if not cases:
            return
        x, y = self.__aleatoire().choice(cases)
        item = Items(typeItem, pygame.Vector2(x + 0.5, y + 0.5))
        item.id = self.__nouvelId()
        self.__listItems.append(item)
        self.__aidesRestantes -= 1
        self.faireDuBruit(item.getPosition(), 2.5)
        self.__bus.publier(evenements.MESSAGE, texte="Quelque chose est tombé, pas loin...")

    def recupDirecteur(self) -> Directeur:
        return self.__directeur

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
        if self.__ralenti > 0:
            # Esquive au dernier moment : le temps ralentit un instant (seulement seul : en réseau, tout le monde subirait)
            self.__ralenti -= dt
            dt *= config.facteurRalentiEsquive

        self.__mettreAJourUltimes(dt)
        for joueur in self.__vivants():
            joueur.gagnerUltime(config.ultimeParSeconde * dt)
            joueur.mettreAJourRoulade(dt)
            if joueur.mettreAJourRecharge(dt):
                self.__bus.publier(evenements.RECHARGE_FIN, joueur=joueur)
            joueur.mettreAJourPouvoirs(dt)
            joueur.mettreAJourOpacite(dt)

        nouveau = self.__phenomenes.mettreAJour(dt)
        if nouveau is not None:
            self.__declencherPhenomene(nouveau)

        self.__orienterLampe(dt)
        mouvement = self.__player_mouvement(dt)
        # Armes automatiques : on tire tant que la détente est enfoncée
        if self.entreesLocalesActives and not self.__player.estMort() and self.__player.arme()["auto"]:
            if pygame.key.get_pressed()[config.touches["Tirer"]]:
                self.__tirer(self.__player)
        for index, maintenu in self.__tirsMaintenus.items():
            if maintenu and 0 <= index < len(self.__joueurs) and not self.__joueurs[index].estMort() and self.__joueurs[index].arme()["auto"]:
                self.__tirer(self.__joueurs[index])
        for index in range(len(self.__joueurs)):
            self.__mettreAJourLampe(index, dt)
        self.__mettreAJourObjets(dt)
        self.__mettreAJourReanimations(dt)
        self.__mettreAJourEcosysteme(dt)
        self.__mettreAJourDirecteur(dt)
        self.__mettreAJourCarte(dt)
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
                if item.typeItem == TypeItem.ARME:
                    infos = config.armes[item.variante]
                    rarete = config.nomsRaretes[infos.get("rarete", 0)]
                    self.__bus.publier(evenements.MESSAGE, texte=f"Arme {rarete} : {infos['nom']} ! ({nomTouche('Arme suivante')} pour changer)")
                elif item.typeItem == TypeItem.FRAGMENT:
                    self.__bus.publier(evenements.FRAGMENT_TROUVE, joueur=preneur, numero=item.variante)
                elif item.typeItem == TypeItem.RUNE:
                    self.__bus.publier(evenements.RUNE_TROUVEE, joueur=preneur, numero=item.variante)
                    self.__bus.publier(evenements.MESSAGE, texte=f"Rune de l'{config.nomsRunes[item.variante]}... Elle pulse doucement.")
                if item.typeItem == TypeItem.CLE:
                    for joueur in self.__joueurs:
                        joueur.aCle = True  # la clé est à toute l'équipe
                    self.__bus.publier(evenements.SORTIE_OUVERTE, joueur=preneur)
                    self.__bus.publier(evenements.MESSAGE, texte="La clé ! La sortie est ouverte. Fuyez.")
            elif item.progression() > 0 and preneur is self.__player:
                sons.repeter("ramassage")

        self.__mettreAJourBalles(dt)

        self.__vue.mettreAJour(dt, self.__player.getPosition(), mouvement, self.recupPolygoneLampe(),
                               self.__player.lampe.intensite(), self.__objets, self.__joueurs)

        if self.__modeJeu != "coop":
            resultat = self.resultatPour(self.__indexLocal)
            if resultat == "finVictoire":
                self.__bus.publier(evenements.VICTOIRE, statistiques=self.recupStatistiques())
            elif resultat == "finDefaite":
                self.__bus.publier(evenements.DEFAITE, statistiques=self.recupStatistiques())
            return resultat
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
                            joueur.fusees, joueur.leurres, arrondi(joueur.recupTempsRecharge()),
                            joueur.armeActuelle, joueur.armes, arrondi(joueur.rechargePouvoir), arrondi(joueur.tempsPouvoir),
                            arrondi(joueur.progressionReanimation), arrondi(joueur.tempsATerre), arrondi(joueur.tempsRoulade),
                            arrondi(joueur.tempsReapparition), arrondi(joueur.tempsProtection),
                            arrondi(joueur.ultime), arrondi(joueur.tempsUltime)])
        ennemis = []
        for ennemi in self.__listEnnemi:
            position = ennemi.getPosition()
            ennemis.append([arrondi(position.x), arrondi(position.y), ennemi.health, ennemi.etat,
                            arrondi(ennemi.tempsEtourdi), arrondi(ennemi.recupTempsAnimation()),
                            arrondi(getattr(ennemi, "tempsPreparation", getattr(ennemi, "tempsPhase", 0.0))),
                            nomType(ennemi), arrondi(getattr(ennemi, "lumiereVolee", 0.0))])
        return {"t": "etat", "temps": arrondi(self.__horloge.maintenant()), "j": joueurs, "e": ennemis, "sc": self.__scores,
                "z": [[arrondi(x), arrondi(y), rayon, list(couleur), arrondi(t)] for x, y, rayon, couleur, t in self.zonesUltimes()],
                "i": [[item.id, item.typeItem.value, arrondi(item.getPosition().x), arrondi(item.getPosition().y),
                       arrondi(item.progression()), item.variante] for item in self.__listItems],
                "b": [[arrondi(b.getPosition().x), arrondi(b.getPosition().y), arrondi(b.direction.x), arrondi(b.direction.y), b.arme]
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
        joueur.tempsRoulade = float(message.get("roul", 0.0))
        visee = pygame.Vector2(message.get("tx", 0), message.get("ty", 0))
        joueur.directionTir = visee.normalize() if visee.length_squared() > 0 else None
        for x, y, rayon, visible in message.get("bruits", []):
            self.faireDuBruit(pygame.Vector2(x, y), rayon, visible=False)  # le client a déjà affiché son onde
        self.__tirsMaintenus[index] = bool(message.get("tir", False))
        for action in message.get("appuis", []):
            if action in ACTIONS_PONCTUELLES:
                self.__executerAction(joueur, action)

    def deconnecterJoueur(self, index: int) -> None:
        """Un client est parti : son personnage s'effondre (il ne reviendra pas)"""
        if 0 <= index < len(self.__joueurs) and not self.__joueurs[index].estMort():
            self.__joueurs[index].health = 0
            self.__bus.publier(evenements.MESSAGE, texte=f"{self.nomJoueur(self.__joueurs[index])} s'est déconnecté.")
    # endregion

    # region Réseau : client
    def appliquerEtat(self, etat: dict) -> None:
        """Recopie l'état reçu de l'hôte (sauf le déplacement du joueur local, calculé ici pour ne sentir aucun retard)"""
        for index, donnees in enumerate(etat["j"][:len(self.__joueurs)]):
            (x, y, dvx, dvy, vie, opacite, intensite, direction, enMouvement, tempsAnimation, barillet, reserve,
             endurance, essouffle, rechargeFlash, fusees, leurres, tempsRecharge, arme, armes, rechargePouvoir,
             tempsPouvoir, reanimation, tempsATerre, tempsRoulade, tempsReapparition, tempsProtection, ultime, tempsUltime) = donnees
            joueur = self.__joueurs[index]
            joueur.armes = {nom: list(valeurs) for nom, valeurs in armes.items() if nom in config.armes}
            joueur.armeActuelle = arme if arme in config.armes else joueur.armeActuelle
            joueur.rechargePouvoir, joueur.tempsPouvoir = rechargePouvoir, tempsPouvoir
            joueur.progressionReanimation, joueur.tempsATerre = reanimation, tempsATerre
            joueur.tempsReapparition, joueur.tempsProtection = tempsReapparition, tempsProtection
            joueur.ultime, joueur.tempsUltime = ultime, tempsUltime
            if index != self.__indexLocal or joueur.estMort() or vie <= 0:
                joueur.tempsRoulade = tempsRoulade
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
                self.__listEnnemi.append(self.__creerMonstre(nom, x, y))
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

        self.__scores = list(etat.get("sc", self.__scores))
        self.__zonesClient = etat.get("z", [])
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
        for identifiant, type, x, y, progression, variante in etat["i"]:
            item = items.get(identifiant)
            if item is None:
                item = Items(TypeItem(type), pygame.Vector2(x, y), variante)
                item.id = identifiant
            item.definirProgression(progression)
            nouveaux.append(item)
        self.__listItems = nouveaux

        self.__bulletList = [Bullet(pygame.Vector2(x, y), pygame.Vector2(dx, dy), arme) for x, y, dx, dy, arme in etat["b"]]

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
        self.__player.mettreAJourRoulade(dt)
        mouvement = self.__player_mouvement(dt)
        for index in range(len(self.__joueurs)):
            self.__mettreAJourLampe(index, dt, simuler=False)
        for objet in self.__objets:
            self.__calculerLumiereObjet(objet)
        sons.jouerSonsJeu(self.__player, self.__listEnnemi, self.__fin, dt)
        self.__vue.mettreAJour(dt, self.__player.getPosition(), mouvement, self.recupPolygoneLampe(),
                               self.__player.lampe.intensite(), self.__objets, self.__joueurs)
        return "jeu"

    def etatPourHote(self) -> dict:
        """Ce que le client envoie à l'hôte : son déplacement, ses bruits et ses actions depuis le dernier envoi"""
        joueur = self.__player
        direction, enMouvement, tempsAnimation = joueur.recupAnimation()
        message = {"t": "joueur", "x": arrondi(joueur.getPosition().x), "y": arrondi(joueur.getPosition().y),
                   "dvx": arrondi(joueur.directionVue.x), "dvy": arrondi(joueur.directionVue.y),
                   "dir": direction, "mvt": enMouvement, "anim": arrondi(tempsAnimation),
                   "end": arrondi(joueur.endurance), "ess": joueur.estEssouffle(),
                   "bruits": self.__bruitsEnAttente, "appuis": self.__actionsEnAttente,
                   "roul": arrondi(joueur.tempsRoulade),
                   "tx": arrondi(joueur.directionTir.x) if joueur.directionTir else 0,
                   "ty": arrondi(joueur.directionTir.y) if joueur.directionTir else 0,
                   "tir": self.entreesLocalesActives and joueur.arme()["auto"] and bool(pygame.key.get_pressed()[config.touches["Tirer"]])}
        self.__bruitsEnAttente, self.__actionsEnAttente = [], []
        return message
    # endregion

    def dessiner(self) -> None:
        # Dessine le plateau de jeu avec les character (la caméra est mise à jour dans updateJeu)
        autres = [joueur for joueur in self.__joueurs if joueur is not self.__player]
        self.__vue.dessiner([self.__player] + autres + [self.__fin] + self.__listItems + self.__bulletList + self.__listEnnemi,
                            self.etatRendu())
