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


def ouvrir_mss():
    return (getattr(mss, "MSS", None) or mss.mss)()


def lire_geometrie(texte: str) -> dict:
    """Extrait de la sortie de xwininfo la position absolue et la taille."""
    champs = {"left": "Absolute upper-left X", "top": "Absolute upper-left Y",
              "width": "Width", "height": "Height"}
    return {cle: int(re.search(rf"{nom}:\s*(-?\d+)", texte).group(1))
            for cle, nom in champs.items()}


def geometrie(ident: str) -> dict:
    """xdotool getwindowgeometry peut décaler la position de l'épaisseur des
    décorations de la fenêtre : on demande la position absolue à xwininfo."""
    r = subprocess.run(["xwininfo", "-id", ident], capture_output=True, text=True,
                       check=True, env={**os.environ, "LC_ALL": "C"})
    return lire_geometrie(r.stdout)


def verifier_dans_ecran(zone: dict, ecran: dict):
    """Refuse de capturer (puis de cliquer) si la fenêtre dépasse de l'écran."""
    if (zone["left"] < ecran["left"] or zone["top"] < ecran["top"]
            or zone["left"] + zone["width"] > ecran["left"] + ecran["width"]
            or zone["top"] + zone["height"] > ecran["top"] + ecran["height"]):
        raise SystemExit(f"La fenêtre du jeu dépasse de l'écran : {zone}. "
                         "Déplacez-la ou réduisez sa résolution.")


def trouver_fenetre(titre: str) -> tuple[str, dict]:
    """Fenêtre visible portant exactement ce titre (la plus grande s'il y en a plusieurs)."""
    r = subprocess.run(["xdotool", "search", "--onlyvisible", "--name",
                        f"^{re.escape(titre)}$"], capture_output=True, text=True)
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
    return (zone["left"] + gauche + round(x * (droite - gauche) / 640),
            zone["top"] + haut + round(y * (bas - haut) / 480))


def xdotool(*args) -> str:
    return subprocess.run(["xdotool", *args], capture_output=True, text=True,
                          check=True).stdout.strip()


def activer(ident: str):
    """Met le jeu au premier plan ; n'envoie rien en cas d'échec."""
    xdotool("windowactivate", "--sync", ident)
    time.sleep(0.5)
    if xdotool("getactivewindow") != ident:
        raise SystemExit("Rien envoyé : la fenêtre du jeu n'est pas active")


def curseur(image) -> tuple[int, int] | None:
    """Centre de l'hexagone rouge dans la zone de jeu (repère 640x480)."""
    zone = normaliser(image).crop((0, 0, 640, 378))
    rouge = Image.new("L", zone.size)
    octets = iter(zone.tobytes())
    rouge.putdata([255 if r > 140 and g < 50 and b < 50 else 0
                   for r, g, b in zip(octets, octets, octets)])
    boite = rouge.getbbox()
    # Trop grand = plusieurs objets rouges : on préfère ne rien affirmer.
    if not boite or boite[2] - boite[0] > 45 or boite[3] - boite[1] > 30:
        return None
    return (boite[0] + boite[2]) // 2, (boite[1] + boite[3]) // 2


def viser(cible, observer, deplacer, echelle, essais: int = 8):
    """Déplace la souris par petits pas jusqu'à ce que le curseur du jeu soit sur la cible."""
    position = None
    for _ in range(essais):
        position = observer()
        if position is None:
            return False, None
        dx, dy = cible[0] - position[0], cible[1] - position[1]
        if abs(dx) <= 18 and abs(dy) <= 12:  # le curseur s'aligne sur les hexagones
            return True, position
        deplacer(round(dx * echelle[0]), round(dy * echelle[1]))
    return False, position


def placer(cible, observer, deplacer, echelle, basculer):
    """Comme viser, mais si aucun hexagone rouge n'est visible (souris en mode
    flèche), bascule le mode par un clic droit et réessaie une fois."""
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


def analyser(chemin: Path):
    try:
        print(json.dumps(percevoir(str(chemin)), ensure_ascii=False))
    except ValueError as e:
        print("Analyse impossible :", e)


def main():
    p = argparse.ArgumentParser(prog="agent.controle")
    p.add_argument("action", choices=["voir", "touche", "clic", "curseur", "fermer"])
    p.add_argument("valeurs", nargs="*", help="touche : i ; clic/curseur : x y (repère 640x480)")
    p.add_argument("--titre", default="FALLOUT")
    a = p.parse_args()

    attendus = {"voir": 0, "touche": 1, "clic": 2, "curseur": 2, "fermer": 0}[a.action]
    if len(a.valeurs) != attendus:
        p.error(f"{a.action} attend {attendus} valeur(s)")

    ident, _ = trouver_fenetre(a.titre)
    activer(ident)
    _, zone = trouver_fenetre(a.titre)  # la position peut changer à l'activation
    chemin = capturer(zone, "avant")
    print("Capture :", chemin)
    g, h, d, b = cadre(Image.open(chemin))
    print(f"Fenêtre : {zone['width']}x{zone['height']} en ({zone['left']},{zone['top']}) ; "
          f"jeu : {d - g}x{b - h} en ({g},{h})")
    analyser(chemin)
    if a.action == "voir":
        return
    if a.action == "fermer":
        # En exploration, Échap ouvrirait le menu : on vérifie avant d'appuyer.
        if mode(normaliser(Image.open(chemin))) not in ("inventaire", "fouille", "sauvegarde", "carte"):
            print("Rien à fermer")
            return
        a.action, a.valeurs = "touche", ["Escape"]

    if a.action == "touche":
        # Appui maintenu : certains jeux ignorent une frappe instantanée.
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
        if y < 370:  # dans le décor : contrôler le curseur du jeu
            def observer():
                pos = curseur(Image.open(capturer(zone, "curseur")))
                print("Curseur vu en", pos, "| visé :", (x, y))
                return pos

            def deplacer(dx, dy):
                xdotool("mousemove_relative", "--", str(dx), str(dy))
                time.sleep(0.4)

            echelle = ((boite[2] - boite[0]) / 640, (boite[3] - boite[1]) / 480)
            ok, _ = placer((x, y), observer, deplacer, echelle, clic_droit)
            if not ok:
                print("Curseur non placé : aucun clic (voir data/captures/curseur.png)")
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
