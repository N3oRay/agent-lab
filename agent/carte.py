"""Odométrie par le défilement du décor, et carte des cases essayées."""
import json
from pathlib import Path

import numpy as np

CENTRE = (320, 190)  # personnage après la touche Origine (Home)
CASE = 70            # taille d'une case de la carte, en pixels 640x480
CAPS = {"nord": (0, -1), "sud": (0, 1), "est": (1, 0), "ouest": (-1, 0)}


def decalage(avant, apres) -> tuple[int, int, float]:
    """Glissement du décor entre deux images 640x480 : (dx, dy, netteté du pic)."""
    y, x = np.mgrid[0:378, 0:640]
    # On atténue le personnage (immobile au centre) et les bords.
    trou = 1 - np.exp(-(((x - CENTRE[0]) / 45) ** 2 + ((y - CENTRE[1]) / 65) ** 2) ** 2)
    fenetre = np.outer(np.hanning(378), np.hanning(640)) * trou

    def spectre(image):
        a = np.asarray(image.convert("L"), dtype=float)[:378, :640]
        return np.fft.rfft2((a - a.mean()) * fenetre)

    croise = spectre(apres) * np.conj(spectre(avant))
    pic = np.fft.irfft2(croise / (np.abs(croise) + 1e-9), s=(378, 640))
    py, px = np.unravel_index(np.argmax(pic), pic.shape)
    nettete = float(pic[py, px] / (pic.std() + 1e-12))
    return (int((px + 320) % 640 - 320), int((py + 189) % 378 - 189), nettete)


class Carte:
    def __init__(self):
        self.position = (0, 0)
        self.visites = {(0, 0): 1}
        self.essais = {}  # (case, action) -> nombre d'essais sans déplacement

    @staticmethod
    def case(p) -> tuple[int, int]:
        return (round(p[0] / CASE), round(p[1] / CASE))

    def choisir(self, cibles: dict, cap: str | None = None, eviter=()) -> str:
        """Évite les blocages connus, puis préfère la case la moins visitée."""
        ici = self.case(self.position)

        def cout(action):
            cx, cy = cibles[action]
            but = (self.position[0] + cx - CENTRE[0], self.position[1] + cy - CENTRE[1])
            visites = self.visites.get(self.case(but), 0)
            if cap:  # favorise le cap, sans tourner en rond sur les mêmes cases
                dx, dy = cx - CENTRE[0], cy - CENTRE[1]
                accord = (dx * CAPS[cap][0] + dy * CAPS[cap][1]) / (dx * dx + dy * dy) ** 0.5
                visites -= 2 * accord
            # Un mur vu sur la carte du jeu passe après les autres directions.
            return (self.essais.get((ici, action), 0), action in eviter, visites)

        return min(cibles, key=cout)

    def noter(self, action: str, dx: int, dy: int) -> bool:
        """Enregistre le résultat ; vrai si une case nouvelle est atteinte."""
        ici = self.case(self.position)
        if abs(dx) < 12 and abs(dy) < 12:
            self.essais[ici, action] = self.essais.get((ici, action), 0) + 1
            return False
        self.position = (self.position[0] + dx, self.position[1] + dy)
        la = self.case(self.position)
        nouvelle = la not in self.visites
        self.visites[la] = self.visites.get(la, 0) + 1
        return nouvelle

    def dessin(self) -> str:
        xs, ys = zip(*self.visites)
        ici = self.case(self.position)
        return "\n".join(
            "".join("@" if (x, y) == ici else "#" if (x, y) in self.visites else "."
                    for x in range(min(xs), max(xs) + 1))
            for y in range(min(ys), max(ys) + 1))

    def enregistrer(self, chemin: Path):
        chemin.parent.mkdir(parents=True, exist_ok=True)
        chemin.write_text(json.dumps({
            "position": self.position,
            "visites": [[*c, n] for c, n in self.visites.items()],
            "essais": [[*c, a, n] for (c, a), n in self.essais.items()]}))

    @classmethod
    def charger(cls, chemin: Path, depart=None) -> "Carte":
        carte = cls()
        if chemin.exists():
            d = json.loads(chemin.read_text())
            carte.visites = {(x, y): n for x, y, n in d["visites"]}
            carte.essais = {((x, y), a): n for x, y, a, n in d["essais"]}
            carte.position = tuple(d.get("position", (0, 0)))
        if depart is not None:
            carte.position = tuple(depart)  # une nouvelle partie peut repartir de zéro
        return carte
