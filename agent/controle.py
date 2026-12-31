
"""Capture la fenêtre du jeu et lui envoie une touche ou un clic (X11)."""
import argparse
import json
import os
import re
import subprocess
import time
from pathlib import Path

import mss
from PIL import Image

from .perception import cadre, mode, normaliser, percevoir

DOSSIER = Path(__file__).resolve().parent.parent / "data" / "captures"

TOLERANCE_CURSEUR = 16
# Mesuré dans les journaux : le curseur du jeu avance d'une unité 640x480 par
# pixel envoyé, quelle que soit la taille d'affichage.
GAIN_SOURIS = (1, 1)
PAS_MAXIMUM = 120  # limite un dépassement si l'image lue est en retard


def ouvrir_mss():
    return (getattr(mss, "MSS", None) or mss.mss)()


def lire_geometrie(texte: str) -> dict:
    """Extrait de la sortie de xwininfo la position absolue et la taille."""
    champs = {
        "left": "Absolute upper-left X",
        "top": "Absolute upper-left Y",
        "width": "Width",
        "height": "Height",
    }
    return {
        cle: int(re.search(rf"{nom}:\s*(-?\d+)", texte).group(1))
        for cle, nom in champs.items()
    }


def geometrie(ident: str) -> dict:
    """Récupère la position absolue de la fenêtre."""
    r = subprocess.run(
        ["xwininfo", "-id", ident],
        capture_output=True,
        text=True,
        check=True,
        env={**os.environ, "LC_ALL": "C"},
    )
    return lire_geometrie(r.stdout)


def verifier_dans_ecran(zone: dict, ecran: dict):
    """Refuse de capturer si la fenêtre dépasse de l'écran."""
    if (
        zone["left"] < ecran["left"]
        or zone["top"] < ecran["top"]
        or zone["left"] + zone["width"] > ecran["left"] + ecran["width"]
        or zone["top"] + zone["height"] > ecran["top"] + ecran["height"]
    ):
        raise SystemExit(
            f"La fenêtre du jeu dépasse de l'écran : {zone}. "
            "Déplacez-la ou réduisez sa résolution."
        )


def trouver_fenetre(titre: str) -> tuple[str, dict]:
    """Trouve la fenêtre visible portant exactement ce titre."""
    r = subprocess.run(
        [
            "xdotool", "search", "--onlyvisible", "--name",
            f"^{re.escape(titre)}$",
        ],
        capture_output=True,
        text=True,
    )

    fenetres = []
    for ident in r.stdout.split():
        zone = geometrie(ident)
        fenetres.append((zone["width"] * zone["height"], ident, zone))

    if not fenetres:
        raise SystemExit(f"Aucune fenêtre visible nommée « {titre} »")

    _, ident, zone = max(fenetres, key=lambda f: f[0])
    return ident, zone


def capturer(zone: dict, nom: str) -> Path:
    with ouvrir_mss() as s:
        verifier_dans_ecran(zone, s.monitors[0])
        brut = s.grab(zone)

    DOSSIER.mkdir(parents=True, exist_ok=True)
    chemin = DOSSIER / f"{nom}.png"
    Image.frombytes("RGB", brut.size, brut.rgb).save(chemin)
    return chemin


def vers_ecran(x: int, y: int, boite, zone) -> tuple[int, int]:
    """Convertit un point du repère 640x480 en coordonnées du bureau."""
    gauche, haut, droite, bas = boite
    return (
        zone["left"] + gauche + round(x * (droite - gauche) / 640),
        zone["top"] + haut + round(y * (bas - haut) / 480),
    )


def xdotool(*args) -> str:
    return subprocess.run(
        ["xdotool", *args],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()


def activer(ident: str):
    """Met le jeu au premier plan et vérifie son activation."""
    xdotool("windowactivate", "--sync", ident)
    time.sleep(0.5)

    if xdotool("getactivewindow") != ident:
        raise SystemExit(
            "Rien envoyé : la fenêtre du jeu n'est pas active"
        )


def _zone_curseur(image):
    """Retourne l'image normalisée et la boîte du curseur rouge."""
    zone = normaliser(image).crop((0, 0, 640, 378))

    rouge = Image.new("L", zone.size)
    octets = iter(zone.tobytes())
    rouge.putdata([
        255 if r > 140 and g < 50 and b < 50 else 0
        for r, g, b in zip(octets, octets, octets)
    ])

    boite = rouge.getbbox()
    if not boite:
        return zone, None

    largeur = boite[2] - boite[0]
    hauteur = boite[3] - boite[1]

    # Plusieurs éléments rouges ou détection anormale.
    if largeur > 45 or hauteur > 30 or largeur < 8 or hauteur < 5:
        return zone, None

    return zone, boite


def curseur(image) -> tuple[int, int] | None:
    """Centre de l'hexagone rouge dans le repère 640x480."""
    _, boite = _zone_curseur(image)

    if boite is None:
        return None

    return (
        (boite[0] + boite[2]) // 2,
        (boite[1] + boite[3]) // 2,
    )


def type_curseur(image) -> str:
    """Détecte si le curseur Fallout indique une destination accessible.

    Retourne :
      - accessible : hexagone rouge sans croix détectée ;
      - inaccessible : croix noire détectée au centre ;
      - unknown : curseur absent ou détection impossible.

    La détection de la croix ne permet pas de distinguer un obstacle
    d'un PNJ occupant la destination.
    """
    zone, boite = _zone_curseur(image)

    if boite is None:
        return "unknown"

    gauche, haut, droite, bas = boite
    largeur = droite - gauche
    hauteur = bas - haut

    # Les diagonales de la croix sont recherchées dans la partie
    # intérieure de l'hexagone, sans examiner son contour rouge.
    def pixel_sombre(x, y):
        r, g, b = zone.getpixel((x, y))
        return max(r, g, b) < 85

    def diagonale_presente(inverse=False):
        points_sombres = 0

        for t in (0.25, 0.35, 0.45, 0.55, 0.65, 0.75):
            x = round(gauche + largeur * t)
            if inverse:
                y = round(bas - hauteur * t)
            else:
                y = round(haut + hauteur * t)

            # Petite tolérance pour l'épaisseur de la croix.
            trouve = any(
                pixel_sombre(px, py)
                for px in range(max(gauche, x - 1), min(droite, x + 2))
                for py in range(max(haut, y - 1), min(bas, y + 2))
            )

            if trouve:
                points_sombres += 1

        return points_sombres

    centre_x = (gauche + droite) // 2
    centre_y = (haut + bas) // 2

    centre_sombre = any(
        pixel_sombre(x, y)
        for x in range(centre_x - 1, centre_x + 2)
        for y in range(centre_y - 1, centre_y + 2)
    )

    diagonale_1 = diagonale_presente()
    diagonale_2 = diagonale_presente(inverse=True)

    # La croix doit être visible sur les deux diagonales et au centre.
    if diagonale_1 >= 4 and diagonale_2 >= 4 and centre_sombre:
        return "inaccessible"

    return "accessible"



def viser(cible, observer, deplacer, echelle, essais: int = 12,
          tolerance: int = TOLERANCE_CURSEUR):
    """Déplace la souris jusqu'à entrer dans la tolérance demandée."""
    position = None

    for _ in range(essais):
        position = observer()

        if position is None:
            return False, None

        dx = cible[0] - position[0]
        dy = cible[1] - position[1]

        if abs(dx) <= tolerance and abs(dy) <= tolerance:
            return True, position

        borne = lambda v: max(-PAS_MAXIMUM, min(PAS_MAXIMUM, v))
        deplacer(
            borne(round(dx * echelle[0])),
            borne(round(dy * echelle[1])),
        )

    # Dernière observation après le dernier déplacement.
    position = observer()

    if position is not None:
        dx = abs(cible[0] - position[0])
        dy = abs(cible[1] - position[1])

        if dx <= tolerance and dy <= tolerance:
            return True, position

    return False, position



def placer(cible, observer, deplacer, echelle, basculer):
    """Positionne le curseur et réessaie après bascule si nécessaire."""
    ok, position = viser(cible, observer, deplacer, echelle)

    if not ok and position is None:
        # Curseur perdu (souvent collé à un bord) : on le pousse dans le coin
        # haut gauche, puis on revient au centre, sans connaître sa position.
        deplacer(-2000, -2000)
        deplacer(round(320 * echelle[0]), round(190 * echelle[1]))
        ok, position = viser(cible, observer, deplacer, echelle)

    if not ok and position is None:
        basculer()
        ok, position = viser(cible, observer, deplacer, echelle)

    return ok, position


def clic_droit():
    xdotool("mousedown", "3")
    time.sleep(0.1)
    xdotool("mouseup", "3")
    time.sleep(0.4)


def deplacer_souris(ident: str, dx: int, dy: int):
    """Mouvement relatif de la souris du jeu (unités 640x480)."""
    if xdotool("getactivewindow") != ident:
        raise SystemExit("Le jeu n'est plus au premier plan : arrêt.")
    # Le pointeur système repart du centre pour ne pas sortir de la fenêtre.
    xdotool("mousemove", "--window", ident, "640", "360")
    xdotool("mousemove_relative", "--", str(dx), str(dy))
    time.sleep(0.3)


def poser(ident: str, x: int, y: int):
    """Met la souris du jeu au pixel près (x, y en 640x480), sans dépendre de
    l'hexagone : on la pousse dans le coin haut gauche puis on compte."""
    for _ in range(3):
        deplacer_souris(ident, -300, -200)
    deplacer_souris(ident, x // 2, y // 2)
    deplacer_souris(ident, x - x // 2, y - y // 2)


def analyser(chemin: Path):
    try:
        print(json.dumps(
            percevoir(str(chemin)),
            ensure_ascii=False,
        ))
    except ValueError as e:
        print("Analyse impossible :", e)


def main():
    p = argparse.ArgumentParser(prog="agent.controle")
    p.add_argument(
        "action",
        choices=["voir", "touche", "clic", "curseur", "fermer"],
    )
    p.add_argument(
        "valeurs",
        nargs="*",
        help="touche : i ; clic/curseur : x y (repère 640x480)",
    )
    p.add_argument("--titre", default="FALLOUT")
    a = p.parse_args()

    attendus = {
        "voir": 0,
        "touche": 1,
        "clic": 2,
        "curseur": 2,
        "fermer": 0,
    }[a.action]

    if len(a.valeurs) != attendus:
        p.error(f"{a.action} attend {attendus} valeur(s)")

    ident, _ = trouver_fenetre(a.titre)
    activer(ident)
    _, zone = trouver_fenetre(a.titre)

    chemin = capturer(zone, "avant")
    print("Capture :", chemin)

    g, h, d, b = cadre(Image.open(chemin))
    print(
        f"Fenêtre : {zone['width']}x{zone['height']} "
        f"en ({zone['left']},{zone['top']}) ; "
        f"jeu : {d - g}x{b - h} en ({g},{h})"
    )
    analyser(chemin)

    if a.action == "voir":
        return

    if a.action == "fermer":
        if mode(normaliser(Image.open(chemin))) not in (
            "inventaire", "fouille", "sauvegarde", "carte"
        ):
            print("Rien à fermer")
            return

        a.action, a.valeurs = "touche", ["Escape"]

    if a.action == "touche":
        xdotool("keydown", a.valeurs[0])
        time.sleep(0.1)
        xdotool("keyup", a.valeurs[0])
    else:
        x, y = map(int, a.valeurs)

        if not (0 <= x < 640 and 0 <= y < 480):
            p.error("x de 0 à 639, y de 0 à 479")

        boite = cadre(Image.open(chemin))
        sx, sy = vers_ecran(x, y, boite, zone)

        xdotool("mousemove", str(sx), str(sy))
        time.sleep(0.4)

        if y < 370:
            def observer():
                position = curseur(
                    Image.open(capturer(zone, "curseur"))
                )
                print("Curseur vu en", position, "| visé :", (x, y))
                return position

            def deplacer(dx, dy):
                xdotool(
                    "mousemove_relative", "--", str(dx), str(dy)
                )
                time.sleep(0.4)

            echelle = GAIN_SOURIS

            ok, _ = placer(
                (x, y), observer, deplacer, echelle, clic_droit
            )

            if not ok:
                print(
                    "Curseur non placé : aucun clic "
                    "(voir data/captures/curseur.png)"
                )
                return

            image_curseur = Image.open(capturer(zone, "curseur"))
            etat = type_curseur(image_curseur)
            print("État du curseur :", etat)

            if etat != "accessible":
                print("Clic annulé : destination non validée.")
                return

        if a.action == "clic":
            xdotool("mousedown", "1")
            time.sleep(0.1)
            xdotool("mouseup", "1")

    time.sleep(1)
    chemin = capturer(zone, "apres")
    print("Capture :", chemin)
    analyser(chemin)


if __name__ == "__main__":
    main()
