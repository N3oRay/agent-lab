"""Rejoint une sortie orange repérée sur la carte de Fallout.

V1 : la sortie est détectée sur la carte (Tab), puis la matrice apprise par
agent.carte_jeu convertit le déplacement carte -> déplacement écran.
La confirmation du changement de zone reste volontairement prudente.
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
from .jouer import a_change
from .perception import cadre, mode, normaliser


RACINE = Path(__file__).resolve().parent.parent
FICHIER_MATRICE = RACINE / "data" / "carte_jeu.json"
PAUSE_DEPLACEMENT = 2.0
ZONE_CARTE = (100, 35, 550, 340)


def detecter_sortie(image: Image.Image) -> tuple[int, int] | None:
    """Retourne le centre de la sortie orange la plus à droite sur la carte.

    Les coordonnées retournées sont dans le repère normalisé 640x480.
    Les petits groupes isolés (moins de deux pixels) sont ignorés.
    """
    rgb = np.asarray(image.convert("RGB"), dtype=np.int16)
    gauche, haut, droite, bas = ZONE_CARTE
    zone = rgb[haut:bas, gauche:droite]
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

    # L'utilisateur a identifié la sortie comme la zone orange à droite.
    groupe = max(groupes, key=lambda points: (sum(x for x, _ in points) / len(points), len(points)))
    x = round(gauche + sum(px for px, _ in groupe) / len(groupe))
    y = round(haut + sum(py for _, py in groupe) / len(groupe))
    return x, y


def calculer_destination(
    position_joueur: tuple[int, int],
    sortie: tuple[int, int],
    matrice: np.ndarray,
    distance_max: float = 180.0,
) -> tuple[int, int] | None:
    """Convertit le vecteur carte vers une cible écran bornée autour du joueur."""
    matrice = np.asarray(matrice, dtype=float)
    if matrice.shape != (2, 2) or not np.isfinite(matrice).all():
        return None
    if abs(float(np.linalg.det(matrice))) < 1e-8:
        return None

    delta_carte = np.asarray(sortie, dtype=float) - np.asarray(position_joueur, dtype=float)
    try:
        delta_ecran = np.linalg.solve(matrice, delta_carte)
    except np.linalg.LinAlgError:
        return None

    if not np.isfinite(delta_ecran).all():
        return None
    distance = float(np.linalg.norm(delta_ecran))
    if distance < 1:
        return CENTRE
    if distance > distance_max:
        delta_ecran *= distance_max / distance

    cible = np.rint(np.asarray(CENTRE, dtype=float) + delta_ecran).astype(int)
    x = int(np.clip(cible[0], 25, 615))
    y = int(np.clip(cible[1], 25, 355))
    if (x, y) == CENTRE:
        return None
    return x, y


def _observer(titre: str):
    _, zone = controle.trouver_fenetre(titre)
    chemin = controle.capturer(zone, "changementzone")
    with Image.open(chemin) as image:
        brut = image.copy()
    return zone, brut, normaliser(brut)


def _verifier_fenetre(ident: str) -> None:
    if controle.xdotool("getactivewindow") != ident:
        raise RuntimeError("Fallout n'est plus la fenêtre active.")


def _carte(ident: str, titre: str):
    """Ouvre la carte, lit joueur et sortie, puis la referme."""
    _verifier_fenetre(ident)
    controle.xdotool("keydown", "Tab")
    time.sleep(0.15)
    controle.xdotool("keyup", "Tab")
    time.sleep(1.0)

    zone, brut, image = _observer(titre)
    if mode(image) != "carte":
        return zone, brut, None, None

    joueur = point_rouge(image)
    sortie = detecter_sortie(image)

    _verifier_fenetre(ident)
    controle.xdotool("keydown", "Tab")
    time.sleep(0.15)
    controle.xdotool("keyup", "Tab")
    time.sleep(0.8)
    return zone, brut, joueur, sortie


def executer(
    titre: str = "FALLOUT",
    ident: str | None = None,
    maximum: int = 8,
) -> dict:
    """Avance progressivement vers la sortie orange de la carte."""
    if maximum < 1:
        raise ValueError("maximum doit être supérieur ou égal à 1")

    if ident is None:
        ident, _ = controle.trouver_fenetre(titre)
    controle.activer(ident)

    echantillons = carte_jeu.charger(FICHIER_MATRICE)
    matrice = carte_jeu.transformation(echantillons)
    if matrice is None:
        return {
            "succes": False,
            "raison": "calibration carte/ecran insuffisante",
            "tentatives": 0,
        }

    tentatives = 0
    for numero in range(1, maximum + 1):
        _verifier_fenetre(ident)
        zone, avant_brut, avant = _observer(titre)
        etat = mode(avant)
        if etat != "exploration":
            return {
                "succes": False,
                "raison": f"mode initial non géré : {etat}",
                "tentatives": tentatives,
            }

        zone, brut_carte, joueur, sortie = _carte(ident, titre)
        if joueur is None or sortie is None:
            return {
                "succes": False,
                "raison": "position du joueur ou sortie orange introuvable sur la carte",
                "tentatives": tentatives,
            }

        cible = calculer_destination(joueur, sortie, matrice)
        if cible is None:
            return {
                "succes": False,
                "raison": "conversion carte/ecran impossible",
                "tentatives": tentatives,
            }

        # La carte a été refermée : vérifier que l'on est bien revenu en jeu.
        zone, vue, apres_fermeture = _observer(titre)
        if mode(apres_fermeture) != "exploration":
            return {
                "succes": False,
                "raison": f"fermeture de carte non confirmée : {mode(apres_fermeture)}",
                "tentatives": tentatives,
            }

        _verifier_fenetre(ident)
        boite = cadre(vue)
        print(
            f"[CHANGEMENT ZONE] essai {numero}/{maximum} "
            f"joueur={joueur} sortie={sortie} cible={cible}",
            flush=True,
        )
        doubleclick.executer(cible, ident, zone, boite)
        tentatives += 1
        time.sleep(PAUSE_DEPLACEMENT)

        _, _, apres = _observer(titre)
        nouveau_mode = mode(apres)
        if nouveau_mode != "exploration":
            return {
                "succes": False,
                "raison": f"mode après déplacement : {nouveau_mode}",
                "tentatives": tentatives,
            }

        # Un déplacement visuel ne prouve pas à lui seul un changement de zone.
        if not a_change(avant, apres):
            print("[CHANGEMENT ZONE] aucun déplacement visuel confirmé", flush=True)

    return {
        "succes": False,
        "raison": "sortie approchée, changement de zone non confirmé",
        "tentatives": tentatives,
    }


def main():
    parser = argparse.ArgumentParser(prog="agent.changementzone")
    parser.add_argument("--maximum", type=int, default=8)
    parser.add_argument("--titre", default="FALLOUT")
    args = parser.parse_args()
    bilan = executer(args.titre, maximum=args.maximum)
    print("Bilan :", bilan)


if __name__ == "__main__":
    main()
