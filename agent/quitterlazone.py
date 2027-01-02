"""Quitte une zone en rejoignant le marqueur orange de la carte.

La V1 utilise la calibration apprise par carte_jeu (déplacements écran -> carte),
puis effectue des pas bornés vers la sortie. Elle ne confond pas un simple
changement visuel avec une transition de zone : le succès reste non confirmé
tant qu'un détecteur fiable de changement de lieu n'est pas disponible.
"""
from __future__ import annotations

import argparse
import time
from collections import deque
from pathlib import Path

import numpy as np
from PIL import Image

from . import carte_jeu, controle
from .agents import doubleclick
from .carte import CENTRE
from .infos import point_rouge
from .perception import cadre, mode, normaliser

RACINE = Path(__file__).resolve().parent.parent
FICHIER_MATRICE = RACINE / "data" / "carte_jeu.json"
ZONE_CARTE = (100, 35, 550, 340)
PAUSE_DEPLACEMENT = 2.0


def detecter_sortie(image: Image.Image) -> tuple[int, int] | None:
    """Centre du groupe orange le plus à droite, sur une carte 640x480."""
    pixels = np.asarray(image.convert("RGB"), dtype=np.int16)
    gauche, haut, droite, bas = ZONE_CARTE
    zone = pixels[haut:bas, gauche:droite]
    r, g, b = zone[..., 0], zone[..., 1], zone[..., 2]
    masque = (r >= 170) & (g >= 65) & (g <= 205) & (b <= 105) & (r >= g * 1.25)
    ys, xs = np.nonzero(masque)
    if len(xs) < 2:
        return None

    restant = set(zip(xs.tolist(), ys.tolist()))
    groupes = []
    while restant:
        depart = restant.pop()
        groupe = [depart]
        file = deque([depart])
        while file:
            x, y = file.popleft()
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    voisin = (x + dx, y + dy)
                    if voisin in restant:
                        restant.remove(voisin)
                        groupe.append(voisin)
                        file.append(voisin)
        if len(groupe) >= 2:
            groupes.append(groupe)

    if not groupes:
        return None
    groupe = max(
        groupes,
        key=lambda points: (sum(x for x, _ in points) / len(points), len(points)),
    )
    return (
        round(gauche + sum(x for x, _ in groupe) / len(groupe)),
        round(haut + sum(y for _, y in groupe) / len(groupe)),
    )


def calculer_cible(
    joueur: tuple[int, int],
    sortie: tuple[int, int],
    matrice: np.ndarray,
    distance_max: float = 150.0,
) -> tuple[int, int] | None:
    """Convertit un vecteur de carte en cible de clic dans la vue du jeu."""
    matrice = np.asarray(matrice, dtype=float)
    if matrice.shape != (2, 2) or not np.isfinite(matrice).all():
        return None
    if abs(float(np.linalg.det(matrice))) < 1e-8:
        return None

    delta_carte = np.asarray(sortie, dtype=float) - np.asarray(joueur, dtype=float)
    try:
        delta_ecran = np.linalg.solve(matrice, delta_carte)
    except np.linalg.LinAlgError:
        return None
    if not np.isfinite(delta_ecran).all():
        return None

    distance = float(np.linalg.norm(delta_ecran))
    if distance < 1.0:
        return None
    if distance > distance_max:
        delta_ecran *= distance_max / distance

    cible = np.rint(np.asarray(CENTRE, dtype=float) + delta_ecran).astype(int)
    x = int(np.clip(cible[0], 35, 605))
    y = int(np.clip(cible[1], 35, 345))
    return (x, y) if tuple(cible) != CENTRE else None


def _observer(titre: str):
    _, zone = controle.trouver_fenetre(titre)
    chemin = controle.capturer(zone, "quitterlazone")
    with Image.open(chemin) as capture:
        brut = capture.copy()
    return zone, brut, normaliser(brut)


def _verifier_fenetre(ident: str) -> None:
    if controle.xdotool("getactivewindow") != ident:
        raise RuntimeError("Fallout n'est plus la fenêtre active.")


def _lire_carte(ident: str, titre: str):
    """Ouvre la carte, lit le joueur et la sortie, puis referme la carte."""
    _verifier_fenetre(ident)
    controle.xdotool("keydown", "Tab")
    time.sleep(0.12)
    controle.xdotool("keyup", "Tab")
    time.sleep(1.0)

    zone, brut, image = _observer(titre)
    if mode(image) != "carte":
        return None, None, "ouverture_carte_non_confirmee"

    joueur = point_rouge(image)
    sortie = detecter_sortie(image)

    _verifier_fenetre(ident)
    controle.xdotool("keydown", "Tab")
    time.sleep(0.12)
    controle.xdotool("keyup", "Tab")
    time.sleep(0.8)

    _, _, retour = _observer(titre)
    if mode(retour) != "exploration":
        return None, None, "fermeture_carte_non_confirmee"
    return joueur, sortie, None


def executer(
    titre: str = "FALLOUT",
    ident: str | None = None,
    maximum: int = 8,
) -> dict:
    """Effectue des pas vers la sortie orange, sans prétendre confirmer la transition."""
    if maximum < 1:
        raise ValueError("maximum doit être supérieur ou égal à 1")
    if ident is None:
        ident, _ = controle.trouver_fenetre(titre)
    controle.activer(ident)

    matrice = carte_jeu.transformation(carte_jeu.charger(FICHIER_MATRICE))
    if matrice is None:
        return {"succes": False, "raison": "calibration carte/ecran insuffisante", "tentatives": 0}

    tentatives = 0
    for numero in range(1, maximum + 1):
        _verifier_fenetre(ident)
        zone, brut, vue = _observer(titre)
        if mode(vue) == "mappemonde":
            return {"succes": True, "raison": "mappemonde atteinte", "tentatives": tentatives}
        if mode(vue) != "exploration":
            return {"succes": False, "raison": f"mode initial non géré : {mode(vue)}",
                    "tentatives": tentatives}

        joueur, sortie, erreur = _lire_carte(ident, titre)
        if erreur:
            return {"succes": False, "raison": erreur, "tentatives": tentatives}
        if joueur is None or sortie is None:
            return {"succes": False,
                    "raison": "joueur ou marqueur orange de sortie introuvable",
                    "tentatives": tentatives}

        cible = calculer_cible(joueur, sortie, matrice)
        if cible is None:
            return {"succes": False, "raison": "cible de déplacement invalide",
                    "tentatives": tentatives}

        _verifier_fenetre(ident)
        boite = cadre(brut)
        print(f"[QUITTER LA ZONE] {numero}/{maximum} joueur={joueur} "
              f"sortie={sortie} cible={cible}", flush=True)
        doubleclick.executer(cible, ident, zone, boite)
        tentatives += 1
        time.sleep(PAUSE_DEPLACEMENT)

        _, _, apres = _observer(titre)
        nouvel_etat = mode(apres)
        if nouvel_etat == "mappemonde":
            return {"succes": True, "raison": "mappemonde atteinte", "tentatives": tentatives}
        if nouvel_etat != "exploration":
            return {"succes": False, "raison": f"mode après déplacement : {nouvel_etat}",
                    "tentatives": tentatives}

    return {
        "succes": False,
        "raison": "sortie approchée ; transition de zone non confirmée",
        "tentatives": tentatives,
    }


def main():
    parser = argparse.ArgumentParser(prog="agent.quitterlazone")
    parser.add_argument("--maximum", type=int, default=8)
    parser.add_argument("--titre", default="FALLOUT")
    args = parser.parse_args()
    print("Bilan :", executer(args.titre, maximum=args.maximum))


if __name__ == "__main__":
    main()
