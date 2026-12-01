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
    sons.update(synthetiser())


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

    fabriques = {"flash": flash, "fusee": fusee, "cri": cri, "cle": cle, "verrou": verrou,
                 "Rodeur": rodeur, "Hurleur": hurleur, "Araignee": araignee}
    resultat = {}
    for nom, fabrique in fabriques.items():
        son = __creerSon(list(fabrique()))
        if son is not None:
            resultat[nom] = son
    return resultat
# endregion


# Sons joués en ramassant un objet (par défaut : le son qui porte le nom de l'objet)
SONS_RAMASSAGE = {"fusee": "munition", "leurre": "munition"}


def __surLeurreJoue(joueur, position, **_) -> None:
    # La boîte à musique joue en boucle, plus fort quand on est près
    nom = "hasard_boite_a_musique"
    if nom in sons and sons[nom].get_num_channels() == 0:
        ecart = position - joueur.getPosition()
        volume = max(0.15, 1 - ecart.length() / 10)
        jouer(nom, volume, ecart.x / ecart.length() if ecart.length() > 0.1 else 0)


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
    bus.abonner(evenements.TIR, lambda **_: jouer("tir"))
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
        vivants = [ennemi for ennemi in ennemis if not ennemi.estMort()]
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
