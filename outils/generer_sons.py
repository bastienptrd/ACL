"""
Génère le pack de sons « Lanterne » dans assets/sounds/pack/ : tous les bruitages et la musique d'ambiance,
synthétisés proprement (attaques douces, bruit filtré plutôt que bruit blanc brut, réverbération légère,
volumes normalisés, boucles sans couture). Déterministe : on peut retoucher une recette et relancer.

    uv run python outils/generer_sons.py

Les sons d'origine (assets/sounds/...) ne sont pas touchés : config.packSons choisit le pack utilisé.
"""
import array
import math
import os
import random
import wave

FREQUENCE = 44100
RACINE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "sounds", "pack")
TAU = math.tau


# region Moteur de synthèse (listes de flottants, mono)
def silence(duree):
    return [0.0] * int(duree * FREQUENCE)


def oscillateur(duree, frequence, forme="sinus", phase=0.0):
    """frequence : nombre, ou fonction t -> fréquence (glissandos). Formes adoucies : pas d'harmoniques agressives"""
    n = int(duree * FREQUENCE)
    sortie = [0.0] * n
    variable = callable(frequence)
    for i in range(n):
        t = i / FREQUENCE
        f = frequence(t) if variable else frequence
        phase += f / FREQUENCE
        p = phase % 1.0
        if forme == "sinus":
            v = math.sin(TAU * p)
        elif forme == "triangle":
            v = 4 * abs(p - 0.5) - 1
        elif forme == "carre":  # carré arrondi (3 harmoniques)
            v = (math.sin(TAU * p) + math.sin(3 * TAU * p) / 3 + math.sin(5 * TAU * p) / 5) * 0.9
        else:  # dent de scie douce (4 harmoniques)
            v = sum(math.sin(k * TAU * p) / k for k in range(1, 5)) * 0.6
        sortie[i] = v
    return sortie


def bruit(duree, graine=1):
    a = random.Random(graine)
    return [a.uniform(-1, 1) for _ in range(int(duree * FREQUENCE))]


def passeBas(signal, coupure):
    """Filtre passe-bas d'ordre 1 ; coupure en Hz (nombre ou fonction t -> Hz)"""
    sortie, y = [0.0] * len(signal), 0.0
    variable = callable(coupure)
    for i, x in enumerate(signal):
        c = coupure(i / FREQUENCE) if variable else coupure
        alpha = 1 - math.exp(-TAU * c / FREQUENCE)
        y += alpha * (x - y)
        sortie[i] = y
    return sortie


def passeHaut(signal, coupure):
    bas = passeBas(signal, coupure)
    return [x - b for x, b in zip(signal, bas)]


def passeBande(signal, bas, haut):
    return passeBas(passeHaut(signal, bas), haut)


def enveloppe(signal, attaque=0.005, declin=None, maintien=1.0, relache=0.02, courbe=4.0):
    """Attaque linéaire, puis déclin exponentiel (declin = constante de temps) ou maintien, et relâche finale"""
    n = len(signal)
    sortie = [0.0] * n
    for i in range(n):
        t = i / FREQUENCE
        if t < attaque:
            g = t / attaque
        elif declin is not None:
            g = math.exp(-(t - attaque) / declin * courbe / 4)
        else:
            g = maintien
        reste = (n - i) / FREQUENCE
        if reste < relache:
            g *= reste / relache
        sortie[i] = signal[i] * g
    return sortie


def gain(signal, g):
    return [x * g for x in signal]


def mixer(*pistes, decalages=None):
    """Additionne des pistes (avec un décalage de départ optionnel en secondes)"""
    decalages = decalages or [0] * len(pistes)
    longueur = max(len(p) + int(d * FREQUENCE) for p, d in zip(pistes, decalages))
    sortie = [0.0] * longueur
    for piste, decalage in zip(pistes, decalages):
        debut = int(decalage * FREQUENCE)
        for i, x in enumerate(piste):
            sortie[debut + i] += x
    return sortie


def saturer(signal, force=1.5):
    """Saturation douce (tanh) : épaissit sans craquer"""
    return [math.tanh(x * force) / math.tanh(force) for x in signal]


def reverb(signal, piece=0.5, mix=0.18, queue=0.8):
    """Réverbération de Schroeder (4 peignes, 2 passe-tout) : un peu d'espace autour du son"""
    queue_echantillons = int(queue * FREQUENCE)
    entree = signal + [0.0] * queue_echantillons
    retards = [int(d * (0.6 + piece)) for d in (1557, 1617, 1491, 1422)]
    retour = 0.72 + 0.12 * piece
    humide = [0.0] * len(entree)
    for retard in retards:
        tampon = [0.0] * retard
        index, filtre = 0, 0.0
        for i, x in enumerate(entree):
            y = tampon[index]
            filtre = y * 0.7 + filtre * 0.3  # amortit les aigus dans la queue
            tampon[index] = x + filtre * retour
            index = (index + 1) % retard
            humide[i] += y * 0.25
    for retard in (225, 556):
        tampon = [0.0] * retard
        index = 0
        for i, x in enumerate(humide):
            y = tampon[index]
            tampon[index] = x + y * 0.5
            humide[i] = y - x * 0.5
            index = (index + 1) % retard
    return [s * (1 - mix) + h * mix for s, h in zip(entree, humide)]


def normaliser(signal, crete=0.89):
    maximum = max((abs(x) for x in signal), default=0) or 1.0
    return [x * crete / maximum for x in signal]


def fondus(signal, debut=0.003, fin=0.02):
    """Pas de clic : le son commence et finit à zéro"""
    n = len(signal)
    a, b = int(debut * FREQUENCE), int(fin * FREQUENCE)
    sortie = list(signal)
    for i in range(min(a, n)):
        sortie[i] *= i / a
    for i in range(min(b, n)):
        sortie[n - 1 - i] *= i / b
    return sortie


def boucle(signal, croisement=0.25):
    """Boucle sans couture : la fin se fond dans le début"""
    c = int(croisement * FREQUENCE)
    corps = signal[:-c]
    for i in range(c):
        t = i / c
        corps[i] = corps[i] * t + signal[len(signal) - c + i] * (1 - t)
    return corps


def note(frequence, duree, forme="sinus", attaque=0.005, declin=0.3, harmoniques=(1.0,)):
    """Une note de cloche / de pincé : fondamentale + harmoniques qui s'éteignent plus vite"""
    pistes = []
    for k, amplitude in enumerate(harmoniques, start=1):
        pistes.append(enveloppe(gain(oscillateur(duree, frequence * k, forme), amplitude), attaque, declin / k))
    return mixer(*pistes)


def ecrire(nom, signal, crete=0.89, sansFondu=False):
    if not sansFondu:
        signal = fondus(signal)
    signal = normaliser(signal, crete)
    donnees = array.array("h", (int(max(-1.0, min(1.0, x)) * 32000) for x in signal))
    chemin = os.path.join(RACINE, nom + ".wav")
    os.makedirs(os.path.dirname(chemin), exist_ok=True)
    with wave.open(chemin, "wb") as fichier:
        fichier.setnchannels(1)
        fichier.setsampwidth(2)
        fichier.setframerate(FREQUENCE)
        fichier.writeframes(donnees.tobytes())
# endregion


# region Recettes
def coupDeFeu(grave, aigu, duree, corps, graine, queue=0.5):
    """Un tir : claquement (bruit filtré qui se referme) + corps grave (sinus qui chute) + espace"""
    claque = enveloppe(passeBas(bruit(duree, graine), lambda t: aigu * math.exp(-t * 18) + 300), 0.001, duree * 0.18)
    sourd = enveloppe(oscillateur(duree, lambda t: grave * math.exp(-t * 12) + 40), 0.001, duree * 0.25)
    return reverb(mixer(claque, gain(sourd, corps)), piece=0.6, mix=0.22, queue=queue)


def pas(graine):
    frotte = enveloppe(passeBande(bruit(0.12, graine), 120, 900), 0.004, 0.03)
    talon = enveloppe(oscillateur(0.08, lambda t: 90 - t * 300), 0.002, 0.02)
    return mixer(frotte, gain(talon, 0.6))


def battement(rapide):
    """Coeur : deux coups sourds (lub-dub), en boucle"""
    periode = 0.42 if rapide else 0.8
    coup = enveloppe(oscillateur(0.18, lambda t: 62 - t * 60), 0.004, 0.05)
    second = enveloppe(oscillateur(0.16, lambda t: 54 - t * 50), 0.004, 0.04)
    return mixer(coup, gain(second, 0.7), silence(periode), decalages=[0, 0.16 if not rapide else 0.12, 0])


def grondement(duree, base, graine, souffle=0.4):
    """Voix de monstre : grave modulé + souffle filtré, qui s'ouvre et se referme"""
    voix = oscillateur(duree, lambda t: base * (1 + 0.08 * math.sin(t * 7) + 0.04 * math.sin(t * 23)), "scie")
    voix = passeBas(voix, lambda t: 300 + 500 * math.sin(math.pi * t / duree))
    air = passeBande(bruit(duree, graine), 200, 1400)
    return enveloppe(mixer(voix, gain(air, souffle)), 0.15, None, 1.0, 0.3)


def carillon(notes, ecart=0.12, forme="sinus", declin=0.5):
    pistes = [note(f, declin * 3, forme, 0.003, declin, (1.0, 0.4, 0.15)) for f in notes]
    return reverb(mixer(*pistes, decalages=[k * ecart for k in range(len(notes))]), 0.7, 0.3, 1.2)


def recettes():
    a = random.Random(42)
    r = {}
    # Armes
    r["tir"] = coupDeFeu(140, 5000, 0.45, 0.9, 1)
    r["tir_leger"] = coupDeFeu(200, 6500, 0.25, 0.5, 2, 0.3)
    r["tir_lourd"] = saturer(coupDeFeu(80, 3500, 0.8, 1.4, 3, 0.9), 1.3)
    r["tir_energie"] = reverb(mixer(enveloppe(oscillateur(0.35, lambda t: 1800 * math.exp(-t * 9) + 200, "triangle"), 0.002, 0.08),
                                    gain(enveloppe(passeHaut(bruit(0.2, 4), 3000), 0.001, 0.03), 0.3)), 0.5, 0.25)
    r["tir_souffle"] = enveloppe(passeBande(bruit(0.25, 5), 600, lambda t: 4000 * math.exp(-t * 10) + 500), 0.01, 0.06)
    r["dernier_tir"] = mixer(coupDeFeu(140, 5000, 0.45, 0.9, 6), gain(note(1320, 0.3, "triangle", 0.002, 0.08), 0.25), decalages=[0, 0.18])
    r["vide"] = mixer(enveloppe(passeBande(bruit(0.06, 7), 2000, 6000), 0.001, 0.01), gain(note(900, 0.08, "triangle", 0.001, 0.02), 0.4))
    r["recharge"] = mixer(*(enveloppe(passeBande(bruit(0.07, 8 + k), 1500, 5000), 0.001, 0.015) for k in range(3)),
                          gain(note(520, 0.12, "triangle", 0.001, 0.03), 0.5), decalages=[0, 0.12, 0.3, 0.42])
    r["impact"] = mixer(enveloppe(passeBande(bruit(0.12, 9), 500, 3000), 0.001, 0.025), gain(enveloppe(oscillateur(0.1, 180), 0.001, 0.02), 0.4))
    r["arbalete"] = mixer(enveloppe(oscillateur(0.3, lambda t: 220 - t * 200, "triangle"), 0.002, 0.07),
                          gain(enveloppe(passeBande(bruit(0.15, 10), 800, 3000), 0.003, 0.04), 0.5))
    r["taser"] = enveloppe(mixer(oscillateur(0.35, 2200, "carre"), gain(passeHaut(bruit(0.35, 11), 2500), 0.6)), 0.005, None, 1.0, 0.08)
    r["taser"] = [x * (0.6 + 0.4 * math.sin(i / FREQUENCE * TAU * 55)) for i, x in enumerate(r["taser"])]
    r["flamme"] = boucle(passeBas(bruit(1.3, 12), lambda t: 900 + 400 * math.sin(t * 11)), 0.3)
    r["poing"] = mixer(enveloppe(oscillateur(0.15, lambda t: 120 - t * 300), 0.001, 0.035), gain(enveloppe(passeBas(bruit(0.08, 13), 1500), 0.001, 0.015), 0.6))
    r["explosion"] = reverb(saturer(mixer(
        enveloppe(passeBas(bruit(1.6, 14), lambda t: 2500 * math.exp(-t * 4) + 120), 0.002, 0.5),
        gain(enveloppe(oscillateur(1.2, lambda t: 70 * math.exp(-t * 2) + 28), 0.002, 0.45), 1.2)), 1.6), 0.8, 0.25, 1.4)
    r["zap"] = enveloppe(mixer(oscillateur(0.3, lambda t: 900 + 600 * math.sin(t * 90), "carre"), gain(passeHaut(bruit(0.3, 15), 3000), 0.4)), 0.002, 0.07)
    # Joueur
    r["pas"] = mixer(pas(16), pas(17), silence(0.36), decalages=[0, 0.18, 0])
    r["degat"] = mixer(enveloppe(oscillateur(0.3, lambda t: 160 - t * 200), 0.002, 0.07), gain(enveloppe(passeBas(bruit(0.2, 18), 1200), 0.002, 0.04), 0.7))
    r["coeur"] = battement(False)
    r["coeur_rapide"] = battement(True)
    r["mort"] = reverb(mixer(*(note(f, 2.5, "triangle", 0.05, 0.9) for f in (220, 207.65, 174.61, 146.83)), decalages=[0, 0.45, 0.9, 1.35]), 0.9, 0.35, 2.0)
    r["victoire"] = carillon([523.25, 659.25, 783.99, 1046.5, 1318.5], 0.14, "triangle", 0.6)
    r["roulade"] = enveloppe(passeBande(bruit(0.32, 19), lambda t: 300 + 1500 * math.sin(math.pi * t / 0.32), 2500), 0.02, None, 1.0, 0.08)
    r["esquive"] = reverb(enveloppe(oscillateur(0.35, lambda t: 600 + 1400 * t / 0.35, "sinus"), 0.005, 0.1), 0.5, 0.3)
    r["lampe_faible"] = enveloppe(oscillateur(0.4, lambda t: 3000 + 40 * math.sin(t * 60), "sinus"), 0.02, None, 0.25, 0.1)
    r["flash"] = reverb(mixer(enveloppe(oscillateur(0.6, lambda t: 3000 * math.exp(-t * 6) + 400, "triangle"), 0.002, 0.12),
                              gain(enveloppe(passeHaut(bruit(0.5, 20), 2000), 0.001, 0.1), 0.5)), 0.6, 0.3)
    r["fusee"] = enveloppe(passeBande(bruit(1.2, 21), 800, 4500), 0.03, None, 0.9, 0.4)
    # Objets
    r["ramassage"] = mixer(enveloppe(passeBande(bruit(0.15, 22), 1500, 5000), 0.01, None, 0.5, 0.05))
    r["munition"] = mixer(*(gain(note(f, 0.15, "triangle", 0.001, 0.04), 0.6) for f in (1200, 1500)), decalages=[0, 0.06])
    r["bandage"] = mixer(enveloppe(passeBande(bruit(0.4, 23), 1000, 6000), 0.02, None, 0.6, 0.1), gain(note(660, 0.4, "sinus", 0.01, 0.15), 0.4))
    r["pile"] = mixer(note(440, 0.4, "triangle", 0.003, 0.1), gain(note(880, 0.4, "triangle", 0.003, 0.1), 0.6), decalages=[0, 0.08])
    r["cle"] = carillon([1318.5, 1760], 0.12, "sinus", 0.4)
    r["verrou"] = mixer(enveloppe(passeBande(bruit(0.2, 24), 300, 2000), 0.001, 0.04), gain(note(140, 0.25, "triangle", 0.001, 0.06), 0.8))
    r["sortie"] = boucle(reverb(mixer(oscillateur(2.4, lambda t: 110 + 3 * math.sin(t * 2.6)), gain(oscillateur(2.4, 165.4), 0.4),
                                      gain(oscillateur(2.4, lambda t: 220 + 5 * math.sin(t * 1.3)), 0.25)), 0.8, 0.2, 0.4), 0.4)
    r["reanimation"] = carillon([392, 523.25, 659.25], 0.1, "sinus", 0.5)
    r["soin"] = carillon([523.25, 783.99, 1046.5], 0.08, "sinus", 0.45)
    r["serie"] = carillon([659.25, 880, 1318.5], 0.07, "triangle", 0.25)
    r["signal"] = carillon([987.77, 1479.98], 0.11, "sinus", 0.25)
    r["mystere"] = reverb(mixer(*(note(f, 2.2, "sinus", 0.2, 0.8) for f in (293.66, 349.23, 440, 554.37)), decalages=[0, 0.2, 0.4, 0.6]), 0.9, 0.4, 1.8)
    # Pouvoirs
    r["uppercut"] = reverb(saturer(mixer(r["poing"], gain(enveloppe(oscillateur(0.5, lambda t: 90 * math.exp(-t * 5) + 30), 0.001, 0.15), 1.2)), 1.4), 0.5, 0.2)
    r["charme"] = carillon([783.99, 987.77, 1174.66, 1567.98], 0.09, "sinus", 0.3)
    r["souffle"] = enveloppe(passeBande(bruit(0.9, 25), lambda t: 400 + 2000 * t / 0.9, 4000), 0.1, None, 1.0, 0.3)
    # Monde et phénomènes
    r["phenomene"] = reverb(mixer(oscillateur(3.0, lambda t: 55 + t * 4, "scie"), gain(oscillateur(3.0, lambda t: 82.4 - t * 3, "scie"), 0.7)), 0.9, 0.35, 2.0)
    r["phenomene"] = enveloppe(passeBas(r["phenomene"], 700), 0.6, None, 1.0, 1.2)
    r["seisme"] = enveloppe(passeBas(bruit(2.5, 26), lambda t: 120 + 60 * math.sin(t * 13)), 0.3, None, 1.0, 0.9)
    r["cri"] = reverb(saturer(enveloppe(mixer(oscillateur(1.4, lambda t: 500 + 350 * math.sin(math.pi * t / 1.4) + 30 * math.sin(t * 40), "scie"),
                                              gain(passeBande(bruit(1.4, 27), 800, 3500), 0.5)), 0.08, None, 1.0, 0.5), 1.5), 0.9, 0.35, 1.5)
    r["devoilee"] = mixer(enveloppe(passeBande(bruit(0.4, 28), 400, 3000), 0.002, 0.08), gain(grondement(0.5, 150, 29), 0.8))
    r["surgi"] = mixer(enveloppe(passeBas(bruit(0.6, 30), 900), 0.005, 0.15), gain(grondement(0.6, 90, 31), 0.9))
    r["volLumiere"] = reverb(enveloppe(oscillateur(0.9, lambda t: 1200 * math.exp(-t * 3) + 150, "sinus"), 0.01, 0.3), 0.7, 0.35)
    r["poursuite"] = boucle(mixer(*(gain(enveloppe(oscillateur(0.25, 73.4, "scie"), 0.01, 0.08), 0.8) for _ in range(4)), silence(1.6),
                                  decalages=[0, 0.4, 0.8, 1.2, 0]) , 0.05)
    r["poursuite"] = passeBas(r["poursuite"], 600)
    r["monstre_touche"] = mixer(enveloppe(passeBande(bruit(0.15, 32), 300, 2000), 0.001, 0.03), gain(grondement(0.25, 140, 33), 0.5))
    r["monstre_mort"] = reverb(mixer(grondement(0.9, 110, 34, 0.6), gain(enveloppe(passeBas(bruit(0.5, 35), 800), 0.01, 0.2), 0.5)), 0.6, 0.25)
    # Voix des monstres (en boucle tant qu'on les entend)
    r["Fantome"] = boucle(reverb(enveloppe(mixer(oscillateur(2.2, lambda t: 330 + 60 * math.sin(t * 2.1) + 10 * math.sin(t * 13)),
                                                   gain(oscillateur(2.2, lambda t: 495 + 40 * math.sin(t * 1.7)), 0.4)), 0.3, None, 0.8, 0.5), 0.9, 0.4, 0.6), 0.5)
    r["Monstre vert"] = boucle(grondement(2.0, 70, 36), 0.4)
    r["Rodeur"] = boucle(enveloppe(passeBande(bruit(1.6, 37), 150, 700), 0.4, None, 1.0, 0.5), 0.4)
    r["Hurleur"] = boucle(grondement(1.8, 180, 38, 0.6), 0.4)
    r["Araignee"] = boucle(mixer(*(gain(enveloppe(passeBande(bruit(0.03, 39 + k), 2500, 7000), 0.001, 0.008), 0.6)
                                   for k in range(10)), silence(1.0), decalages=[k * 0.09 + a.uniform(0, 0.03) for k in range(10)] + [0]), 0.05)
    r["Mimique"] = boucle(mixer(*(gain(note(a.choice((180, 220, 260)), 0.12, "triangle", 0.002, 0.03), 0.5) for _ in range(5)), silence(1.4),
                                decalages=[k * 0.25 for k in range(5)] + [0]), 0.05)
    r["Fouisseur"] = boucle(enveloppe(passeBas(bruit(1.8, 40), lambda t: 200 + 120 * math.sin(t * 5)), 0.3, None, 1.0, 0.4), 0.4)
    r["Feu follet"] = boucle(reverb(mixer(*(note(f, 1.4, "sinus", 0.1, 0.5) for f in (1567.98, 2093, 1760)), decalages=[0, 0.35, 0.7]), 0.8, 0.45, 0.6), 0.3)
    r["Rat"] = boucle(mixer(*(gain(enveloppe(oscillateur(0.06, lambda t: 3200 + 800 * math.sin(t * 200), "triangle"), 0.003, 0.015), 0.4)
                              for _ in range(3)), silence(1.2), decalages=[0, 0.1, 0.45, 0]), 0.05)
    r["Goule"] = boucle(grondement(2.0, 95, 41, 0.7), 0.4)
    r["Gardien"] = boucle(saturer(grondement(2.4, 48, 42, 0.5), 1.3), 0.5)
    r["Etranger"] = boucle(reverb(enveloppe(oscillateur(2.0, lambda t: 140 + 3 * math.sin(t * 0.8)), 0.5, None, 0.6, 0.5), 0.9, 0.5, 0.6), 0.4)
    # Bruits d'ambiance au hasard
    r["hasard_boite_a_musique"] = reverb(mixer(*(note(f, 1.2, "sinus", 0.002, 0.35, (1.0, 0.3)) for f in (1046.5, 1318.5, 1174.66, 987.77, 1046.5, 783.99)),
                                               decalages=[k * 0.38 for k in range(6)]), 0.8, 0.4, 1.5)
    r["hasard_chaines"] = reverb(mixer(*(enveloppe(passeBande(bruit(0.08, 50 + k), 2000, 7000), 0.001, 0.02) for k in range(9)),
                                       decalages=[k * 0.11 + a.uniform(0, 0.04) for k in range(9)]), 0.8, 0.4, 1.2)
    r["hasard_coups"] = reverb(mixer(*(r["poing"] for _ in range(3)), decalages=[0, 0.5, 1.0]), 0.9, 0.45, 1.5)
    r["hasard_glas"] = reverb(note(110, 4.0, "sinus", 0.005, 1.6, (1.0, 0.6, 0.35, 0.2)), 1.0, 0.4, 2.0)
    r["hasard_griffes"] = reverb(mixer(*(enveloppe(passeBande(bruit(0.4, 60 + k), 2500, 6000), 0.05, None, 0.6, 0.1) for k in range(3)),
                                       decalages=[0, 0.5, 0.9]), 0.7, 0.35, 1.0)
    r["hasard_grondement"] = enveloppe(passeBas(bruit(3.0, 70), 90), 0.8, None, 1.0, 1.2)
    r["hasard_murmures"] = reverb(enveloppe(passeBande(bruit(2.5, 71), lambda t: 500 + 300 * math.sin(t * 9) * math.sin(t * 2.3), 1800), 0.5, None, 0.7, 0.8), 0.9, 0.45, 1.5)
    r["hasard_pleurs"] = reverb(enveloppe(oscillateur(2.5, lambda t: 520 + 60 * math.sin(t * 5) - t * 40, "triangle"), 0.4, None, 0.5, 0.9), 0.9, 0.45, 1.8)
    r["hasard_porte"] = reverb(enveloppe(oscillateur(1.6, lambda t: 300 + 200 * math.sin(t * 3) + 25 * math.sin(t * 70), "scie"), 0.1, None, 0.5, 0.3), 0.8, 0.35, 1.2)
    r["hasard_rire"] = reverb(mixer(*(gain(enveloppe(oscillateur(0.16, 260 - k * 15, "triangle"), 0.01, 0.05), 0.7) for k in range(6)),
                                    decalages=[k * 0.2 for k in range(6)]), 0.9, 0.45, 1.5)
    # Menus
    r["clic"] = mixer(enveloppe(passeBande(bruit(0.04, 80), 2000, 6000), 0.001, 0.008), gain(note(1600, 0.06, "sinus", 0.001, 0.015), 0.5))
    return r


def musique():
    """Ambiance : nappe grave qui respire, vent filtré, quelques notes de cloche lointaines. 40 s, en boucle"""
    duree = 44.0
    nappe = mixer(*(gain(oscillateur(duree, lambda t, f=f, k=k: f * (1 + 0.003 * math.sin(t * (0.21 + k * 0.07)))), amplitude)
                    for k, (f, amplitude) in enumerate(((55, 0.5), (82.41, 0.35), (110.5, 0.25), (130.81, 0.12), (164.81, 0.08)))))
    nappe = [x * (0.7 + 0.3 * math.sin(i / FREQUENCE * TAU / 11)) for i, x in enumerate(nappe)]
    vent = passeBas(bruit(duree, 90), lambda t: 350 + 250 * math.sin(t * TAU / 13) + 120 * math.sin(t * TAU / 5.3))
    vent = [x * (0.5 + 0.5 * math.sin(i / FREQUENCE * TAU / 17 + 1)) for i, x in enumerate(vent)]
    a = random.Random(91)
    gamme = [220, 261.63, 293.66, 329.63, 392, 440, 523.25]
    cloches, decalages = [], []
    t = 3.0
    while t < duree - 6:
        cloches.append(gain(note(a.choice(gamme), 4.0, "sinus", 0.01, 1.4, (1.0, 0.35, 0.1)), a.uniform(0.12, 0.25)))
        decalages.append(t)
        t += a.uniform(3.5, 7.5)
    piste = mixer(gain(nappe, 0.5), gain(vent, 0.6), *cloches, decalages=[0, 0] + decalages)
    piste = reverb(piste, 1.0, 0.35, 0.1)[:int(duree * FREQUENCE)]
    return boucle(piste, 4.0)
# endregion


def generer() -> list[str]:
    noms = []
    for nom, signal in recettes().items():
        ecrire(os.path.join("jeu", nom) if nom != "clic" else "clic", signal, 0.85 if not nom.startswith("hasard") else 0.7,
               sansFondu=nom in BOUCLES)
        noms.append(nom)
    ecrire("ambiance", musique(), 0.6, sansFondu=True)
    noms.append("ambiance")
    return noms


# Sons joués en boucle : déjà raccordés, pas de fondu (sinon on entendrait un trou à chaque tour)
BOUCLES = {"flamme", "pas", "coeur", "coeur_rapide", "sortie", "poursuite", "lampe_faible", "Fantome", "Monstre vert", "Rodeur",
           "Hurleur", "Araignee", "Mimique", "Fouisseur", "Feu follet", "Rat", "Goule", "Gardien", "Etranger"}


if __name__ == "__main__":
    print(f"{len(generer())} sons générés dans {os.path.normpath(RACINE)}")
