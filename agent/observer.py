"""Examine les alentours : survole ce qui dépasse du décor et note « You see: … ».

Aucun clic gauche : rien n'est ramassé, attaqué ni abordé.
"""
import argparse

import numpy as np

from .explorer import JOURNAL
from .survol import VUES, survoler

PERSONNAGE = (320, 190)  # après la touche Début
CASE = 10
MARGE = 30  # un survol près d'un bord ferait défiler la vue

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


def examiner(titre: str = "FALLOUT", nombre: int = 8,
             vues: tuple = ("centre", "bas")) -> list[str]:
    from .parler import points  # personnages d'abord, puis objets

    return survoler(titre, lambda image: points(image, nombre), vues, patience=4)


def main():
    p = argparse.ArgumentParser(prog="agent.observer")
    p.add_argument("--nombre", type=int, default=8)
    p.add_argument("--titre", default="FALLOUT")
    p.add_argument("--vues", nargs="+", choices=list(VUES), default=["centre", "bas"])
    a = p.parse_args()
    notes = examiner(a.titre, a.nombre, a.vues)
    print(f"{len(notes)} nouvelle(s) note(s) ; journal : {JOURNAL}")


if __name__ == "__main__":
    main()
