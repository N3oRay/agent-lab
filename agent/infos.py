"""Ouvre Pip-Boy (p), fiche du personnage (c) ou carte (Tab), capture puis referme."""
import argparse
import json
import subprocess
import time
from pathlib import Path

from PIL import Image

from . import controle, sauvegarde
from .jouer import a_change
from .perception import _ocr, mode, normaliser

DOSSIER = Path(__file__).resolve().parent.parent / "data" / "infos"
ECRANS = {"pipboy": ("p", "Escape"), "personnage": ("c", "Escape"), "carte": ("Tab", "Tab")}


def barre_identique(a, b) -> bool:
    """La barre d'interface est-elle revenue comme avant ?"""
    boite = (0, 390, 640, 480)
    x, y = a.crop(boite), b.crop(boite)
    return not a_change(x.resize((640, 480)), y.resize((640, 480)))


def main():
    p = argparse.ArgumentParser(prog="agent.infos")
    p.add_argument("ecran", choices=ECRANS)
    p.add_argument("--titre", default="FALLOUT")
    a = p.parse_args()
    ouvrir, fermer = ECRANS[a.ecran]
    ident, _ = controle.trouver_fenetre(a.titre)
    controle.activer(ident)

    def voir():
        _, zone = controle.trouver_fenetre(a.titre)
        return normaliser(Image.open(controle.capturer(zone, "infos")))

    depart = voir()
    if mode(depart) != "exploration":
        raise SystemExit(f"Mode {mode(depart)} : revenez d'abord en exploration")
    sauvegarde.appuyer(ouvrir)
    time.sleep(2)
    image = voir()
    DOSSIER.mkdir(parents=True, exist_ok=True)
    image.save(DOSSIER / f"{a.ecran}.png")
    if not a_change(depart, image):
        raise SystemExit("L'écran n'a pas changé : touche non prise en compte")
    try:
        texte = _ocr(image, lambda r, g, b: g > 110 and r < 140, 6)
        print(json.dumps({"ecran": a.ecran, "texte": texte}, ensure_ascii=False))
    except (OSError, subprocess.CalledProcessError) as e:
        print("Lecture impossible :", e)
    if controle.xdotool("getactivewindow") != ident:
        raise SystemExit("Le jeu n'est plus au premier plan : écran laissé ouvert")
    sauvegarde.appuyer(fermer)
    time.sleep(2)
    print("Écran refermé" if barre_identique(depart, voir())
          else "Attention : l'écran semble encore ouvert")
    print("Capture :", DOSSIER / f"{a.ecran}.png")


if __name__ == "__main__":
    main()
