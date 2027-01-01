"""Consulte la carte du jeu (Tab) : quelles directions butent sur un mur ?

La correspondance entre un déplacement à l'écran et le point rouge de la carte
n'est pas connue d'avance : elle est apprise à partir des pas réussis.
"""
import json
from pathlib import Path

import numpy as np

FICHIER = Path(__file__).resolve().parent.parent / "data" / "carte_jeu.json"
ECHANTILLONS_MAXIMUM = 40


def murs(image) -> np.ndarray:
    """Pixels verts de l'écran de la carte (image 640x480)."""
    a = np.asarray(image.convert("RGB")).astype(int)
    r, v, b = a[..., 0], a[..., 1], a[..., 2]
    masque = (v > 140) & (r < 110) & (b < 110)
    masque[330:] = False  # nom de la zone, écrit en vert sous le plan
    return masque


def charger(fichier: Path = FICHIER) -> list:
    try:
        return json.loads(fichier.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []


def apprendre(marche: tuple, sur_carte: tuple, fichier: Path = FICHIER):
    """`marche` : déplacement du personnage à l'écran ; `sur_carte` : du point rouge."""
    echantillons = charger(fichier)[-ECHANTILLONS_MAXIMUM + 1:]
    echantillons.append([*marche, *sur_carte])
    fichier.parent.mkdir(parents=True, exist_ok=True)
    fichier.write_text(json.dumps(echantillons), encoding="utf-8")


def transformation(echantillons: list) -> np.ndarray | None:
    """Matrice écran -> carte, ou None tant que les pas ne varient pas assez."""
    if len(echantillons) < 3:
        return None
    e = np.array(echantillons, dtype=float)
    if np.linalg.matrix_rank(e[:, :2], tol=20) < 2:
        return None
    return np.linalg.lstsq(e[:, :2], e[:, 2:], rcond=None)[0].T


def directions_murees(masque: np.ndarray, point: tuple, cibles: dict,
                      matrice: np.ndarray, centre=(320, 190)) -> set[str]:
    """Actions dont le trajet, reporté sur la carte, traverse un mur."""
    murees = set()
    for action, (x, y) in cibles.items():
        trajet = matrice @ (x - centre[0], y - centre[1])
        longueur = int(np.hypot(*trajet)) + 1
        for i in range(2, longueur + 1):  # les premiers pixels touchent le point
            px, py = np.rint(np.array(point) + trajet * i / longueur).astype(int)
            if 0 <= px < masque.shape[1] and 0 <= py < masque.shape[0] and masque[py, px]:
                murees.add(action)
                break
    return murees
