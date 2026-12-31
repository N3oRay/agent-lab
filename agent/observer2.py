"""Examine les alentours : survole ce qui dépasse du décor et note « You see: … ».

Aucun clic gauche : rien n'est ramassé, attaqué ni abordé.
"""
import argparse
import time

import numpy as np
from PIL import Image

from . import controle, sauvegarde
from .explorer import JOURNAL, noter_messages
from .perception import mode, normaliser, percevoir

PERSONNAGE = (320, 190)  # après la touche Début
CASE = 10
# Vues examinées : la touche fléchée qui fait défiler depuis la vue centrée.
VUES = {"centre": None, "bas": "Down", "haut": "Up", "gauche": "Left", "droite": "Right"}
CRANS = 8  # appuis par vue
MARGE = 30  # un survol près d'un bord ferait défiler la vue

DELAI_HOME = 0.25
DELAI_CRAN = 0.08
DELAI_STABILISATION = 0.25
DELAI_SURVOL = 0.15
DELAI_SOURIS = 0.05

def candidats(image, nombre: int = 10, rare: float = 0.02,
              seuil: float = 0.08) -> list[tuple[int, int]]:
    """Points aux couleurs rares dans la vue (image 640x480) : le sol est
    fréquent, les objets et les personnages non."""
    a = np.asarray(image.convert("RGB"))[:378, :640] >> 4
    r, v, b = a[..., 0].astype(int), a[..., 1].astype(int), a[..., 2].astype(int)
    code = r * 256 + v * 16 + b
    parts = (np.bincount(code.ravel(), minlength=4096) / code.size).reshape(16, 16, 16)
    # Les teintes voisines sont cumulées : une nuance du sol n'est pas un objet.
    voisines = sum(np.roll(parts, (i, j, k), (0, 1, 2))
                   for i in (-1, 0, 1) for j in (-1, 0, 1) for k in (-1, 0, 1))
    insolite = voisines.ravel()[code] < rare
    cases = insolite[:378 // CASE * CASE].reshape(
        378 // CASE, CASE, 640 // CASE, CASE).mean(axis=(1, 3))

    notes = []
    for j, i in zip(*np.nonzero(cases >= seuil)):
        x, y = int(i) * CASE + CASE // 2, int(j) * CASE + CASE // 2
        au_personnage = abs(x - PERSONNAGE[0]) < 30 and -60 < y - PERSONNAGE[1] < 25
        au_bord = not (MARGE <= x < 640 - MARGE and MARGE <= y)
        if not au_personnage and not au_bord:
            notes.append((float(cases[j, i]), x, y))

    points = []
    for _, x, y in sorted(notes, reverse=True):
        if all(abs(x - a) > 35 or abs(y - b) > 45 for a, b in points):
            points.append((x, y))
        if len(points) == nombre:
            break
    return points


def examiner(titre: str = "FALLOUT", nombre: int = 10,
             vues: tuple = ("centre", "bas")) -> list[str]:
    ident, _ = controle.trouver_fenetre(titre)
    controle.activer(ident)

    def verifier():
        if controle.xdotool("getactivewindow") != ident:
            raise SystemExit("Le jeu n'est plus au premier plan : arrêt.")

    def capture():
        verifier()
        _, zone = controle.trouver_fenetre(titre)
        return controle.capturer(zone, "observer")

    def cadrer(vue):
        """Recentre sur le personnage, puis défile vers la vue voulue."""
        verifier()
        sauvegarde.appuyer("Home")
        time.sleep(DELAI_HOME)

        touche = VUES[vue]

        if touche:
            for _ in range(CRANS):
                verifier()
                sauvegarde.appuyer(touche)
                time.sleep(DELAI_CRAN)

        time.sleep(DELAI_STABILISATION)

    def observer():
        return controle.curseur(Image.open(capture()))

    def deplacer(dx, dy):
        verifier()
        controle.xdotool("mousemove_relative", "--", str(dx), str(dy))
        time.sleep(0.4)

    notes = []
    try:
        for vue in vues:
            cadrer(vue)
            image = normaliser(Image.open(capture()))
            if mode(image) != "exploration":
                print(f"Mode {mode(image)} : rien à examiner.")
                break
            print(f"Vue : {vue}")
            for n, (x, y) in enumerate(candidats(image, nombre), 1):
                # Viser avec l'hexagone rouge : sa position se voit, donc se corrige.
                ok, vu = controle.placer((x, y), observer, deplacer,
                                         controle.GAIN_SOURIS, controle.clic_droit)
                if not ok:
                    print(f"{n}. ({x},{y}) non atteint (curseur vu en {vu})")
                    continue
                cadrer(vue)  # la visée a pu faire défiler la vue
                verifier()
                controle.clic_droit()  # flèche : le survol décrit l'objet
                try:
                    time.sleep(2)
                    fichier = capture()
                    Image.open(fichier).save(fichier.with_name(f"observer_{vue}_{n}.png"))
                    neuves = noter_messages(percevoir(str(fichier))["messages"])
                finally:
                    if controle.xdotool("getactivewindow") == ident:
                        controle.clic_droit()  # retour à l'hexagone
                notes += neuves
                lu = ", ".join(l[2:] for l in neuves) or "rien de nouveau"
                print(f"{n}. ({x},{y}) {lu}")
    finally:
        if controle.xdotool("getactivewindow") == ident:
            sauvegarde.appuyer("Home")
    return notes


def main():
    p = argparse.ArgumentParser(prog="agent.observer")
    p.add_argument("--nombre", type=int, default=10)
    p.add_argument("--titre", default="FALLOUT")
    p.add_argument("--vues", nargs="+", choices=list(VUES), default=["centre", "bas"])
    a = p.parse_args()
    notes = examiner(a.titre, a.nombre, a.vues)
    print(f"{len(notes)} nouvelle(s) note(s) ; journal : {JOURNAL}")


if __name__ == "__main__":
    main()
