import math
import random

import pygame

import config
from view.eclairage import Eclairage, ajouterLueur

couleurTexte = (240, 240, 240)
couleurBouton = (240,180,125)
couleurBoutonSurvol = (60, 36, 20)
couleurBoutonClic = (130, 52, 52)


__plaques: dict = {}


def plaqueBois(taille: tuple[int, int], etat: str = "normal") -> pygame.Surface:
    """Plaque de bois cerclée de fer (même style que les boutons du pack de textures), mise en cache"""
    cle = (taille, etat)
    if cle in __plaques:
        return __plaques[cle]
    echelle = 3
    l, h = max(8, taille[0] // echelle), max(6, taille[1] // echelle)
    bois = {"normal": (118, 82, 52), "survol": (146, 104, 66), "enfonce": (92, 62, 40)}[etat]
    s = pygame.Surface((l, h), pygame.SRCALPHA)
    rayon = max(2, h // 5)
    pygame.draw.rect(s, tuple(int(c * 0.55) for c in bois), (0, 0, l, h), border_radius=rayon)
    pygame.draw.rect(s, bois, (2, 2, l - 4, h - 4), border_radius=rayon)
    aleatoire = random.Random(l * 7 + h)
    for y in range(4, h - 4, 4):
        teinte = tuple(int(c * (0.85 + aleatoire.uniform(-0.05, 0.05))) for c in bois)
        pygame.draw.line(s, teinte, (4, y), (l - 5, y))
    pygame.draw.line(s, tuple(min(255, int(c * 1.3)) for c in bois), (rayon, 3), (l - rayon, 3))
    pygame.draw.rect(s, (60, 58, 64), (0, 0, l, h), 1, border_radius=rayon)
    for x, y in ((4, 4), (l - 5, 4), (4, h - 5), (l - 5, h - 5)):
        pygame.draw.circle(s, (150, 150, 160), (x, y), 1)
    __plaques[cle] = pygame.transform.scale(s, taille)
    return __plaques[cle]


class Bouton:
    def __init__(self, texte, centreRelatif, taille, police, image=None, sonClic=None):
        self.__texte = texte
        self.__taille = taille
        self.__centreRelatif = centreRelatif
        self.__rect = pygame.Rect(0, 0, *taille)
        self.__font = pygame.font.SysFont(None, police)
        self.__enfonce = False
        self.__image = None
        self.__sonClic = sonClic

        if image:
            img = pygame.image.load(image).convert_alpha()
            ratio = min(taille[0] / img.get_width(), taille[1] / img.get_height())
            nouvelleTaille = (int(img.get_width() * ratio), int(img.get_height() * ratio))
            self.__image = pygame.transform.smoothscale(img, nouvelleTaille)

    def changerTexte(self, texte):
        self.__texte = texte

    def placer(self, largeur, hauteur):  # Fonction qui recentre le bouton si on bouge la fenetre
        self.__rect.center = (
            int(largeur * self.__centreRelatif[0]),
            int(hauteur * self.__centreRelatif[1]),
        )

    def gererEvenement(self, event):  # Retourne True si on clique...
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:  # Clic gauche
            if self.__rect.collidepoint(event.pos):
                self.__enfonce = True
                if self.__sonClic:
                    self.__sonClic.play()
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:  # Relachement du clic
            clique = self.__enfonce and self.__rect.collidepoint(event.pos)
            self.__enfonce = False
            return clique
        return False

    def dessiner(self, surface):
        survol = self.__rect.collidepoint(pygame.mouse.get_pos())  # collidepoint → check si on est dans le bouton

        if self.__enfonce:
            couleur = couleurBoutonClic
        elif survol:
            couleur = couleurBoutonSurvol
        else:
            couleur = couleurBouton

        if survol:
            rectAff = self.__rect.move(-4, -4)  # Décale de 4px si on survole
        else:
            rectAff = self.__rect

        rayon = 16

        if not self.__image:
            etat = "enfonce" if self.__enfonce else "survol" if survol else "normal"
            surface.blit(plaqueBois(rectAff.size, etat), rectAff)

        if self.__image:
            surface.blit(self.__image, self.__image.get_rect(center=rectAff.center))
        else:
            label = self.__font.render(self.__texte, True, couleurTexte)
            surface.blit(label, label.get_rect(center=rectAff.center))


class MenuView:
    def __init__(self, screen, sonClic):
        self.__screen = screen
        self.__fondOriginal = pygame.image.load(config.fond_menu_path).convert()
        self.__fond = pygame.transform.scale(self.__fondOriginal, screen.get_size())

        self.__titreFont = pygame.font.SysFont(None, 110)

        # Ambiance des menus : le décor est dans le noir, la souris l'éclaire comme une lampe
        self.__eclairage = Eclairage(echelle=config.echelleLumiereMenu)
        self.__aleatoire = random.Random()
        self.__brumes = [[self.__aleatoire.random(), self.__aleatoire.random(), self.__aleatoire.uniform(0.15, 0.35),
                          self.__aleatoire.uniform(0.01, 0.03)] for _ in range(config.nombreBrumesMenu)]
        self.__titreEteintJusqua = 0.0

        # Boutons du menu principal
        self.__boutonJouer = Bouton("Jouer", (0.5, 0.5), (260, 70), 48, config.bouton_jouer_path, sonClic)
        self.__boutonQuitter = Bouton("Quitter", (0.5, 0.65), (260, 70), 48,
                                      config.bouton_quitter_path, sonClic)
        self.__boutonParametre = Bouton("Paramètres", (0.85, 0.85), (260, 70), 30,
                                        config.bouton_parametre_path, sonClic)
        self.__boutonMultijoueur = Bouton("Multijoueur", (0.5, 0.8), (260, 60), 42, None, sonClic)
        self.__boutonJournal = Bouton("Journal", (0.15, 0.85), (220, 56), 40, None, sonClic)

        # Boutons des paramètres
        self.__boutonAudio = Bouton("Audio", (0.5, 0.5), (260, 70), 48,
                                    config.bouton_audio_path, sonClic)
        self.__boutonCommande = Bouton("Commande", (0.5, 0.65), (260, 70), 48,
                                       config.bouton_commande_path, sonClic)
        self.__boutonGameplay = Bouton("Gameplay", (0.5, 0.80), (260, 70), 48,
                                       config.bouton_gameplay_path, sonClic)

        # Bouton de retour dans les sous-menus
        self.__boutonRetour = Bouton(None, (0.88, 0.92), (300, 80), 36, config.bouton_retour_path, sonClic)

        # Boutons du menu pause
        self.__boutonReprendre = Bouton("Reprendre", (0.5, 0.5), (300, 70), 48, None, sonClic)
        self.__boutonMenuPrincipal = Bouton("Menu principal", (0.5, 0.65), (300, 70), 48, None, sonClic)

        #Boutons pour le menu de fin

        self.__boutonRejouer = Bouton("Menu", (0.5, 0.5), (260, 70), 48,
                                    config.bouton_rejouer_path, sonClic)

        self.__boutonMenu = Bouton("Rejouer", (0.5, 0.65), (260, 70), 48,
                                    config.bouton_menu_path, sonClic)

        #Boutons pour la difficulté

        self.__boutonPlus = Bouton("Plus", (0.8, 0.5), (50, 50), 48,
                                    config.bouton_plus_path, sonClic)

        self.__boutonMoins = Bouton("Moins", (0.7, 0.5), (50, 50), 48,
                                    config.bouton_moins_path, sonClic)
        #Boutons de victoire et de defaite


        self.__boutonVictoire = Bouton("Victoire", (0.5, 0.2), (600, 250), 48,
                                    config.bouton_victoire_path, sonClic)

        self.__boutonDefaite = Bouton("Defaite", (0.3, 0.5), (1000, 500), 48,
                                    config.bouton_defaite_path, sonClic)

        # Boutons de l'écran Audio (un "-" et un "+" pour chaque volume)
        self.__boutonMusiqueMoins = Bouton("-", (0.3, 0.5), (70, 70), 60, config.bouton_moins_path, sonClic)
        self.__boutonMusiquePlus = Bouton("+", (0.7, 0.5), (70, 70), 60, config.bouton_plus_path, sonClic)
        self.__boutonSonsMoins = Bouton("-", (0.3, 0.7), (70, 70), 60, config.bouton_moins_path, sonClic)
        self.__boutonSonsPlus = Bouton("+", (0.7, 0.7), (70, 70), 60, config.bouton_plus_path, sonClic)

        self.__boutonsCommande = {}
        # Une colonne par groupe de touches (déplacement et actions, puis lampe)
        nombreColonnes = -(-len(config.touches) // config.nombreTouchesParColonne)
        for i, action in enumerate(config.touches):
            colonne, ligne = divmod(i, config.nombreTouchesParColonne)
            ecart = min(0.4, 0.92 / nombreColonnes)  # écart entre colonnes (en part de la largeur)
            x = 0.5 + (colonne - (nombreColonnes - 1) / 2) * ecart
            y = 0.36 + ligne * 0.09
            largeur = int(config.screenSize[0] * ecart * 0.92)
            self.__boutonsCommande[action] = Bouton(action, (x, y), (largeur, 50), 36 if nombreColonnes <= 2 else 30, None, sonClic)

        self.__tousLesBoutons = [
            self.__boutonJouer, self.__boutonQuitter, self.__boutonParametre, self.__boutonMultijoueur, self.__boutonJournal,
            self.__boutonAudio, self.__boutonCommande, self.__boutonGameplay,
            self.__boutonMenu, self.__boutonRejouer,
            self.__boutonPlus,self.__boutonMoins,
            self.__boutonMusiqueMoins, self.__boutonMusiquePlus,
            self.__boutonVictoire, self.__boutonDefaite,
            self.__boutonSonsMoins, self.__boutonSonsPlus,
            self.__boutonRetour, self.__boutonReprendre, self.__boutonMenuPrincipal,
        ]
        for action in self.__boutonsCommande:
            self.__tousLesBoutons.append(self.__boutonsCommande[action])

    # Accesseurs
    def getBoutonJouer(self):
        return self.__boutonJouer

    def getBoutonJournal(self):
        return self.__boutonJournal

    def getBoutonQuitter(self):
        return self.__boutonQuitter

    def getBoutonMultijoueur(self):
        return self.__boutonMultijoueur

    def getBoutonParametre(self):
        return self.__boutonParametre

    def getBoutonAudio(self):
        return self.__boutonAudio

    def getBoutonCommande(self):
        return self.__boutonCommande

    def getBoutonReprendre(self):
        return self.__boutonReprendre

    def getBoutonMenuPrincipal(self):
        return self.__boutonMenuPrincipal

    def getBoutonGameplay(self):
        return self.__boutonGameplay

    def getBoutonRetour(self):
        """Retourne le bouton de navigation."""
        return self.__boutonRetour

    def getBoutonMenu(self):
        return self.__boutonMenu

    def getBoutonRejouer(self):
        return self.__boutonRejouer

    def getBoutonPlus(self):
        return self.__boutonPlus

    def getBoutonMoins(self):
        return self.__boutonMoins

    def getBoutonMusiqueMoins(self):
        return self.__boutonMusiqueMoins

    def getBoutonMusiquePlus(self):
        return self.__boutonMusiquePlus

    def getBoutonSonsMoins(self):
        return self.__boutonSonsMoins


    def getBoutonSonsPlus(self):
        return self.__boutonSonsPlus


    def getBoutonsCommande(self):
        return self.__boutonsCommande

    def redimensionner(self, largeur, hauteur):
        self.__fond = pygame.transform.scale(self.__fondOriginal, (largeur, hauteur))

    def changerScreen(self, screen):
        """
        Met à jour la surface d'affichage du menu.
        """
        self.__screen = screen
        largeur, hauteur = screen.get_size()
        self.redimensionner(largeur, hauteur)

    def __placerBoutons(self):
        largeur, hauteur = self.__screen.get_size()
        for b in self.__tousLesBoutons:
            b.placer(largeur, hauteur)

    def __dessinerTexte(self, texte, xRelatif, yRelatif):
        police = pygame.font.SysFont(None, 50)
        largeur, hauteur = self.__screen.get_size()
        image = police.render(texte, True, couleurTexte)
        x = int(largeur * xRelatif)
        y = int(hauteur * yRelatif)
        self.__screen.blit(image, image.get_rect(center=(x, y)))

    def __dessinerFond(self):
        """Décor plongé dans le noir, éclairé par la souris, avec une brume qui dérive"""
        temps = pygame.time.get_ticks() / 1000
        self.__screen.blit(self.__fond, (0, 0))
        largeur, hauteur = self.__screen.get_size()
        self.__eclairage.commencer((largeur, hauteur), config.couleurAmbianteMenu)
        souris = pygame.mouse.get_pos() if pygame.mouse.get_focused() else (largeur // 2, hauteur // 2)
        vacillement = 0.85 + 0.1 * math.sin(temps * 13) * math.sin(temps * 5.1)
        self.__eclairage.ajouterRadiale(souris, hauteur * 0.55, config.couleurLampe, vacillement)
        # La lune derrière les arbres
        self.__eclairage.ajouterRadiale((largeur * 0.5, hauteur * 0.32), hauteur * 0.5, (70, 80, 120), 0.8)
        self.__eclairage.appliquer(self.__screen)

        for brume in self.__brumes:
            x = ((brume[0] + temps * brume[3]) % 1.4 - 0.2) * largeur
            y = (brume[1] * 0.6 + 0.4) * hauteur + math.sin(temps * 0.3 + brume[1] * 9) * hauteur * 0.03
            ajouterLueur(self.__screen, (x, y), brume[2] * hauteur, (60, 65, 75), 0.35)

    def __dessinerTitre(self, texte):
        largeur, hauteur = self.__screen.get_size()
        temps = pygame.time.get_ticks() / 1000
        # Le titre grésille comme un néon fatigué : il s'éteint parfois une fraction de seconde
        if temps > self.__titreEteintJusqua and self.__aleatoire.random() < 0.012:
            self.__titreEteintJusqua = temps + self.__aleatoire.uniform(0.04, 0.18)
        eteint = temps < self.__titreEteintJusqua
        centre = (largeur // 2, int(hauteur * 0.25))
        lueur = self.__titreFont.render(texte, True, (150, 20, 20) if not eteint else (40, 8, 8))
        for dx, dy in ((-3, 0), (3, 0), (0, -3), (0, 3)):
            self.__screen.blit(lueur, lueur.get_rect(center=(centre[0] + dx, centre[1] + dy)))
        titre = self.__titreFont.render(texte, True, couleurTexte if not eteint else (90, 90, 90))
        self.__screen.blit(titre, titre.get_rect(center=(largeur // 2, int(hauteur * 0.25))))

    # region Outils pour les autres écrans (salon multijoueur)
    def recupScreen(self):
        return self.__screen

    def dessinerFondEtTitre(self, titre):
        self.__dessinerFond()
        self.__dessinerTitre(titre)

    def dessinerTexte(self, texte, xRelatif, yRelatif, taille=40, couleur=couleurTexte):
        police = pygame.font.SysFont(None, taille)
        largeur, hauteur = self.__screen.get_size()
        image = police.render(texte, True, couleur)
        self.__screen.blit(image, image.get_rect(center=(int(largeur * xRelatif), int(hauteur * yRelatif))))
    # endregion

    def dessinerMenu(self,difficulte):
        self.__placerBoutons()
        self.__dessinerFond()
        self.__dessinerTitre("JEU PROJET ACL")
        self.__boutonJouer.dessiner(self.__screen)
        self.__boutonQuitter.dessiner(self.__screen)
        self.__boutonParametre.dessiner(self.__screen)
        self.__boutonMultijoueur.dessiner(self.__screen)
        self.__boutonJournal.dessiner(self.__screen)
        self.__boutonPlus.dessiner(self.__screen)
        self.__boutonMoins.dessiner(self.__screen)
        self.__dessinerTexte(config.nomsDifficulte[difficulte], 0.75, 0.40)

    def dessinerParametres(self):
        self.__placerBoutons()
        self.__dessinerFond()
        self.__dessinerTitre("Paramètres du Jeu")
        self.__boutonAudio.dessiner(self.__screen)
        self.__boutonCommande.dessiner(self.__screen)
        #self.__boutonGameplay.dessiner(self.__screen)
        self.__boutonRetour.dessiner(self.__screen)

    def __dessinerLignes(self, lignes, yRelatif):
        """Petites lignes de texte centrées (statistiques de fin de partie)"""
        police = pygame.font.SysFont(None, 34)
        largeur, hauteur = self.__screen.get_size()
        y = int(hauteur * yRelatif)
        for ligne in lignes:
            image = police.render(ligne, True, couleurTexte)
            self.__screen.blit(image, image.get_rect(center=(largeur // 2, y)))
            y += image.get_height() + 4

    def dessinerFinVictoire(self, lignes=()):
        self.__placerBoutons()
        self.__dessinerFond()
        self.__dessinerTitre("Bravo, vous avez gagné")
        self.__dessinerLignes(lignes, 0.34)
        self.__boutonMenu.dessiner(self.__screen)
        self.__boutonRejouer.dessiner(self.__screen)
        #self.__boutonVictoire.dessiner(self.__screen)


    def dessinerFinDefaite(self, lignes=()):
        self.__placerBoutons()
        self.__dessinerFond()
        self.__dessinerTitre("Vous avez perdu")
        self.__dessinerLignes(lignes, 0.34)
        self.__boutonMenu.dessiner(self.__screen)
        self.__boutonRejouer.dessiner(self.__screen)
        #self.__boutonDefaite.dessiner(self.__screen)



    def dessinerAudio(self):
        self.__placerBoutons()
        self.__dessinerFond()
        self.__dessinerTitre("Audio")
        self.__boutonRetour.dessiner(self.__screen)

        # On transforme le volume (entre 0 et 1) en pourcentage
        pourcentageMusique = round(config.volumeFond * 100)
        pourcentageSons = round(config.volumeClic * 100)

        self.__dessinerTexte("Musique : " + str(pourcentageMusique) + " %", 0.5, 0.5)
        self.__dessinerTexte("Sons : " + str(pourcentageSons) + " %", 0.5, 0.7)

        self.__boutonMusiqueMoins.dessiner(self.__screen)
        self.__boutonMusiquePlus.dessiner(self.__screen)
        self.__boutonSonsMoins.dessiner(self.__screen)
        self.__boutonSonsPlus.dessiner(self.__screen)

    def dessinerCommande(self, actionEnAttente):
        self.__placerBoutons()
        self.__dessinerFond()
        self.__dessinerTitre("Commandes")
        self.__boutonRetour.dessiner(self.__screen)

        for action in self.__boutonsCommande:
            bouton = self.__boutonsCommande[action]
            if action == actionEnAttente:
                bouton.changerTexte(config.nomsActions.get(action, action) + " : appuyez...")
            else:
                nomTouche = pygame.key.name(config.touches[action])
                bouton.changerTexte(config.nomsActions.get(action, action) + " : " + nomTouche)
            bouton.dessiner(self.__screen)

    def dessinerPause(self, avecFond=True):
        """
        :param avecFond: False pour dessiner par-dessus la partie figée (assombrie)
        """
        self.__placerBoutons()
        if avecFond:
            self.__dessinerFond()
        else:
            voile = pygame.Surface(self.__screen.get_size(), pygame.SRCALPHA)
            voile.fill((0, 0, 0, config.opaciteVoilePause))
            self.__screen.blit(voile, (0, 0))
        self.__dessinerTitre("Pause")
        self.__boutonReprendre.dessiner(self.__screen)
        self.__boutonMenuPrincipal.dessiner(self.__screen)

