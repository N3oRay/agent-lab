"""Repère les formes debout (étroites et hautes) aux couleurs rares : les personnages."""
import numpy as np


def insolites(image, rare: float = 0.02) -> np.ndarray:
    """Masque 378x640 des pixels dont la couleur est rare dans la vue."""
    a = np.asarray(image.convert("RGB"))[:378, :640] >> 4
    r, v, b = a[..., 0].astype(int), a[..., 1].astype(int), a[..., 2].astype(int)
    code = r * 256 + v * 16 + b
    parts = (np.bincount(code.ravel(), minlength=4096) / code.size).reshape(16, 16, 16)
    voisines = sum(np.roll(parts, (i, j, k), (0, 1, 2))
                   for i in (-1, 0, 1) for j in (-1, 0, 1) for k in (-1, 0, 1))
    return voisines.ravel()[code] < rare


def silhouettes(image) -> list[tuple[int, int]]:
    """Un point sur chaque forme debout, les plus proches du centre d'abord."""
    masque = insolites(image)
    # Comble les trous d'un pixel entre les parties d'un même corps.
    plein = masque.copy()
    for axe in (0, 1):
        plein |= np.roll(masque, 1, axe) | np.roll(masque, -1, axe)

    reste = set(zip(*(c.tolist() for c in np.nonzero(plein))))
    formes = []
    while reste:
        pile = [reste.pop()]
        forme = []
        while pile:
            y, x = pile.pop()
            forme.append((y, x))
            for voisin in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
                if voisin in reste:
                    reste.remove(voisin)
                    pile.append(voisin)
        ys, xs = [p[0] for p in forme], [p[1] for p in forme]
        h, l = max(ys) - min(ys) + 1, max(xs) - min(xs) + 1
        if not (28 <= h <= 80 and 8 <= l <= 40 and h >= 1.4 * l and len(forme) >= 150):
            continue
        # Un pixel réellement dans la forme, près de son milieu : le torse.
        cy, cx = sum(ys) / len(ys), sum(xs) / len(xs)
        y, x = min((p for p in forme if masque[p]),
                   key=lambda p: (p[0] - cy) ** 2 + (p[1] - cx) ** 2)
        formes.append((x, y))
    return sorted(formes, key=lambda c: (c[0] - 320) ** 2 + (c[1] - 190) ** 2)
