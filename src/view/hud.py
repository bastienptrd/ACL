"""
Interface en jeu (style « Lanterne ») : panneaux sombres cerclés de bronze.
- En bas à gauche : vie, endurance et pile de la lampe.
- En bas au centre : la barre d'actions (flash, fusées, leurres, roulade, pouvoir, clé) avec leurs recharges.
- En bas à droite : l'arme en main, sa rareté, ses munitions et le rechargement.
- En haut à gauche : le lieu et l'objectif.
"""
import math

import pygame

import config
import sprites

BRONZE, BRONZE_CLAIR, FOND, TEXTE, TEXTE_DOUX = (150, 112, 62), (214, 170, 100), (14, 12, 16, 200), (240, 228, 205), (170, 160, 145)
COULEUR_VIE, COULEUR_VIE_BASSE, COULEUR_ENDURANCE, COULEUR_PILE = (196, 48, 52), (255, 70, 60), (120, 200, 110), (250, 214, 110)


class Hud:
    def __init__(self) -> None:
        self.__polices: dict = {}
        self.__panneaux: dict = {}
        self.__vieAffichee = None  # la vie perdue s'efface doucement (traînée claire)
        self.__echelle = 1.0

    # region Outils
    def __police(self, taille: int, gras: bool = True) -> pygame.font.Font:
        taille = max(10, int(taille * self.__echelle))
        cle = (taille, gras)
        if cle not in self.__polices:
            self.__polices[cle] = pygame.font.SysFont("dejavusans,arial", taille, bold=gras)
        return self.__polices[cle]

    def __panneau(self, taille: tuple[int, int]) -> pygame.Surface:
        """Panneau translucide, bordure bronze à double filet, coins coupés"""
        if taille not in self.__panneaux:
            l, h = taille
            s = pygame.Surface(taille, pygame.SRCALPHA)
            coin = max(4, min(l, h) // 7)
            forme = [(coin, 0), (l - coin, 0), (l, coin), (l, h - coin), (l - coin, h), (coin, h), (0, h - coin), (0, coin)]
            pygame.draw.polygon(s, FOND, forme)
            pygame.draw.polygon(s, BRONZE, forme, 2)
            interieur = [(x + (3 if x < l / 2 else -3), y + (3 if y < h / 2 else -3)) for x, y in forme]
            pygame.draw.polygon(s, (*BRONZE, 90), interieur, 1)
            self.__panneaux[taille] = s
        return self.__panneaux[taille]

    def __texte(self, ecran, texte, taille, couleur, **position) -> pygame.Rect:
        image = self.__police(taille).render(texte, True, couleur)
        ombre = self.__police(taille).render(texte, True, (0, 0, 0))
        rect = image.get_rect(**position)
        ecran.blit(ombre, rect.move(1, 1))
        ecran.blit(image, rect)
        return rect

    def __jauge(self, ecran, rect: pygame.Rect, part: float, couleur, traine: float = None, graduations: int = 0) -> None:
        """Jauge horizontale : fond creusé, remplissage avec reflet, traînée des dégâts récents, graduations"""
        pygame.draw.rect(ecran, (8, 6, 8), rect)
        if traine is not None and traine > part:
            pygame.draw.rect(ecran, (255, 230, 200), (rect.x, rect.y, int(rect.w * traine), rect.h))
        rempli = pygame.Rect(rect.x, rect.y, int(rect.w * max(0.0, min(1.0, part))), rect.h)
        pygame.draw.rect(ecran, couleur, rempli)
        if rempli.w > 2:
            pygame.draw.rect(ecran, tuple(min(255, int(c * 1.35)) for c in couleur), (rempli.x, rempli.y, rempli.w, max(1, rect.h // 3)))
        for k in range(1, graduations):
            x = rect.x + rect.w * k // graduations
            pygame.draw.line(ecran, (8, 6, 8), (x, rect.y), (x, rect.bottom - 1))
        pygame.draw.rect(ecran, BRONZE, rect.inflate(2, 2), 1)
    # endregion

    def dessiner(self, ecran: pygame.Surface, joueur, etat: dict, dt: float = 1 / 60) -> None:
        largeur, hauteur = ecran.get_size()
        self.__echelle = max(0.7, min(1.6, hauteur / 720))
        self.__etat(ecran, joueur, largeur, hauteur, dt)
        self.__actions(ecran, joueur, largeur, hauteur)
        self.__arme(ecran, joueur, largeur, hauteur)
        self.__objectif(ecran, joueur, etat)

    def __etat(self, ecran, joueur, largeur, hauteur, dt) -> None:
        """Vie (avec traînée), endurance et pile de la lampe"""
        e = self.__echelle
        panneau = pygame.Rect(0, 0, int(300 * e), int(92 * e))
        panneau.bottomleft = (int(16 * e), hauteur - int(16 * e))
        ecran.blit(self.__panneau(panneau.size), panneau)
        vie = max(0.0, joueur.health / joueur.healthMax)
        if self.__vieAffichee is None or self.__vieAffichee < vie:
            self.__vieAffichee = vie
        else:
            self.__vieAffichee = max(vie, self.__vieAffichee - dt * 0.35)
        x, y = panneau.x + int(14 * e), panneau.y + int(12 * e)
        largeurJauge = panneau.w - int(28 * e)
        couleur = COULEUR_VIE
        if vie < 0.3:
            pulsation = 0.5 + 0.5 * math.sin(pygame.time.get_ticks() / 140)
            couleur = tuple(int(a + (b - a) * pulsation) for a, b in zip(COULEUR_VIE, COULEUR_VIE_BASSE))
        self.__texte(ecran, "VIE", 13, TEXTE_DOUX, topleft=(x, y))
        self.__texte(ecran, f"{max(0, int(joueur.health))} / {joueur.healthMax}", 13, TEXTE, topright=(x + largeurJauge, y))
        y += int(17 * e)
        self.__jauge(ecran, pygame.Rect(x, y, largeurJauge, int(16 * e)), vie, couleur, self.__vieAffichee, graduations=10)
        y += int(26 * e)
        demi = (largeurJauge - int(10 * e)) // 2
        endurance = joueur.endurance / max(1.0, joueur.enduranceMax)
        self.__texte(ecran, "SOUFFLE", 11, TEXTE_DOUX, topleft=(x, y))
        self.__texte(ecran, "PILE", 11, TEXTE_DOUX, topleft=(x + demi + int(10 * e), y))
        y += int(15 * e)
        self.__jauge(ecran, pygame.Rect(x, y, demi, int(8 * e)), endurance, (200, 90, 70) if joueur.estEssouffle() else COULEUR_ENDURANCE)
        self.__jauge(ecran, pygame.Rect(x + demi + int(10 * e), y, demi, int(8 * e)), joueur.opacite / config.opaciteMax, COULEUR_PILE)

    def __actions(self, ecran, joueur, largeur, hauteur) -> None:
        """Barre d'actions : une case par capacité, avec sa touche, son compteur et sa recharge qui se remplit"""
        e = self.__echelle
        infos = config.classes[joueur.classe]
        cases = [
            ("Flash", "F", (235, 235, 255), 1 - joueur.rechargeFlash / config.rechargeFlash, None, joueur.peutFlasher()),
            ("Fusee", "G", (255, 100, 70), 1.0, joueur.fusees, joueur.fusees > 0),
            ("Leurre", "C", (235, 190, 90), 1.0, joueur.leurres, joueur.leurres > 0),
            ("Roulade", "R", (160, 210, 255), 1 - joueur.rechargeRoulade / (config.dureeRoulade + config.rechargeRoulade),
             None, joueur.peutRouler()),
            ("Pouvoir", infos["nom"].split()[-1][:1], infos["couleur"],
             1 - joueur.rechargePouvoir / infos["recharge"] if infos["recharge"] else 1.0, None, joueur.peutUtiliserPouvoir()),
            ("Ultime", "U", infos["couleur"], joueur.ultime / 100 if joueur.tempsUltime <= 0 else 1.0, None, joueur.peutUltime()),
        ]
        taille = int(52 * e)
        ecart = int(8 * e)
        total = len(cases) * taille + (len(cases) - 1) * ecart + taille // 2 + ecart * 2
        panneau = pygame.Rect(0, 0, total + int(20 * e), taille + int(36 * e))
        panneau.midbottom = (largeur // 2, hauteur - int(16 * e))
        ecran.blit(self.__panneau(panneau.size), panneau)
        x, y = panneau.x + int(10 * e), panneau.y + int(10 * e)
        for action, lettre, couleur, progression, compte, disponible in cases:
            rect = pygame.Rect(x, y, taille, taille)
            self.__case(ecran, rect, action, lettre, couleur, progression, compte, disponible,
                        actif=(action == "Pouvoir" and joueur.tempsPouvoir > 0) or (action == "Ultime" and joueur.tempsUltime > 0))
            x += taille + ecart
        # La clé, à part
        cle = pygame.Rect(x + ecart, y + taille // 4, taille // 2, taille // 2)
        couleur = config.couleurCle if joueur.aCle else (70, 64, 58)
        pygame.draw.circle(ecran, couleur, (cle.x + cle.w * 0.3, cle.centery), cle.w * 0.28, max(2, int(3 * e)))
        pygame.draw.line(ecran, couleur, (cle.x + cle.w * 0.55, cle.centery), (cle.right, cle.centery), max(2, int(3 * e)))
        pygame.draw.line(ecran, couleur, (cle.right - cle.w * 0.15, cle.centery), (cle.right - cle.w * 0.15, cle.centery + cle.h * 0.3), 2)
        self.__texte(ecran, infos["nom"], 13, infos["couleur"], midbottom=(panneau.centerx, panneau.y - int(4 * e)))

    def __case(self, ecran, rect, action, lettre, couleur, progression, compte, disponible, actif=False) -> None:
        e = self.__echelle
        pygame.draw.rect(ecran, (26, 22, 26), rect, border_radius=int(6 * e))
        icone = rect.inflate(-int(18 * e), -int(18 * e))
        teinte = couleur if disponible else tuple(int(c * 0.35) for c in couleur)
        # Pictogrammes simples, lisibles en un coup d'œil
        cx, cy, r = icone.centerx, icone.centery, icone.w // 2
        if action == "Flash":
            pygame.draw.polygon(ecran, teinte, [(cx, cy - r), (cx + r * 0.3, cy - r * 0.3), (cx + r, cy), (cx + r * 0.3, cy + r * 0.3),
                                                (cx, cy + r), (cx - r * 0.3, cy + r * 0.3), (cx - r, cy), (cx - r * 0.3, cy - r * 0.3)])
        elif action == "Fusee":
            pygame.draw.rect(ecran, teinte, (cx - r * 0.25, cy - r * 0.6, r * 0.5, r * 1.4), border_radius=2)
            pygame.draw.polygon(ecran, (255, 200, 90) if disponible else teinte, [(cx - r * 0.25, cy - r * 0.6), (cx, cy - r), (cx + r * 0.25, cy - r * 0.6)])
        elif action == "Leurre":
            pygame.draw.rect(ecran, teinte, (cx - r * 0.7, cy - r * 0.4, r * 1.4, r), border_radius=3)
            pygame.draw.circle(ecran, (30, 24, 20), (cx, cy + r * 0.1), r * 0.25)
        elif action == "Roulade":
            pygame.draw.arc(ecran, teinte, icone, 0.3, math.pi * 1.7, max(2, int(4 * e)))
            pygame.draw.polygon(ecran, teinte, [(cx + r, cy - r * 0.1), (cx + r * 0.55, cy - r * 0.55), (cx + r * 1.1, cy - r * 0.7)])
        elif action == "Ultime":
            # Étoile qui brille quand la jauge est pleine
            brillance = 0.5 + 0.5 * math.sin(pygame.time.get_ticks() / 150) if disponible else 0
            rayons = [(cx + math.cos(k * math.pi / 5 - math.pi / 2) * (r if k % 2 == 0 else r * 0.45),
                       cy + math.sin(k * math.pi / 5 - math.pi / 2) * (r if k % 2 == 0 else r * 0.45)) for k in range(10)]
            if disponible or actif:
                pygame.draw.circle(ecran, tuple(int(c * (0.3 + 0.3 * brillance)) for c in couleur), (cx, cy), r + int(5 * e))
            pygame.draw.polygon(ecran, teinte, rayons)
        else:
            if actif:
                pygame.draw.circle(ecran, couleur, (cx, cy), r + int(6 * e), max(2, int(3 * e)))
            pygame.draw.circle(ecran, teinte, (cx, cy), r)
            self.__texte(ecran, lettre, 18, (20, 16, 18), center=(cx, cy))
        if progression < 1.0:
            # Voile de recharge qui descend
            voile = pygame.Surface((rect.w, int(rect.h * (1 - max(0.0, progression)))), pygame.SRCALPHA)
            voile.fill((0, 0, 0, 160))
            ecran.blit(voile, (rect.x, rect.bottom - voile.get_height()))
        pygame.draw.rect(ecran, BRONZE_CLAIR if disponible else BRONZE, rect, 2, border_radius=int(6 * e))
        touche = pygame.key.name(config.touches[action]).upper()
        touche = {"SPACE": "ESP"}.get(touche, touche[:3])
        etiquette = self.__police(10).render(touche, True, TEXTE)
        fond = pygame.Rect(0, 0, etiquette.get_width() + 6, etiquette.get_height() + 2)
        fond.midtop = (rect.centerx, rect.bottom - fond.h // 2)
        pygame.draw.rect(ecran, (40, 32, 26), fond, border_radius=3)
        pygame.draw.rect(ecran, BRONZE, fond, 1, border_radius=3)
        ecran.blit(etiquette, etiquette.get_rect(center=fond.center))
        if compte is not None:
            self.__texte(ecran, str(compte), 14, TEXTE, bottomright=(rect.right - 3, rect.bottom - 2))

    def __arme(self, ecran, joueur, largeur, hauteur) -> None:
        """L'arme en main : image, nom de la couleur de sa rareté, munitions et rechargement"""
        e = self.__echelle
        arme = joueur.arme()
        panneau = pygame.Rect(0, 0, int(300 * e), int(92 * e))
        panneau.bottomright = (largeur - int(16 * e), hauteur - int(16 * e))
        ecran.blit(self.__panneau(panneau.size), panneau)
        rarete = arme.get("rarete", 0)
        couleurRarete = config.couleursRaretes[rarete]
        image = sprites.imageArme(joueur.armeActuelle) if not arme.get("corpsACorps") else None
        zone = pygame.Rect(panneau.x + int(10 * e), panneau.y + int(10 * e), int(72 * e), int(72 * e))
        pygame.draw.rect(ecran, (24, 20, 24), zone, border_radius=int(6 * e))
        pygame.draw.rect(ecran, couleurRarete, zone, 2, border_radius=int(6 * e))
        if image is not None:
            image = pygame.transform.scale(image, (zone.w - 8, zone.h - 8))
            ecran.blit(image, image.get_rect(center=zone.center))
        else:
            pygame.draw.circle(ecran, arme["couleur"], zone.center, zone.w // 4)
            pygame.draw.circle(ecran, (30, 24, 20), zone.center, zone.w // 4, 3)
        x = zone.right + int(12 * e)
        self.__texte(ecran, arme["nom"], 15, couleurRarete, topleft=(x, panneau.y + int(10 * e)))
        self.__texte(ecran, config.nomsRaretes[rarete].upper(), 10, TEXTE_DOUX, topleft=(x, panneau.y + int(30 * e)))
        if arme["capacite"] > 0:
            charge = self.__texte(ecran, str(joueur.munition_barillet), 28, TEXTE if joueur.munition_barillet else COULEUR_VIE_BASSE,
                                  bottomleft=(x, panneau.bottom - int(8 * e)))
            self.__texte(ecran, f"/ {joueur.munition_total}", 15, TEXTE_DOUX, bottomleft=(charge.right + 6, panneau.bottom - int(12 * e)))
            # Petits pions : une balle par coup chargé (jusqu'à 12 visibles)
            visibles = min(arme["capacite"], 12)
            for k in range(visibles):
                plein = k < round(joueur.munition_barillet * visibles / arme["capacite"])
                pion = pygame.Rect(panneau.right - int(14 * e) - (visibles - k) * int(9 * e), panneau.y + int(48 * e), int(6 * e), int(14 * e))
                pygame.draw.rect(ecran, arme["couleur"] if plein else (40, 36, 34), pion, border_radius=2)
        else:
            self.__texte(ecran, "Corps à corps", 15, TEXTE, bottomleft=(x, panneau.bottom - int(12 * e)))
        if joueur.enRecharge():
            barre = pygame.Rect(x, panneau.bottom - int(6 * e), panneau.right - x - int(12 * e), int(4 * e))
            self.__jauge(ecran, barre, joueur.progressionRecharge(), BRONZE_CLAIR)
            self.__texte(ecran, "RECHARGE...", 10, BRONZE_CLAIR, bottomright=(panneau.right - int(12 * e), barre.y - 2))

    def __objectif(self, ecran, joueur, etat) -> None:
        """En haut à gauche : où l'on est et ce qu'il faut faire"""
        if etat.get("pvp"):
            return  # le tableau des scores suffit
        e = self.__echelle
        lieu = etat.get("titreCarte", "")
        if etat.get("boss") is not None:
            objectif = "Arrachez la clé au Gardien"
        elif joueur.aCle:
            objectif = "Rejoignez la sortie"
        else:
            objectif = "Trouvez la clé"
        police = self.__police(14)
        largeur = max(police.size(lieu.upper())[0], police.size(objectif)[0] + int(18 * e)) + int(28 * e)
        panneau = pygame.Rect(int(16 * e), int(14 * e), largeur, int(54 * e))
        ecran.blit(self.__panneau(panneau.size), panneau)
        self.__texte(ecran, lieu.upper(), 12, BRONZE_CLAIR, topleft=(panneau.x + int(14 * e), panneau.y + int(8 * e)))
        y = panneau.y + int(30 * e)
        pygame.draw.polygon(ecran, TEXTE, [(panneau.x + int(14 * e), y), (panneau.x + int(22 * e), y + int(6 * e)), (panneau.x + int(14 * e), y + int(12 * e))])
        self.__texte(ecran, objectif, 14, TEXTE, topleft=(panneau.x + int(28 * e), y - int(2 * e)))
