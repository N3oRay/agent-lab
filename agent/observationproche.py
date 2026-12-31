"""Observation rapide des voisins du personnage, avant de décider quoi faire."""
import argparse
import math

from .explorer import JOURNAL
from .parler import points
from .survol import survoler

PERSONNAGE = (320, 190)  # après la touche Début
RAYON = 145
NOMBRE_MAX = 5


def candidats(image, nombre: int = NOMBRE_MAX, rayon: int = RAYON):
    """Personnages (formes debout) d'abord, puis objets, dans le rayon donné."""
    proches = [p for p in points(image, 60) if math.dist(p, PERSONNAGE) <= rayon]
    return proches[:nombre]


def examiner(titre: str = "FALLOUT", nombre: int = NOMBRE_MAX,
             rayon: int = RAYON, vus: list | None = None) -> list[str]:
    return survoler(titre, lambda image: candidats(image, nombre, rayon), vus=vus)


def main():
    p = argparse.ArgumentParser(prog="agent.observationproche")
    p.add_argument("--nombre", type=int, default=NOMBRE_MAX)
    p.add_argument("--rayon", type=int, default=RAYON)
    p.add_argument("--titre", default="FALLOUT")
    a = p.parse_args()
    notes = examiner(a.titre, a.nombre, a.rayon)
    print(f"{len(notes)} nouvelle(s) note(s) ; journal : {JOURNAL}")


if __name__ == "__main__":
    main()
