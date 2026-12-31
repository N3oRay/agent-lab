"""Reconnaît la flèche du jeu à une position donnée (image 640x480)."""
import numpy as np

# Pixels dorés de la flèche, pointe en haut à gauche.
FORME = (
    "###...................",
    ".####.................",
    "...####...............",
    ".....#.#..............",
    ".......##.###.........",
    "........###...##.#....",
    "..........#......###..",
    "...........###.....###",
    ".............###..###.",
    "...............#.###..",
    "................###...",
    "......................",
    ".........#............",
)
POINTS = np.array([(y, x) for y, l in enumerate(FORME) for x, c in enumerate(l) if c == "#"])


def fleche_vue(image, x: int, y: int, marge: int = 6, seuil: float = 0.75) -> bool:
    """La pointe est-elle en (x, y), à `marge` pixels près ?"""
    a = np.asarray(image.convert("RGB")).astype(int)
    r, v, b = a[..., 0], a[..., 1], a[..., 2]
    dore = (r > 90) & (v > 80) & (b < v * 0.65) & (r >= v * 0.9)
    meilleur = 0.0
    for dy in range(-marge, marge + 1):
        for dx in range(-marge, marge + 1):
            ys, xs = POINTS[:, 0] + y + dy, POINTS[:, 1] + x + dx
            if ys.min() < 0 or xs.min() < 0 or ys.max() >= 480 or xs.max() >= 640:
                continue
            meilleur = max(meilleur, float(dore[ys, xs].mean()))
    return meilleur >= seuil
