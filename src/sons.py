import array
import math
import os
import random
import pygame
import config
from moteur import evenements

sons = {}
# Canaux réservés : un seul son à la fois sur chacun, donc pas de superposition
CANAL_MONSTRE, CANAL_SORTIE, CANAL_HASARD = 0, 1, 2
cible = None  # monstre que l'on entend
joueurLocal = None  # joueur de cet ordinateur (en réseau, les sons personnels des autres ne sont pas joués)


def personnel(joueur) -> bool:
    return joueurLocal is None or joueur is None or joueur is joueurLocal


def charger() -> None:
    if not pygame.mixer.get_init():
        return  # pas de carte son : le jeu reste jouable, en silence
    pygame.mixer.set_num_channels(16)
    pygame.mixer.set_reserved(3)
    for fichier in os.listdir(config.sons_jeu_path):
        try:
            sons[fichier.removesuffix(".wav")] = pygame.mixer.Sound(os.path.join(config.sons_jeu_path, fichier))
        except pygame.error as erreur:
            print(f"Son ignoré ({fichier}) : {erreur}")
    if not config.packSons or len(sons) < 60:
        # Sons d'origine : ceux des nouvelles mécaniques sont fabriqués ici (le pack les contient déjà)
        sons.update({nom: son for nom, son in synthetiser().items() if nom not in sons})


# region Sons synthétisés (pas encore de vrai enregistrement pour ceux-là)
def __creerSon(echantillons) -> pygame.mixer.Sound | None:
    """Échantillons mono entre -1 et 1 -> Sound au format du mixer (16 bits signés seulement)"""
    frequence, taille, canaux = pygame.mixer.get_init()
    if taille != -16:
        return None
    donnees = array.array("h")
    for valeur in echantillons:
        entier = int(max(-1.0, min(1.0, valeur)) * 30000)
        for _ in range(canaux):
            donnees.append(entier)
    return pygame.mixer.Sound(buffer=donnees.tobytes())


def __enveloppe(i, total, attaque=0.01, frequence=44100):
    t = i / frequence
    return min(1.0, t / attaque) * (1 - i / total)


def synthetiser() -> dict:
    """Fabrique les sons des nouvelles mécaniques à partir de formules (bruit, sinus, glissandos)"""
    if not pygame.mixer.get_init():
        return {}
    frequence = pygame.mixer.get_init()[0]
    alea = random.Random(7)

    def duree(secondes):
        return int(frequence * secondes)

    def flash():
        n = duree(0.6)
        precedent = 0.0
        for i in range(n):
            precedent = precedent * 0.6 + alea.uniform(-1, 1) * 0.4  # souffle grave
            yield (precedent * 0.9 + math.sin(i / frequence * math.tau * (1800 - 1500 * i / n)) * 0.25) * __enveloppe(i, n, 0.005, frequence)

    def fusee():
        n = duree(1.2)
        for i in range(n):
            yield alea.uniform(-1, 1) * 0.35 * min(1.0, i / (frequence * 0.05)) * (1 - 0.6 * i / n)

    def cri():
        n = duree(1.4)
        phase = 0.0
        for i in range(n):
            t = i / frequence
            f = 520 + 380 * math.sin(t * 3.1) + 40 * math.sin(t * 37)  # vibrato instable
            phase += f / frequence
            dent = 2 * (phase % 1) - 1  # dent de scie : son âpre
            yield (dent * 0.55 + alea.uniform(-1, 1) * 0.25) * min(1.0, t / 0.08) * (1 - i / n) ** 0.5

    def cle():
        n = duree(0.9)
        for i in range(n):
            t = i / frequence
            note = 1318 if t < 0.15 else 1760
            yield math.sin(t * math.tau * note) * 0.45 * math.exp(-3 * (t % 0.15 if t < 0.15 else t - 0.15))

    def verrou():
        n = duree(0.35)
        for i in range(n):
            t = i / frequence
            yield (math.sin(t * math.tau * 90) * 0.7 + alea.uniform(-1, 1) * 0.3) * math.exp(-12 * t)

    def rodeur():
        n = duree(2.5)
        precedent = 0.0
        for i in range(n):
            t = i / frequence
            precedent = precedent * 0.97 + alea.uniform(-1, 1) * 0.03  # respiration rauque, très grave
            yield precedent * 6 * (0.5 + 0.5 * math.sin(t * math.tau * 0.8)) * min(1.0, t * 4) * min(1.0, (2.5 - t) * 4)

    def hurleur():
        n = duree(2.0)
        for i in range(n):
            t = i / frequence
            yield math.sin(t * math.tau * (140 + 25 * math.sin(t * 5))) * 0.35 * (0.6 + 0.4 * math.sin(t * 2.3)) * min(1.0, t * 3) * min(1.0, (2 - t) * 3)

    def araignee():
        n = duree(1.0)
        for i in range(n):
            t = i / frequence
            clic = (t * 23) % 1 < 0.04  # cliquetis de pattes
            yield alea.uniform(-1, 1) * (0.6 if clic else 0.03)

    def mimique():
        n = duree(1.2)
        for i in range(n):
            t = i / frequence
            claquement = (t * 3.3) % 1 < 0.06  # mâchoire qui claque
            yield (alea.uniform(-1, 1) * 0.5 + math.sin(t * math.tau * 70) * 0.4) * (1.0 if claquement else 0.04)

    def fouisseur():
        n = duree(2.0)
        precedent = 0.0
        for i in range(n):
            t = i / frequence
            precedent = precedent * 0.995 + alea.uniform(-1, 1) * 0.005  # grondement de terre
            yield precedent * 14 * (0.7 + 0.3 * math.sin(t * 9)) * min(1.0, t * 4) * min(1.0, (2 - t) * 4)

    def feuFollet():
        n = duree(2.0)
        for i in range(n):
            t = i / frequence
            note = 880 * (1 + 0.5 * (int(t * 3) % 3) / 3)
            yield math.sin(t * math.tau * note) * 0.12 * (0.5 + 0.5 * math.sin(t * math.tau * 1.5)) * min(1.0, t * 4) * min(1.0, (2 - t) * 4)

    def devoilee():
        n = duree(0.8)
        phase = 0.0
        for i in range(n):
            t = i / frequence
            phase += (900 - 700 * t / 0.8) / frequence
            yield ((2 * (phase % 1) - 1) * 0.5 + alea.uniform(-1, 1) * 0.4) * math.exp(-3 * t)

    def surgi():
        n = duree(1.0)
        precedent = 0.0
        for i in range(n):
            t = i / frequence
            precedent = precedent * 0.9 + alea.uniform(-1, 1) * 0.1
            yield (precedent * 5 + math.sin(t * math.tau * 55) * 0.5) * math.exp(-3.5 * t)

    def volLumiere():
        n = duree(0.9)
        for i in range(n):
            t = i / frequence
            yield math.sin(t * math.tau * (1600 - 1300 * t / 0.9)) * 0.3 * (1 - t / 0.9)

    def phenomene():
        n = duree(2.4)
        for i in range(n):
            t = i / frequence
            # Gong grave et dissonant
            yield (math.sin(t * math.tau * 65) * 0.5 + math.sin(t * math.tau * 69.5) * 0.4
                   + math.sin(t * math.tau * 131) * 0.15) * math.exp(-1.4 * t) * min(1.0, t * 30)

    def seisme():
        n = duree(2.5)
        precedent = 0.0
        for i in range(n):
            t = i / frequence
            precedent = precedent * 0.985 + alea.uniform(-1, 1) * 0.015
            yield precedent * 18 * min(1.0, t * 3) * min(1.0, (2.5 - t) * 2)

    def rat():
        n = duree(1.0)
        for i in range(n):
            t = i / frequence
            couine = (t * 2.5) % 1 < 0.12
            yield math.sin(t * math.tau * (2600 + 500 * math.sin(t * 60))) * (0.25 if couine else 0.0)

    def goule():
        n = duree(2.0)
        precedent = 0.0
        for i in range(n):
            t = i / frequence
            precedent = precedent * 0.92 + alea.uniform(-1, 1) * 0.08
            yield (precedent * 3 + math.sin(t * math.tau * 85) * 0.2) * (0.5 + 0.5 * math.sin(t * 4)) * min(1.0, t * 4) * min(1.0, (2 - t) * 4)

    def gardien():
        n = duree(2.5)
        for i in range(n):
            t = i / frequence
            yield (math.sin(t * math.tau * 48) * 0.5 + math.sin(t * math.tau * 51) * 0.4) * (0.5 + 0.5 * math.sin(t * 2.4)) * min(1.0, t * 3) * min(1.0, (2.5 - t) * 3)

    def poing():
        n = duree(0.2)
        for i in range(n):
            t = i / frequence
            yield (math.sin(t * math.tau * 110) * 0.7 + alea.uniform(-1, 1) * 0.3) * math.exp(-25 * t)

    def uppercut():
        n = duree(0.7)
        for i in range(n):
            t = i / frequence
            yield (math.sin(t * math.tau * (160 - 120 * t)) * 0.8 + alea.uniform(-1, 1) * 0.3 * math.exp(-10 * t)) * math.exp(-4 * t)

    def soin():
        n = duree(1.0)
        for i in range(n):
            t = i / frequence
            note = (523, 659, 784, 1046)[min(3, int(t * 6))]
            yield math.sin(t * math.tau * note) * 0.3 * math.exp(-2 * (t % 0.17))

    def charme():
        n = duree(0.8)
        for i in range(n):
            t = i / frequence
            f = 1200 + 900 * math.sin(min(1.0, t / 0.35) * math.pi / 2) if t < 0.35 else 1400 - 900 * (t - 0.35)
            yield math.sin(t * math.tau * f) * 0.3 * min(1.0, (0.8 - t) * 6)

    def souffle():
        n = duree(0.9)
        precedent = 0.0
        for i in range(n):
            t = i / frequence
            precedent = precedent * 0.8 + alea.uniform(-1, 1) * 0.2
            yield precedent * 1.5 * math.sin(t / 0.9 * math.pi)

    def mystere():
        n = duree(2.5)
        for i in range(n):
            t = i / frequence
            yield (math.sin(t * math.tau * 330) + math.sin(t * math.tau * 466) * 0.7 + math.sin(t * math.tau * 622) * 0.4) * 0.15 * math.exp(-1.2 * t) * min(1.0, t * 20)

    def taser():
        n = duree(0.4)
        for i in range(n):
            t = i / frequence
            yield (1 if math.sin(t * math.tau * 60) > 0 else -1) * alea.uniform(0.2, 0.5) * (1 - t / 0.4)

    def arbalete():
        n = duree(0.35)
        for i in range(n):
            t = i / frequence
            yield math.sin(t * math.tau * 180) * 0.6 * math.exp(-12 * t) + alea.uniform(-1, 1) * 0.2 * math.exp(-40 * t)

    def flamme():
        n = duree(0.5)
        precedent = 0.0
        for i in range(n):
            precedent = precedent * 0.85 + alea.uniform(-1, 1) * 0.15
            yield precedent * 1.6 * min(1.0, i / (frequence * 0.05)) * min(1.0, (n - i) / (frequence * 0.1))

    def roulade():
        n = duree(0.32)
        precedent = 0.0
        for i in range(n):
            t = i / n
            precedent = precedent * 0.7 + alea.uniform(-1, 1) * 0.3  # froissement
            yield precedent * 1.4 * math.sin(math.pi * t) + math.sin(i / frequence * math.tau * (160 - 80 * t)) * 0.15 * (1 - t)

    def esquive():
        n = duree(0.5)
        for i in range(n):
            t = i / frequence
            yield math.sin(t * math.tau * (1400 - 900 * t)) * 0.22 * math.exp(-5 * t) + math.sin(t * math.tau * 2100) * 0.08 * math.exp(-12 * t)

    def explosion():
        n = duree(1.3)
        precedent = 0.0
        for i in range(n):
            t = i / frequence
            precedent = precedent * 0.92 + alea.uniform(-1, 1) * 0.08
            yield (precedent * 5 + math.sin(t * math.tau * (70 - 30 * t)) * 0.5) * math.exp(-3.2 * t) * min(1.0, i / 60)

    def zap():
        n = duree(0.3)
        for i in range(n):
            t = i / frequence
            yield (alea.uniform(-1, 1) * 0.3 + math.sin(t * math.tau * 1900) * 0.2) * (1 if (i // 300) % 2 else 0.4) * (1 - t / 0.3)

    def serie():
        n = duree(0.4)
        for i in range(n):
            t = i / frequence
            note = 660 if t < 0.1 else 880 if t < 0.2 else 1320
            yield math.sin(t * math.tau * note) * 0.25 * math.exp(-6 * (t % 0.1 if t < 0.2 else t - 0.2))

    def signal():
        n = duree(0.35)
        for i in range(n):
            t = i / frequence
            note = 988 if t < 0.12 else 1480
            yield math.sin(t * math.tau * note) * 0.3 * math.exp(-9 * (t if t < 0.12 else t - 0.12))

    def reanimation():
        n = duree(1.2)
        for i in range(n):
            t = i / frequence
            yield math.sin(t * math.tau * (300 + 500 * t)) * 0.3 * min(1.0, (1.2 - t) * 3)

    fabriques = {"Rat": rat, "Goule": goule, "Gardien": gardien, "poing": poing, "uppercut": uppercut, "soin": soin,
                 "charme": charme, "souffle": souffle, "mystere": mystere, "taser": taser, "arbalete": arbalete,
                 "flamme": flamme, "reanimation": reanimation, "signal": signal,
                 "roulade": roulade, "esquive": esquive, "serie": serie,
                 "explosion": explosion, "zap": zap}
    fabriques.update({"flash": flash, "fusee": fusee, "cri": cri, "cle": cle, "verrou": verrou,
                 "Rodeur": rodeur, "Hurleur": hurleur, "Araignee": araignee, "Mimique": mimique,
                 "Fouisseur": fouisseur, "Feu follet": feuFollet, "devoilee": devoilee, "surgi": surgi,
                 "volLumiere": volLumiere, "phenomene": phenomene, "seisme": seisme})
    resultat = {}
    for nom, fabrique in fabriques.items():
        son = __creerSon(list(fabrique()))
        if son is not None:
            resultat[nom] = son
    return resultat
# endregion


# Sons joués en ramassant un objet (par défaut : le son qui porte le nom de l'objet)
SONS_RAMASSAGE = {"fusee": "munition", "leurre": "munition", "arme": "munition", "fragment": "cle", "rune": "cle"}


def __surLeurreJoue(joueur, position, **_) -> None:
    # La boîte à musique joue en boucle, plus fort quand on est près
    nom = "hasard_boite_a_musique"
    if nom in sons and sons[nom].get_num_channels() == 0:
        ecart = position - joueur.getPosition()
        volume = max(0.15, 1 - ecart.length() / 10)
        jouer(nom, volume, ecart.x / ecart.length() if ecart.length() > 0.1 else 0)


def __surSignalMonstre(ennemi, signal, **_) -> None:
    if joueurLocal is None or signal not in ("devoilee", "surgi"):
        return
    distance = joueurLocal.getPosition().distance_to(ennemi.getPosition())
    if distance < 8:
        jouer("devoilee" if signal == "devoilee" else "surgi", max(0.2, 1 - distance / 8), cote(joueurLocal, ennemi))


SONS_POUVOIRS = {"uppercut": "uppercut", "soin": "soin", "charme": "charme", "secondSouffle": "souffle", "instinct": "mystere",
                 "marque": "mystere", "disparition": "souffle", "nova": "flamme", "lumiereSacree": "flash"}


def __surTir(arme="revolver", **_) -> None:
    if arme == "lanceFlammes":
        repeter("flamme")
    elif arme in ("taser", "arbalete"):
        jouer(arme)
    else:
        famille = next((nom for nom, liste in config.famillesTir.items() if arme in liste), None)
        nom = f"tir_{famille}" if famille and f"tir_{famille}" in sons else "tir"
        jouer(nom, 0.6 if famille == "leger" else 1.0)


def couperTout() -> None:
    if pygame.mixer.get_init():
        pygame.mixer.stop()


def mettreEnPause() -> None:
    if pygame.mixer.get_init():
        pygame.mixer.pause()


def reprendre() -> None:
    if pygame.mixer.get_init():
        pygame.mixer.unpause()


def abonner(bus) -> None:
    """Branche les sons sur les événements du jeu"""
    bus.abonner(evenements.TIR, __surTir)
    bus.abonner(evenements.COUP_POING, lambda **_: jouer("poing"))
    bus.abonner(evenements.POUVOIR, lambda pouvoir, **_: jouer(SONS_POUVOIRS.get(pouvoir, "flash")))
    bus.abonner(evenements.MONSTRE_CHARME, lambda **_: jouer("charme"))
    bus.abonner(evenements.JOUEUR_REANIME, lambda **_: jouer("reanimation"))
    bus.abonner(evenements.ROULADE, lambda joueur=None, **_: jouer("roulade", 0.8 if personnel(joueur) else 0.35))
    bus.abonner(evenements.EXPLOSION, lambda **_: jouer("explosion", 0.9))
    bus.abonner(evenements.ULTIME, lambda **_: (jouer("mystere"), jouer("uppercut", 0.7)))
    bus.abonner(evenements.TELEPORTATION, lambda **_: jouer("esquive", 0.7))
    bus.abonner(evenements.EBOULEMENT, lambda **_: jouer("seisme", 0.5))
    bus.abonner(evenements.ARC_ELECTRIQUE, lambda **_: jouer("zap", 0.6))
    bus.abonner(evenements.SERIE, lambda joueur=None, **_: personnel(joueur) and jouer("serie", 0.7))
    bus.abonner(evenements.ESQUIVE, lambda joueur=None, **_: jouer("esquive", 0.9 if personnel(joueur) else 0.4))
    bus.abonner(evenements.SIGNAL_JOUEUR, lambda genre="ici", **_: jouer("signal", 0.9 if genre == "monstre" else 0.6))
    bus.abonner(evenements.FRAGMENT_TROUVE, lambda **_: jouer("mystere"))
    bus.abonner(evenements.RUNE_TROUVEE, lambda **_: jouer("mystere"))
    bus.abonner(evenements.ARME_CHANGEE, lambda joueur=None, **_: personnel(joueur) and jouer("recharge", 0.5))
    bus.abonner(evenements.DERNIER_TIR, lambda joueur=None, **_: personnel(joueur) and jouer("dernier_tir"))
    bus.abonner(evenements.TIR_VIDE, lambda joueur=None, **_: personnel(joueur) and jouer("vide"))
    bus.abonner(evenements.RECHARGE_DEBUT, lambda joueur=None, **_: personnel(joueur) and jouer("recharge"))
    bus.abonner(evenements.IMPACT_MUR, lambda **_: jouer("impact"))
    bus.abonner(evenements.OBJET_RAMASSE, lambda typeItem, **_: jouer(SONS_RAMASSAGE.get(typeItem.value, typeItem.value)))
    bus.abonner(evenements.FLASH, lambda **_: jouer("flash"))
    bus.abonner(evenements.POUVOIR_INDISPONIBLE, lambda joueur=None, **_: personnel(joueur) and jouer("vide"))
    bus.abonner(evenements.FUSEE_LANCEE, lambda **_: jouer("fusee"))
    bus.abonner(evenements.LEURRE_LANCE, lambda **_: jouer("recharge"))
    bus.abonner(evenements.LEURRE_JOUE, __surLeurreJoue)
    bus.abonner(evenements.CRI, lambda joueur, ennemi, **_: jouer("cri", 1, cote(joueur, ennemi)))
    bus.abonner(evenements.SORTIE_SCELLEE, lambda joueur=None, **_: personnel(joueur) and jouer("verrou"))
    bus.abonner(evenements.SORTIE_OUVERTE, lambda **_: jouer("sortie"))
    bus.abonner(evenements.JOUEUR_BLESSE, lambda joueur, source, **_: jouer("degat", 1, cote(joueur, source)))
    bus.abonner(evenements.ENNEMI_TOUCHE, lambda joueur, ennemi, **_: jouer("monstre_touche", 1, cote(joueur, ennemi)))
    bus.abonner(evenements.ENNEMI_MORT, lambda joueur, ennemi, **_: jouer("monstre_mort", 1, cote(joueur, ennemi)))
    bus.abonner(evenements.SIGNAL_MONSTRE, __surSignalMonstre)
    bus.abonner(evenements.LAMPE_VOLEE, lambda joueur, ennemi, **_: jouer("volLumiere", 1, cote(joueur, ennemi)))
    bus.abonner(evenements.PHENOMENE, lambda phenomene, **_: jouer("seisme" if phenomene == "seisme" else "phenomene"))
    bus.abonner(evenements.DEFAITE, lambda **_: jouer("mort"))
    bus.abonner(evenements.VICTOIRE, lambda **_: jouer("victoire"))


def cote(joueur, source) -> float:
    # -1 : la source est à gauche, 0 : en face ou derrière, 1 : à droite
    ecart = source.getPosition() - joueur.getPosition()
    return ecart.x / ecart.length() if ecart.length() > 0.1 else 0


def regler(canal, volume : float, cote : float) -> None:
    canal.set_volume(volume * min(1, 1 - cote), volume * min(1, 1 + cote))


def jouer(nom : str, volume : float = 1, cote : float = 0) -> None:
    if nom not in sons:
        return
    if nom in ("mort", "victoire"):
        pygame.mixer.stop()
    sons[nom].set_volume(config.volumeClic)
    sons[nom].stop()  # un même son ne se superpose pas à lui-même
    canal = sons[nom].play()
    if canal:
        regler(canal, volume, cote)


def repeter(nom : str, volume : float = 1, cote : float = 0) -> None:
    # À appeler à chaque frame : relance le son seulement quand il est terminé
    if nom in sons and sons[nom].get_num_channels() == 0:
        jouer(nom, volume, cote)


def localiser(numero : int, nom : str, joueur, source) -> None:
    # À appeler à chaque frame : le son suit la source (gauche / droite et distance)
    if nom not in sons:
        return
    canal = pygame.mixer.Channel(numero)
    volume = 1 - joueur.getPosition().distance_to(source.getPosition()) / config.distanceSon
    if volume <= 0:
        canal.stop()
        return
    if not canal.get_busy():
        sons[nom].set_volume(config.volumeClic)
        canal.play(sons[nom])
    regler(canal, volume, cote(joueur, source))


def jouerSonsJeu(joueur, ennemis : list, fin, dt : float) -> None:
    # Sons continus qui informent le joueur sur son état et ce qui l'entoure
    global cible
    if not sons:
        return
    vie = joueur.health / joueur.healthMax
    if vie <= 0.25:
        repeter("coeur_rapide")
    elif vie <= 0.5:
        repeter("coeur")
    if joueur.opacite <= config.opaciteMax * 0.4:
        repeter("lampe_faible")
    localiser(CANAL_SORTIE, "sortie", joueur, fin)

    # On entend seulement le monstre vivant le plus proche
    monstre, hasard = pygame.mixer.Channel(CANAL_MONSTRE), pygame.mixer.Channel(CANAL_HASARD)
    if cible and cible.estMort():
        monstre.stop()
    if not monstre.get_busy():
        vivants = [ennemi for ennemi in ennemis if not ennemi.estMort() and not ennemi.estSilencieux()]
        cible = min(vivants, key=lambda ennemi: ennemi.getPosition().distance_to(joueur.getPosition()), default=None)
    if cible:
        localiser(CANAL_MONSTRE, cible.name, joueur, cible)

    # Bruits d'ambiance au hasard, coupés dès qu'un monstre est proche
    if monstre.get_busy():
        hasard.fadeout(500)
    elif not hasard.get_busy() and random.random() < dt / config.tempsEntreBruits:
        bruits = [nom for nom in sons if nom.startswith("hasard_")]
        if not bruits:
            return
        bruit = sons[random.choice(bruits)]
        bruit.set_volume(config.volumeClic * config.volumeBruits)
        hasard.play(bruit)
