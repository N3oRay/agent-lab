"""Combat au tour par tour : repérer l'ennemi, viser, frapper, passer son tour."""
import argparse
import math
import time

import numpy as np
from PIL import Image

from . import controle, progression, sauvegarde
from .perception import mode, normaliser, percevoir

PERSONNAGE = (320, 190)
REPOS = (590, 350)  # la souris attend là pour ne masquer aucun ennemi
# Boutons de l'interface (640x480). Les clics remplacent Espace et Entrée.
ARME = (353, 427)  # passe en mode attaque et réaffiche les contours
FIN_TOUR = (610, 433)
FIN_COMBAT = (610, 455)
COUT_ATTAQUE = 3  # coup de couteau (« AP 3 » sous l'arme)
PV_MINIMUM = 10
TOURS_IDENTIQUES_MAXIMUM = 3
DIODES = (318, 327, 336, 346, 355, 364, 373, 382, 391, 400)

# Viseur rouge (mode attaque), relevé en jeu.
VISEUR = (
    "........#..#.....",
    "........#..##....",
    "......########...",
    "....#.......###..",
    "...#..........##.",
    ".............#.##",
    "..............###",
    ".#............#..",
    ".#......#.....##.",
    "##......#.....###",
    ".#............#..",
    ".#...............",
    ".............#...",
    "...#.........#...",
    ".....#.....##....",
    ".......###.......",
    ".....#.##........",
    "........#........",
)


def _rouge(image) -> np.ndarray:
    a = np.asarray(image.convert("RGB")).astype(int)
    return (a[..., 0] > 140) & (a[..., 1] < 50) & (a[..., 2] < 50)


def viseur_vu(image, x: int, y: int, marge: int = 4, seuil: float = 0.75) -> bool:
    """Le viseur est-il centré en (x, y), à `marge` pixels près ?"""
    forme = np.array([[c == "#" for c in ligne] for ligne in VISEUR])
    h, l = forme.shape
    rouge = _rouge(image)
    for dy in range(-marge, marge + 1):
        for dx in range(-marge, marge + 1):
            g, t = x - l // 2 + dx, y - h // 2 + dy
            if g < 0 or t < 0 or g + l > 640 or t + h > 480:
                continue
            zone = rouge[t:t + h, g:g + l]
            commun = (zone & forme).sum()
            # Couvre la forme sans être un aplat ni l'hexagone qui la déborde.
            if commun / forme.sum() >= seuil and commun / max(zone.sum(), 1) >= 0.8:
                return True
    return False


def voyants(image) -> tuple[bool, int]:
    """(c'est notre tour, points d'action restants) d'après les diodes."""
    a = np.asarray(image.convert("RGB")).astype(int)
    rouges = verts = 0
    for x in DIODES:
        r, g, b = a[393:399, x - 1:x + 2].reshape(-1, 3).max(axis=0)
        rouges += int(r > 180 and g < 130)
        verts += int(g > 180 and r < 130)  # les diodes dépensées sont ternes
    return rouges < 5, verts


def ennemis(image) -> list[tuple[int, int]]:
    """Créatures entourées de rouge, les plus proches d'abord.

    Le contour a des rouges très variés ; le sang et les cadavres sont un aplat.
    """
    a = np.asarray(image.convert("RGB")).astype(int)[:378, :640]
    r, v, b = a[..., 0], a[..., 1], a[..., 2]
    rouge = (r > 50) & (r < 150) & (v < r * 0.4) & (b < r * 0.4)
    reste = set(zip(*(c.tolist() for c in np.nonzero(rouge))))
    trouves = []
    while reste:
        pile, forme = [reste.pop()], []
        while pile:
            y, x = pile.pop()
            forme.append((y, x))
            for dy in (-2, -1, 0, 1, 2):
                for dx in (-2, -1, 0, 1, 2):
                    voisin = (y + dy, x + dx)
                    if voisin in reste:
                        reste.remove(voisin)
                        pile.append(voisin)
        ys, xs = [p[0] for p in forme], [p[1] for p in forme]
        h, l = max(ys) - min(ys) + 1, max(xs) - min(xs) + 1
        if not (12 <= l <= 55 and 8 <= h <= 40 and len(forme) >= 30
                and len(forme) <= 0.5 * h * l):  # un anneau, pas un aplat
            continue
        if np.std([r[p] for p in forme]) < 12:
            continue
        x, y = (min(xs) + max(xs)) // 2, (min(ys) + max(ys)) // 2
        if math.dist((x, y), REPOS) > 25:  # le viseur au repos n'est pas un ennemi
            trouves.append((x, y))
    return sorted(trouves, key=lambda c: math.dist(c, PERSONNAGE))


def meme_situation(avant, apres, tolerance: int = 5) -> bool:
    """(cibles, points d'action, PV) inchangés, au tremblement des contours près."""
    if avant is None or avant[1:] != apres[1:] or len(avant[0]) != len(apres[0]):
        return False
    return all(math.dist(a, b) <= tolerance
               for a, b in zip(sorted(avant[0]), sorted(apres[0])))


def combattre(titre: str = "FALLOUT", tours: int = 30) -> bool:
    """Vrai quand le combat est terminé ; faux s'il faut qu'un humain reprenne."""
    ident, _ = controle.trouver_fenetre(titre)
    controle.activer(ident)

    def verifier():
        if controle.xdotool("getactivewindow") != ident:
            raise SystemExit("Le jeu n'est plus au premier plan : arrêt.")

    def capture():
        verifier()
        _, zone = controle.trouver_fenetre(titre)
        return controle.capturer(zone, "combat")

    def voir():
        return normaliser(Image.open(capture()))

    def touche(nom):
        verifier()
        sauvegarde.appuyer(nom)
        time.sleep(1)

    def cliquer():
        verifier()
        controle.xdotool("mousedown", "1")
        time.sleep(0.1)
        controle.xdotool("mouseup", "1")

    def placer_souris(x, y):
        controle.poser(ident, x, y)
        touche("Home")
        for dx in (2, -2):
            controle.xdotool("mousemove_relative", "--", str(dx), "0")
        time.sleep(0.3)

    def bouton(point):
        placer_souris(*point)
        cliquer()
        time.sleep(1.5)

    def frapper(cible) -> bool:
        """Vrai si des points d'action ont été dépensés."""
        bouton(ARME)  # plus sûr que de faire défiler les modes au clic droit
        placer_souris(*cible)
        vue = capture()
        image = normaliser(Image.open(vue))
        if not viseur_vu(image, *cible) and controle.curseur(Image.open(vue)):
            print("Souris en mode déplacement : aucun clic.")
            return False
        avant = voyants(image)[1]
        cliquer()
        time.sleep(3)
        image = voir()
        return mode(image) != "combat" or voyants(image)[1] < avant

    def approcher(cible) -> bool:
        but = tuple(round(c + 0.3 * (p - c)) for c, p in zip(cible, PERSONNAGE))
        placer_souris(*but)
        for _ in range(3):
            vu = controle.curseur(Image.open(capture()))
            if vu and max(abs(vu[0] - but[0]), abs(vu[1] - but[1])) <= 20:
                avant = voyants(voir())[1]
                cliquer()
                time.sleep(3)
                return voyants(voir())[1] < avant
            controle.clic_droit()
        return False

    sans_ennemi, averti = 0, False
    situation, identiques = None, 0
    precedent = percevoir(str(capture()))["messages"]

    def compter(texte):
        nonlocal precedent
        for points in progression.gains(precedent, texte):
            print(f"+{points} exp (total {progression.noter(points)})")
        precedent = texte

    for _ in range(tours):
        placer_souris(*REPOS)
        fichier = capture()
        image = normaliser(Image.open(fichier))
        vue = percevoir(str(fichier))
        compter(vue["messages"])
        if mode(image) != "combat":
            print("Combat terminé.")
            return True
        if vue["pv"] is None and not averti:
            averti = True
            print("PV illisibles : la sécurité des PV est inactive (apprendre les chiffres).")
        if vue["pv"] is not None and vue["pv"] < PV_MINIMUM:
            print(f"PV trop bas ({vue['pv']}) : reprenez la main.")
            return False
        a_nous, points = voyants(image)
        if not a_nous:
            time.sleep(2)
            continue
        cibles = ennemis(image)
        if not cibles:  # les contours disparaissent parfois : l'arme les réaffiche
            bouton(ARME)
            placer_souris(*REPOS)
            cibles = ennemis(voir())
        print(f"Ennemis vus : {cibles or 'aucun'} ; points d'action : {points}")
        agi = False
        if cibles and points >= COUT_ATTAQUE:
            for cible in cibles[:3]:
                print(f"Attaque en {cible}")
                agi = frapper(cible)
                if agi:
                    break
            agi = agi or approcher(cibles[0])
        sans_ennemi = 0 if cibles else sans_ennemi + 1
        if agi:
            situation, identiques = None, 0
            continue
        if sans_ennemi >= 2:
            print("Fin du combat demandée.")
            bouton(FIN_COMBAT)  # refusée par le jeu s'il reste un ennemi proche
            if mode(voir()) != "combat":
                continue
        if sans_ennemi >= 6:
            print("Aucun ennemi visible : reprenez la main.")
            return False
        actuelle = (cibles, points, vue["pv"])
        identiques = identiques + 1 if meme_situation(situation, actuelle) else 1
        situation = actuelle
        if identiques >= TOURS_IDENTIQUES_MAXIMUM:
            print(f"Rien ne change depuis {identiques} tours : reprenez la main.")
            return False
        print("Fin du tour.")
        bouton(FIN_TOUR)
        time.sleep(2)
    print("Combat trop long : reprenez la main.")
    return False


def main():
    p = argparse.ArgumentParser(prog="agent.combat")
    p.add_argument("--titre", default="FALLOUT")
    raise SystemExit(0 if combattre(p.parse_args().titre) else 1)


if __name__ == "__main__":
    main()
