"""Examine les alentours : survole ce qui dépasse du décor et note « You see: … ».

Aucun clic gauche : rien n'est ramassé, attaqué ni abordé.
"""
import argparse
import time

from PIL import Image, ImageChops, ImageStat

from . import controle, sauvegarde
from .explorer import JOURNAL, noter_messages
from .perception import mode, normaliser, percevoir

PERSONNAGE = (320, 190)  # après la touche Début
CASE = 20
MARGE = 30  # un survol près d'un bord ferait défiler la vue


def candidats(image, nombre: int = 8, seuil: float = 0.12) -> list[tuple[int, int]]:
    """Points dont la couleur tranche sur le sol (image 640x480), les plus nets d'abord."""
    zone = image.convert("RGB").crop((0, 0, 640, 378))
    sol = Image.new("RGB", zone.size, tuple(ImageStat.Stat(zone).median))
    r, g, b = ImageChops.difference(zone, sol).split()
    ecart = ImageChops.lighter(ImageChops.lighter(r, g), b).point(lambda v: 255 if v > 55 else 0)
    parts = ecart.resize((640 // CASE, 378 // CASE), Image.BOX,
                         box=(0, 0, 640, 378 // CASE * CASE))

    notes = []
    for j in range(parts.height):
        for i in range(parts.width):
            x, y = i * CASE + CASE // 2, j * CASE + CASE // 2
            part = parts.getpixel((i, j)) / 255
            au_personnage = abs(x - PERSONNAGE[0]) < 30 and -60 < y - PERSONNAGE[1] < 25
            au_bord = not (MARGE <= x < 640 - MARGE and MARGE <= y)
            if part >= seuil and not au_personnage and not au_bord:
                notes.append((part, x, y))

    points = []
    for _, x, y in sorted(notes, reverse=True):
        if all(abs(x - a) > 35 or abs(y - b) > 45 for a, b in points):
            points.append((x, y))
        if len(points) == nombre:
            break
    return points


def examiner(titre: str = "FALLOUT", nombre: int = 8) -> list[str]:
    ident, _ = controle.trouver_fenetre(titre)
    controle.activer(ident)

    def verifier():
        if controle.xdotool("getactivewindow") != ident:
            raise SystemExit("Le jeu n'est plus au premier plan : arrêt.")

    def capture():
        verifier()
        _, zone = controle.trouver_fenetre(titre)
        return controle.capturer(zone, "observer")

    verifier()
    sauvegarde.appuyer("Home")
    time.sleep(1)
    image = normaliser(Image.open(capture()))
    if mode(image) != "exploration":
        print(f"Mode {mode(image)} : rien à examiner.")
        return []

    def observer():
        return controle.curseur(Image.open(capture()))

    def deplacer(dx, dy):
        verifier()
        controle.xdotool("mousemove_relative", "--", str(dx), str(dy))
        time.sleep(0.4)

    notes = []
    for n, (x, y) in enumerate(candidats(image, nombre), 1):
        # Viser avec l'hexagone rouge : sa position se voit, donc se corrige.
        ok, vu = controle.placer((x, y), observer, deplacer,
                                 controle.GAIN_SOURIS, controle.clic_droit)
        if not ok:
            print(f"{n}. ({x},{y}) non atteint (curseur vu en {vu})")
            continue
        verifier()
        controle.clic_droit()  # flèche : le survol décrit l'objet
        try:
            time.sleep(2)
            vue = capture()
            Image.open(vue).save(vue.with_name(f"observer_{n}.png"))
            neuves = noter_messages(percevoir(str(vue))["messages"])
        finally:
            if controle.xdotool("getactivewindow") == ident:
                controle.clic_droit()  # retour à l'hexagone
        notes += neuves
        lu = ", ".join(l[2:] for l in neuves) or "rien de nouveau"
        print(f"{n}. ({x},{y}) {lu}")
    return notes


def main():
    p = argparse.ArgumentParser(prog="agent.observer")
    p.add_argument("--nombre", type=int, default=8)
    p.add_argument("--titre", default="FALLOUT")
    a = p.parse_args()
    notes = examiner(a.titre, a.nombre)
    print(f"{len(notes)} nouvelle(s) note(s) ; journal : {JOURNAL}")


if __name__ == "__main__":
    main()
