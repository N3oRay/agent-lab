"""Franchit la limite d'une zone : quitterlazone, puis voyagerzone sur la mappemonde.

Les déplacements ordinaires restent à changementzone.
"""
from __future__ import annotations

import argparse
import json
import re
import time

import numpy as np
from PIL import Image, ImageChops

from . import controle, objectifs, quitterlazone, rencontres, voyagerzone
from .explorer import JOURNAL
from .perception import mode, normaliser
from .voyager import cap_explicite

PAS_CARTE = 50  # une case de la mappemonde (640x480)
CARTE = (35, 35, 435, 435)  # zone cliquable, loin des bords qui font défiler
REPOS = (235, 235)
DECALAGES = {"nord": (0, -1), "sud": (0, 1), "est": (1, 0), "ouest": (-1, 0)}


# « the building to the south » guide dans la ville, pas sur la mappemonde.
LOCAL = re.compile(r"\b(building|town hall|house|room|door)\b", re.IGNORECASE)


def marqueur(image) -> tuple[int, int] | None:
    """Triangle vert vif qui indique la position sur la mappemonde."""
    x0, y0, x1, y1 = CARTE
    a = np.asarray(image.convert("RGB")).astype(int)[y0:y1, x0:x1]
    ys, xs = np.nonzero((a[..., 1] > 170) & (a[..., 0] < 120) & (a[..., 2] < 120))
    if len(xs) < 10:
        return None
    # La médiane ignore les quelques pixels des cercles voisins.
    return x0 + int(np.median(xs)), y0 + int(np.median(ys))


def destination(position: tuple[int, int], direction: str) -> tuple[int, int]:
    dx, dy = DECALAGES[direction]
    x0, y0, x1, y1 = CARTE
    return (min(max(position[0] + dx * PAS_CARTE, x0), x1),
            min(max(position[1] + dy * PAS_CARTE, y0), y1))


def contexte_courant() -> dict:
    """Objectif actif et dernières phrases de dialogue qui donnent un cap."""
    but = objectifs.actif(rencontres.charger())
    objectif = f"trouver {but['qui']}" if but else "explorer le monde"
    texte = JOURNAL.read_text(encoding="utf-8") if JOURNAL.exists() else ""
    # Les anciens journaux contiennent des « \n » écrits en toutes lettres.
    lignes = re.split(r"\n|\\n", texte)
    indices = [l for l in lignes if l.startswith("- Dialogue") and cap_explicite(l)
               and not LOCAL.search(l)]
    return {"objectif": objectif, "dialogue": "\n".join(indices[-3:])}


def _voir(titre: str):
    _, zone = controle.trouver_fenetre(titre)
    chemin = controle.capturer(zone, "zonelimite")
    with Image.open(chemin) as capture:
        return normaliser(capture)


def voyager_sur_la_carte(ident: str, titre: str, direction: str) -> dict:
    """Clique à une case du marqueur, puis vérifie que l'écran a changé."""
    controle.poser(ident, *REPOS)
    time.sleep(0.5)
    avant = _voir(titre)
    if mode(avant) != "mappemonde":
        return {"succes": False, "raison": f"mappemonde quittée : {mode(avant)}"}
    position = marqueur(avant)
    if position is None:
        return {"succes": False, "raison": "position introuvable sur la mappemonde"}

    cible = destination(position, direction)
    controle.deplacer_souris(ident, cible[0] - REPOS[0], cible[1] - REPOS[1])
    if controle.xdotool("getactivewindow") != ident:
        return {"succes": False, "raison": "Fallout n'est plus au premier plan"}
    print(f"[ZONE LIMITE] voyage {direction} : position={position} clic={cible}", flush=True)
    controle.xdotool("mousedown", "1")
    time.sleep(0.1)
    controle.xdotool("mouseup", "1")
    time.sleep(4)

    apres = _voir(titre)
    if mode(apres) != "mappemonde":
        return {"succes": True, "raison": f"voyage terminé : {mode(apres)}"}
    nouvelle = marqueur(apres)
    bouge = (nouvelle is not None and max(abs(nouvelle[0] - position[0]),
                                          abs(nouvelle[1] - position[1])) >= 5)
    # La date en haut à droite avance pendant un voyage.
    date = ImageChops.difference(avant.crop((478, 0, 640, 35)),
                                 apres.crop((478, 0, 640, 35))).getbbox() is not None
    if bouge or date:
        return {"succes": True, "raison": "déplacement sur la mappemonde"}
    return {"succes": False, "raison": "aucun déplacement après le clic"}


def executer(titre: str = "FALLOUT", ident: str | None = None,
             contexte: dict | None = None, url: str = "http://127.0.0.1:8090") -> dict:
    """quitterlazone si nécessaire, puis voyagerzone. `sur_mappemonde` dit où l'on finit."""
    if ident is None:
        ident, _ = controle.trouver_fenetre(titre)
    controle.activer(ident)

    if mode(_voir(titre)) != "mappemonde":
        sortie = quitterlazone.executer(titre=titre, ident=ident)
        if not sortie.get("succes"):
            return {**sortie, "etape": "quitterlazone", "sur_mappemonde": False}

    try:
        choix = voyagerzone.decider(contexte or contexte_courant(), url)
    except (OSError, ValueError) as erreur:
        return {"succes": False, "etape": "voyagerzone", "raison": str(erreur),
                "sur_mappemonde": True}
    if choix.action != "direction":
        return {"succes": False, "etape": "voyagerzone",
                "raison": f"aucune direction sûre : {choix.raison}", "sur_mappemonde": True}

    bilan = voyager_sur_la_carte(ident, titre, choix.direction)
    return {**bilan, "etape": "voyagerzone", "direction": choix.direction,
            "sur_mappemonde": mode(_voir(titre)) == "mappemonde"}


def main():
    parser = argparse.ArgumentParser(prog="python -m agent.zonelimite")
    parser.add_argument("--titre", default="FALLOUT")
    parser.add_argument("--url", default="http://127.0.0.1:8090")
    args = parser.parse_args()
    print("Bilan :", json.dumps(executer(args.titre, url=args.url), ensure_ascii=False))


if __name__ == "__main__":
    main()
