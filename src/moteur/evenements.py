from collections import defaultdict

# Noms des événements du jeu (le gameplay les publie, le son, l'affichage et les effets les écoutent)
TIR = "tir"
DERNIER_TIR = "dernierTir"
TIR_VIDE = "tirVide"
RECHARGE_DEBUT = "rechargeDebut"
RECHARGE_FIN = "rechargeFin"
JOUEUR_BLESSE = "joueurBlesse"
ENNEMI_TOUCHE = "ennemiTouche"
ENNEMI_MORT = "ennemiMort"
IMPACT_MUR = "impactMur"
OBJET_RAMASSE = "objetRamasse"
VICTOIRE = "victoire"
DEFAITE = "defaite"
FLASH = "flash"
POUVOIR_INDISPONIBLE = "pouvoirIndisponible"
FUSEE_LANCEE = "fuseeLancee"
LEURRE_LANCE = "leurreLance"
LEURRE_JOUE = "leurreJoue"
CRI = "cri"
SORTIE_SCELLEE = "sortieScellee"
SORTIE_OUVERTE = "sortieOuverte"
BRUIT = "bruit"
MESSAGE = "message"
JOUEUR_TOMBE = "joueurTombe"
SIGNAL_MONSTRE = "signalMonstre"  # mimique dévoilée, fouisseur qui émerge, surgit ou replonge
LAMPE_VOLEE = "lampeVolee"
PHENOMENE = "phenomene"
MUR_EFFONDRE = "murEffondre"
POUVOIR = "pouvoir"  # pouvoir de classe utilisé
ARME_CHANGEE = "armeChangee"
COUP_POING = "coupPoing"
SIGNAL_JOUEUR = "signalJoueur"  # un joueur marque un endroit pour son équipe (touche V)
ROULADE = "roulade"  # un joueur esquive en roulant
ESQUIVE = "esquive"  # un coup évité grâce à la roulade
SERIE = "serie"  # éliminations enchaînées (kwarg nombre)
EXPLOSION = "explosion"  # kwargs position, rayon, aspiration
ARC_ELECTRIQUE = "arcElectrique"  # kwarg points (liste de [x, y])
TELEPORTATION = "teleportation"  # kwargs joueur, depart, arrivee
EBOULEMENT = "eboulement"  # kwargs position, delai : des pierres vont tomber ici
ULTIME = "ultime"  # kwargs joueur, classe, position
BULLE = "bulle"  # un joueur parle (les répliques de Darren)
MONSTRE_CHARME = "monstreCharme"
JOUEUR_REANIME = "joueurReanime"
FRAGMENT_TROUVE = "fragmentTrouve"
RUNE_TROUVEE = "runeTrouvee"
COMBAT_MONSTRES = "combatMonstres"


class BusEvenements:
    """
    Bus d'événements : découple le gameplay de ce qui réagit (son, caméra, interface, effets).
    Les abonnés sont appelés immédiatement, dans l'ordre d'abonnement.
    """

    def __init__(self) -> None:
        self.__abonnes = defaultdict(list)

    def abonner(self, nom: str, fonction) -> None:
        if fonction not in self.__abonnes[nom]:
            self.__abonnes[nom].append(fonction)

    def desabonner(self, nom: str, fonction) -> None:
        if fonction in self.__abonnes[nom]:
            self.__abonnes[nom].remove(fonction)

    def publier(self, nom: str, **donnees) -> None:
        # Copie de la liste : un abonné peut se désabonner pendant l'envoi
        for fonction in list(self.__abonnes[nom]):
            fonction(**donnees)

    def nombreAbonnes(self, nom: str) -> int:
        return len(self.__abonnes[nom])

    def vider(self) -> None:
        self.__abonnes.clear()
