"""Ouvre Pip-Boy (p), fiche du personnage (c) ou carte (Tab), capture puis referme."""
import argparse
import difflib
import json
import re
import subprocess
import time
from pathlib import Path

from PIL import Image

from . import controle, sauvegarde
from .jouer import a_change
from .perception import _ocr, mode, normaliser

DOSSIER = Path(__file__).resolve().parent.parent / "data" / "infos"
def point_rouge(image) -> tuple[int, int] | None:
    """Position du personnage sur la minicarte (repère 640x480)."""
    points = [(x, y) for y in range(40, 340) for x in range(110, 540)
              if (lambda r, g, b: r > 150 and g < 60 and b < 60)(*image.getpixel((x, y)))]
    if not points:
        return None
    # Le point le plus « entouré » : ignore un pixel rouge isolé ailleurs.
    proches = max(([q for q in points if abs(q[0] - p[0]) <= 3 and abs(q[1] - p[1]) <= 3]
                   for p in points), key=len)
    if len(proches) < 2:
        return None
    return (round(sum(x for x, _ in proches) / len(proches)),
            round(sum(y for _, y in proches) / len(proches)))


NOMS = [
    "Hit Points", "Armor Class", "Action Points", "Carry Weight", "Melee Damage",
    "Damage Res", "Poison Res", "Radiation Res", "Sequence", "Healing Rate",
    "Critical Chance", "Small Guns", "Big Guns", "Energy Weapons", "Unarmed",
    "Melee Weapons", "Throwing", "First Aid", "Doctor", "Sneak", "Lockpick", "Steal",
    "Traps", "Science", "Repair", "Speech", "Barter", "Gambling", "Outdoorsman"]


def lire_valeurs(texte: str) -> dict:
    """Transforme des lignes « Nom 7 », « Nom 18% » ou « Nom 29/43 » en dictionnaire."""
    valeurs = {}
    for ligne in texte.splitlines():
        m = re.search(r"([A-Za-z][A-Za-z .]+?)\.?\s+(\d+(?:/\d+)?)\s*%?\s*$", ligne.strip())
        if m:
            # Le texte reconnu est rapproché des noms connus du jeu.
            nom = difflib.get_close_matches(m.group(1).strip(), NOMS, 1, 0.6)
            valeur = m.group(2)
            if nom == ["Hit Points"]:  # la barre « / » est souvent lue « 7 »
                valeur = re.sub(r"^(\d{2,3})7(\d{2,3})$", r"\1/\2", valeur)
            if nom:
                valeurs[nom[0]] = valeur
    return valeurs


def lire(nom: str, image) -> dict:
    vert = lambda r, g, b: g > 110 and r < 140
    if nom == "carte":
        return {"point": point_rouge(image),
                "lieu": " ".join(_ocr(image.crop((180, 345, 420, 385)), vert, 6).split())}
    if nom == "personnage":
        zones = {"points_de_vie": (188, 12, 335, 34), "derivees": (188, 145, 335, 285),
                 "competences": (370, 0, 610, 195)}
        return {k: lire_valeurs(_ocr(image.crop(z), vert, 6)) for k, z in zones.items()}
    return {}  # Pip-Boy : menu seul, rien de fiable à lire pour l'instant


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
        print(json.dumps({"ecran": a.ecran, **lire(a.ecran, image)}, ensure_ascii=False))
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
