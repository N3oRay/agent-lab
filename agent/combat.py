"""Combat au tour par tour : repérer l'ennemi, viser, frapper, passer son tour."""
import argparse
import math
import re
import time

import numpy as np
from PIL import Image

from . import controle, sauvegarde
from .perception import mode, normaliser, percevoir
from .silhouettes import insolites

PERSONNAGE = (320, 190)
COUT_ATTAQUE = 3  # coup de couteau (« AP 3 » sous l'arme)
PV_MINIMUM = 10
DIODES = (318, 327, 336, 346, 355, 364, 373, 382, 391, 400)
HOSTILE = re.compile(r"\b(rat|radscorpion|scorpion|raider)\b", re.IGNORECASE)
MORT = re.compile(r"dead|remains", re.IGNORECASE)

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


def viseur_vu(image, x: int, y: int, marge: int = 8, seuil: float = 0.75) -> bool:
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


def cibles_possibles(image, nombre: int = 8) -> list[tuple[int, int]]:
    """Petites formes aux couleurs rares (un rat tient dans une case), proches d'abord."""
    masque = insolites(image)[:360]
    cases = masque.reshape(36, 10, 64, 10).mean(axis=(1, 3))
    notes = []
    for j, i in zip(*np.nonzero(cases >= 0.12)):
        x, y = int(i) * 10 + 5, int(j) * 10 + 5
        au_joueur = abs(x - 320) < 18 and -45 < y - 190 < 15
        if 30 <= x < 610 and y >= 30 and not au_joueur:
            notes.append((math.dist((x, y), PERSONNAGE), x, y))
    points = []
    for _, x, y in sorted(notes):
        if all(abs(x - a) > 30 or abs(y - b) > 20 for a, b in points):
            points.append((x, y))
    return points[:nombre]


def ennemis(vus: list) -> list[tuple[int, int]]:
    """Parmi les survols (vue, x, y, phrase), les créatures hostiles vivantes."""
    trouves = [(x, y) for _, x, y, p in vus if HOSTILE.search(p) and not MORT.search(p)]
    return sorted(trouves, key=lambda c: math.dist(c, PERSONNAGE))


def combattre(titre: str = "FALLOUT", tours: int = 30) -> bool:
    """Vrai quand le combat est terminé ; faux s'il faut qu'un humain reprenne."""
    from .survol import survoler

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

    def touche(nom, attente=1.0):
        verifier()
        sauvegarde.appuyer(nom)
        time.sleep(attente)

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

    def frapper(cible) -> bool:
        """Vrai si des points d'action ont été dépensés."""
        placer_souris(*cible)
        for _ in range(3):  # le clic droit fait défiler les modes de la souris
            if viseur_vu(voir(), *cible):
                avant = voyants(voir())[1]
                cliquer()
                time.sleep(3)
                image = voir()
                return mode(image) != "combat" or voyants(image)[1] < avant
            controle.clic_droit()
        print("Viseur non reconnu : aucun clic.")
        return False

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

    sans_ennemi = 0
    for _ in range(tours):
        fichier = capture()
        image = normaliser(Image.open(fichier))
        if mode(image) != "combat":
            print("Combat terminé.")
            return True
        pv = percevoir(str(fichier))["pv"]
        if pv is not None and pv < PV_MINIMUM:
            print(f"PV trop bas ({pv}) : reprenez la main.")
            return False
        a_nous, points = voyants(image)
        if not a_nous:
            time.sleep(2)
            continue
        agi = False
        if points >= COUT_ATTAQUE:
            vus = []
            survoler(titre, cibles_possibles, vus=vus, modes=("combat",))
            for cible in ennemis(vus):
                print(f"Attaque en {cible}")
                agi = frapper(cible) or approcher(cible)
                if agi:
                    sans_ennemi = 0
                    break
            if not agi:
                sans_ennemi += 1
        if not agi:
            if sans_ennemi >= 2:
                touche("Return", 2)  # refusé par le jeu s'il reste un ennemi proche
                if mode(voir()) != "combat":
                    continue
            if sans_ennemi >= 5:
                print("Aucun ennemi identifié : reprenez la main.")
                return False
            touche("space", 3)  # fin de notre tour
    print("Combat trop long : reprenez la main.")
    return False


def main():
    p = argparse.ArgumentParser(prog="agent.combat")
    p.add_argument("--titre", default="FALLOUT")
    raise SystemExit(0 if combattre(p.parse_args().titre) else 1)


if __name__ == "__main__":
    main()
