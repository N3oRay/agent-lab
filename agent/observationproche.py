"""Observation rapide autour du personnage, uniquement dans la vue centrale.

Le personnage est supposé être recentré par la touche Home (repère 640x480).
Aucun clic gauche : les points sont seulement survolés pour lire « You see: … ».
"""
import argparse
import math
import time

import numpy as np
from PIL import Image

from . import controle, sauvegarde
from .explorer import JOURNAL, noter_messages
from .perception import mode, normaliser, percevoir


# Repère du personnage après Home, dans l'image normalisée 640x480.
PERSONNAGE = (320, 190)

# Zone volontairement limitée à la proximité du personnage.
RAYON = 145
CASE = 10
NOMBRE_MAX = 5
MARGE = 32

# Délais courts : l'observation ne change jamais de vue et ne recadre pas
# entre les survols.
DELAI_HOME = 0.25
DELAI_STABILISATION = 0.20
DELAI_SOURIS = 0.05
DELAI_LECTURE = 0.45

# La silhouette du personnage et son hexagone ne sont pas des cibles.
EXCLUSION_X = 30
EXCLUSION_Y_MIN = -60
EXCLUSION_Y_MAX = 25


def candidats(
    image: Image.Image,
    nombre: int = NOMBRE_MAX,
    rayon: int = RAYON,
    rare: float = 0.02,
    seuil: float = 0.08,
) -> list[tuple[int, int]]:
    """Classe les points visuellement atypiques proches du personnage.

    Le score combine la proportion de pixels de couleur rare dans une case
    et la proximité au personnage. Une suppression des voisins évite de
    survoler plusieurs fois le même objet.
    """
    image = normaliser(image)
    a = np.asarray(image.convert("RGB"))[:378, :640] >> 4
    r, v, b = a[..., 0].astype(int), a[..., 1].astype(int), a[..., 2].astype(int)
    code = r * 256 + v * 16 + b

    parts = (
        np.bincount(code.ravel(), minlength=4096) / code.size
    ).reshape(16, 16, 16)

    # Cumul des teintes voisines pour ne pas considérer chaque nuance
    # d'une même couleur comme un objet distinct.
    voisines = sum(
        np.roll(parts, (i, j, k), (0, 1, 2))
        for i in (-1, 0, 1)
        for j in (-1, 0, 1)
        for k in (-1, 0, 1)
    )
    insolite = voisines.ravel()[code]

    hauteur_cases = 378 // CASE
    largeur_cases = 640 // CASE
    cases = insolite[:hauteur_cases * CASE].reshape(
        hauteur_cases, CASE, largeur_cases, CASE
    ).mean(axis=(1, 3))

    px, py = PERSONNAGE
    notes = []

    for j, i in zip(*np.nonzero(cases >= seuil)):
        x = int(i) * CASE + CASE // 2
        y = int(j) * CASE + CASE // 2

        dx, dy = x - px, y - py
        distance = math.hypot(dx, dy)

        if distance > rayon:
            continue
        if not (MARGE <= x < 640 - MARGE and MARGE <= y < 378 - MARGE):
            continue

        # Évite le sprite et le repère au sol du joueur.
        if abs(dx) < EXCLUSION_X and EXCLUSION_Y_MIN < dy < EXCLUSION_Y_MAX:
            continue

        # La rareté reste le signal principal ; la proximité départage
        # les candidats de rareté comparable.
        score_proximite = 1.0 - distance / rayon
        score = float(cases[j, i]) * (0.75 + 0.5 * score_proximite)
        notes.append((score, x, y))

    points: list[tuple[int, int]] = []
    for _, x, y in sorted(notes, reverse=True):
        # Deux cases proches risquent de pointer vers le même élément.
        if all(math.hypot(x - a, y - b) >= 38 for a, b in points):
            points.append((x, y))
        if len(points) >= max(0, nombre):
            break

    return points


def examiner(
    titre: str = "FALLOUT",
    nombre: int = NOMBRE_MAX,
    rayon: int = RAYON,
) -> list[str]:
    """Survole quelques candidats dans la seule vue centrale."""
    if nombre < 0:
        raise ValueError("nombre doit être positif ou nul")
    if rayon <= 0:
        raise ValueError("rayon doit être strictement positif")

    ident, _ = controle.trouver_fenetre(titre)
    controle.activer(ident)

    def verifier():
        if controle.xdotool("getactivewindow") != ident:
            raise SystemExit("Le jeu n'est plus au premier plan : arrêt.")

    def capture():
        verifier()
        _, zone = controle.trouver_fenetre(titre)
        return controle.capturer(zone, "observationproche")

    def observer():
        return controle.curseur(Image.open(capture()))

    def deplacer(dx, dy):
        verifier()
        controle.xdotool("mousemove_relative", "--", str(dx), str(dy))
        time.sleep(DELAI_SOURIS)

    notes: list[str] = []
    try:
        verifier()
        sauvegarde.appuyer("Home")
        time.sleep(DELAI_HOME)
        time.sleep(DELAI_STABILISATION)

        image = normaliser(Image.open(capture()))
        etat = mode(image)
        if etat != "exploration":
            print(f"Mode {etat} : observation proche ignorée.")
            return notes

        points = candidats(image, nombre=nombre, rayon=rayon)
        print(f"Vue : centre ; {len(points)} candidat(s) dans un rayon de {rayon}px")

        for n, (x, y) in enumerate(points, 1):
            verifier()
            ok, vu = controle.placer(
                (x, y),
                observer,
                deplacer,
                controle.GAIN_SOURIS,
                controle.clic_droit,
            )
            if not ok:
                print(f"{n}. ({x},{y}) non atteint (curseur vu en {vu})")
                continue

            verifier()
            controle.clic_droit()
            try:
                time.sleep(DELAI_LECTURE)
                fichier = capture()
                neuves = noter_messages(percevoir(str(fichier))["messages"])
            finally:
                # Le clic droit referme l'indication de survol.
                if controle.xdotool("getactivewindow") == ident:
                    controle.clic_droit()

            notes.extend(neuves)
            lu = ", ".join(l[2:] for l in neuves) or "rien de nouveau"
            print(f"{n}. ({x},{y}) {lu}")

    finally:
        if controle.xdotool("getactivewindow") == ident:
            sauvegarde.appuyer("Home")

    return notes


def main():
    parser = argparse.ArgumentParser(prog="agent.observationproche")
    parser.add_argument("--nombre", type=int, default=NOMBRE_MAX)
    parser.add_argument("--rayon", type=int, default=RAYON)
    parser.add_argument("--titre", default="FALLOUT")
    args = parser.parse_args()

    notes = examiner(args.titre, args.nombre, args.rayon)
    print(f"{len(notes)} nouvelle(s) note(s) ; journal : {JOURNAL}")


if __name__ == "__main__":
    main()
