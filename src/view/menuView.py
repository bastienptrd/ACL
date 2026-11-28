import pygame

import config

couleurTexte = (240, 240, 240)
couleurBouton = (240,180,125)
couleurBoutonSurvol = (60, 36, 20)
couleurBoutonClic = (130, 52, 52)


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
            pygame.draw.rect(surface, couleur, rectAff, border_radius=rayon)
            pygame.draw.rect(surface, couleurTexte, rectAff, width=3, border_radius=rayon)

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

        # Boutons du menu principal
        self.__boutonJouer = Bouton("Jouer", (0.5, 0.5), (260, 70), 48, config.bouton_jouer_path, sonClic)
        self.__boutonQuitter = Bouton("Quitter", (0.5, 0.65), (260, 70), 48,
                                      config.bouton_quitter_path, sonClic)
        self.__boutonParametre = Bouton("Paramètres", (0.85, 0.85), (260, 70), 30,
                                        config.bouton_parametre_path, sonClic)

        # Boutons des paramètres
        self.__boutonAudio = Bouton("Audio", (0.5, 0.5), (260, 70), 48,
                                    config.bouton_audio_path, sonClic)
        self.__boutonCommande = Bouton("Commande", (0.5, 0.65), (260, 70), 48,
                                       config.bouton_commande_path, sonClic)
        self.__boutonGameplay = Bouton("Gameplay", (0.5, 0.80), (260, 70), 48,
                                       config.bouton_gameplay_path, sonClic)

        # Bouton de retour dans les sous-menus
        self.__boutonRetour = Bouton(
            None,
            (0.88, 0.92),
            (300, 80),
            36,
            #config.IMG_BOUTON_RETOUR,
            config.bouton_retour_path,
            sonClic
        )
        # Bouton du menu pause
        self.__boutonReprendre = Bouton("Reprendre", (0.5, 0.5), (300, 70), 48, None, sonClic)
        self.__boutonMenuPrincipal = Bouton("Menu principal", (0.5, 0.65), (300, 70), 48, None, sonClic)
        self.__boutonRetour = Bouton(None, (0.88, 0.92), (300, 80), 36, config.bouton_retour_path, sonClic)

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
        y = 0.38
        for action in config.touches:
            self.__boutonsCommande[action] = Bouton(action, (0.5, y), (400, 50), 40, None, sonClic)
            y = y + 0.09

        self.__tousLesBoutons = [
            self.__boutonJouer, self.__boutonQuitter, self.__boutonParametre,
            self.__boutonAudio, self.__boutonCommande, self.__boutonGameplay,
            self.__boutonMenu, self.__boutonRejouer,
            self.__boutonPlus,self.__boutonMoins,
            self.__boutonMusiqueMoins, self.__boutonMusiquePlus,
            self.__boutonVictoire, self.__boutonDefaite,
            self.__boutonSonsMoins, self.__boutonSonsPlus,
            self.__boutonRetour,self.__boutonReprendre, self.__boutonMenuPrincipal,
        ]
        for action in self.__boutonsCommande:
            self.__tousLesBoutons.append(self.__boutonsCommande[action])

    # Accesseurs
    def getBoutonJouer(self):
        return self.__boutonJouer

    def getBoutonQuitter(self):
        return self.__boutonQuitter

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

    def __dessinerTitre(self, texte):
        largeur, hauteur = self.__screen.get_size()
        titre = self.__titreFont.render(texte, True, couleurTexte)
        self.__screen.blit(titre, titre.get_rect(center=(largeur // 2, int(hauteur * 0.25))))

    def dessinerMenu(self,difficulte):
        self.__placerBoutons()
        self.__screen.blit(self.__fond, (0, 0))
        self.__dessinerTitre("JEU PROJET ACL")
        self.__boutonJouer.dessiner(self.__screen)
        self.__boutonQuitter.dessiner(self.__screen)
        self.__boutonParametre.dessiner(self.__screen)
        self.__boutonPlus.dessiner(self.__screen)
        self.__boutonMoins.dessiner(self.__screen)
        self.__dessinerTexte("Difficulté : " + str(difficulte), 0.75, 0.40)

    def dessinerParametres(self):
        self.__placerBoutons()
        self.__screen.blit(self.__fond, (0, 0))
        self.__dessinerTitre("Paramètres du Jeu")
        self.__boutonAudio.dessiner(self.__screen)
        self.__boutonCommande.dessiner(self.__screen)
        #self.__boutonGameplay.dessiner(self.__screen)
        self.__boutonRetour.dessiner(self.__screen)

    def dessinerFinVictoire(self):
        self.__placerBoutons()
        self.__screen.blit(self.__fond, (0, 0))
        self.__dessinerTitre("Bravo, vous avez gagné")
        self.__boutonMenu.dessiner(self.__screen)
        self.__boutonRejouer.dessiner(self.__screen)
        #self.__boutonVictoire.dessiner(self.__screen)


    def dessinerFinDefaite(self):
        self.__placerBoutons()
        self.__screen.blit(self.__fond, (0, 0))
        self.__dessinerTitre("Vous avez perdu")
        self.__boutonMenu.dessiner(self.__screen)
        self.__boutonRejouer.dessiner(self.__screen)
        #self.__boutonDefaite.dessiner(self.__screen)



    def dessinerAudio(self):
        self.__placerBoutons()
        self.__screen.blit(self.__fond, (0, 0))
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
        self.__screen.blit(self.__fond, (0, 0))
        self.__dessinerTitre("Commandes")
        self.__boutonRetour.dessiner(self.__screen)

        for action in self.__boutonsCommande:
            bouton = self.__boutonsCommande[action]
            if action == actionEnAttente:
                bouton.changerTexte(action + " : nouvelle touche ?")
            else:
                nomTouche = pygame.key.name(config.touches[action])
                bouton.changerTexte(action + " : " + nomTouche)
            bouton.dessiner(self.__screen)

    def dessinerPause(self):
        self.__placerBoutons()
        self.__screen.blit(self.__fond, (0, 0))
        self.__dessinerTitre("Pause")
        self.__boutonReprendre.dessiner(self.__screen)
        self.__boutonMenuPrincipal.dessiner(self.__screen)

    def dessinerFin(self):
        self.__screen.fill((255, 0, 0))
        self.__dessinerTitre("FIN")
'''
