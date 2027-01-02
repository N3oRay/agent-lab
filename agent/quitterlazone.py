"""Quitte une zone Fallout avec une stratégie de déplacement adaptative (V2).

Après chaque déplacement, la position du joueur est relue sur la carte.
Si la distance à la sortie ne diminue pas, le prochain clic est orienté
différemment au lieu de répéter la même cible.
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

# Si le déplacement direct ne produit aucun progrès, on explore des angles
# alternatifs. Le dernier angle est volontairement opposé au cap direct.
ANGLES_REPLI = (0, 30, -30, 60, -60, 90, -90, 135, -135, 180)
PROGRES_MINIMUM = 2.0
SEUIL_BLOCAGE = 2  # tentatives consécutives sans progrès avant le secours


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
    angle_degres: float = 0.0,
) -> tuple[int, int] | None:
    """Convertit le cap carte en clic écran, avec un angle de repli optionnel."""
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
    delta_ecran *= min(1.0, distance_max / distance)

    angle = np.deg2rad(angle_degres)
    rotation = np.array([
        [np.cos(angle), -np.sin(angle)],
        [np.sin(angle), np.cos(angle)],
    ])
    delta_ecran = rotation @ delta_ecran

    cible = np.rint(np.asarray(CENTRE, dtype=float) + delta_ecran).astype(int)
    cible[0] = np.clip(cible[0], 35, 605)
    cible[1] = np.clip(cible[1], 35, 345)
    resultat = (int(cible[0]), int(cible[1]))
    return resultat if resultat != CENTRE else None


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
        return None, None, None, None, "ouverture_carte_non_confirmee"

    joueur = point_rouge(image)
    sortie = detecter_sortie(image)

    _verifier_fenetre(ident)
    controle.xdotool("keydown", "Tab")
    time.sleep(0.12)
    controle.xdotool("keyup", "Tab")
    time.sleep(0.8)

    _, _, retour = _observer(titre)
    if mode(retour) != "exploration":
        return None, None, None, None, "fermeture_carte_non_confirmee"
    return zone, joueur, sortie, brut, None


def _viser_cible(cible, ident, zone, boite, titre) -> tuple[bool, str]:
    """Place le curseur Fallout et refuse tout clic non validé."""
    _verifier_fenetre(ident)
    sx, sy = controle.vers_ecran(*cible, boite, zone)
    controle.xdotool("mousemove", str(sx), str(sy))
    time.sleep(0.3)

    def observer():
        _verifier_fenetre(ident)
        _, brut, _ = _observer(titre)
        return controle.curseur(brut)

    def deplacer(dx, dy):
        controle.deplacer_souris(ident, dx, dy, recentrer=False)

    place, position = controle.placer(
        cible, observer, deplacer, controle.GAIN_SOURIS, controle.clic_droit
    )
    if not place:
        return False, f"curseur_non_place:{position}"

    _verifier_fenetre(ident)
    _, capture, _ = _observer(titre)
    etat = controle.type_curseur(capture)
    print(
        f"[QUITTER LA ZONE] validation curseur={etat} "
        f"position={position} cible={cible}",
        flush=True,
    )
    if etat != "accessible":
        return False, f"destination_{etat}"

    return True, "destination_accessible"


def _double_cliquer(ident: str) -> None:
    """Envoie les deux clics uniquement après validation du curseur."""
    _verifier_fenetre(ident)
    controle.xdotool("mousedown", "1")
    time.sleep(0.12)
    controle.xdotool("mouseup", "1")
    time.sleep(0.25)
    _verifier_fenetre(ident)
    controle.xdotool("mousedown", "1")
    time.sleep(0.12)
    controle.xdotool("mouseup", "1")
    time.sleep(0.4)


def _declencher_secours(titre: str, ident: str, tentatives: int, journal: list) -> dict:
    """Délègue à la stratégie alternative après deux échecs consécutifs."""
    from . import quitterzonebloque

    print(
        f"[QUITTER LA ZONE] {SEUIL_BLOCAGE} tentatives sans progrès : "
        "activation de quitterzonebloque",
        flush=True,
    )
    secours = quitterzonebloque.executer(titre=titre, ident=ident)
    return {
        "succes": secours.get("succes", False),
        "raison": "stratégie de secours : " + secours.get("raison", "résultat inconnu"),
        "tentatives": tentatives,
        "tentatives_secours": secours.get("tentatives", 0),
        "agent_secours": "agent.quitterzonebloque",
        "resultat_secours": secours,
        "strategie": journal,
    }


def executer(
    titre: str = "FALLOUT",
    ident: str | None = None,
    maximum: int = 8,
    seuil_blocage: int = SEUIL_BLOCAGE,
) -> dict:
    """Se dirige vers la sortie ; délègue après plusieurs tentatives sans progrès."""
    if maximum < 1:
        raise ValueError("maximum doit être supérieur ou égal à 1")
    if seuil_blocage < 1:
        raise ValueError("seuil_blocage doit être supérieur ou égal à 1")
    if ident is None:
        ident, _ = controle.trouver_fenetre(titre)
    controle.activer(ident)

    matrice = carte_jeu.transformation(carte_jeu.charger(FICHIER_MATRICE))
    if matrice is None:
        return {"succes": False, "raison": "calibration carte/ecran insuffisante",
                "tentatives": 0, "strategie": []}

    tentatives = 0
    sans_progres = 0
    distance_precedente = None
    journal_strategie = []

    for numero in range(1, maximum + 1):
        _verifier_fenetre(ident)
        _, _, vue = _observer(titre)
        etat = mode(vue)
        if etat == "mappemonde":
            return {"succes": True, "raison": "mappemonde atteinte",
                    "tentatives": tentatives, "strategie": journal_strategie}
        if etat != "exploration":
            return {"succes": False, "raison": f"mode initial non géré : {etat}",
                    "tentatives": tentatives, "strategie": journal_strategie}

        zone, joueur, sortie, brut, erreur = _lire_carte(ident, titre)
        if erreur:
            return {"succes": False, "raison": erreur, "tentatives": tentatives,
                    "strategie": journal_strategie}
        if joueur is None:
            return {"succes": False, "raison": "position_joueur_introuvable",
                    "tentatives": tentatives, "strategie": journal_strategie}
        if sortie is None:
            print(
                "[QUITTER LA ZONE] aucune sortie détectable sur la carte : "
                "activation de la stratégie de secours",
                flush=True,
            )
            return _declencher_secours(titre, ident, tentatives, journal_strategie)

        distance_actuelle = float(np.linalg.norm(
            np.asarray(sortie, dtype=float) - np.asarray(joueur, dtype=float)
        ))
        if distance_precedente is not None:
            if distance_actuelle < distance_precedente - PROGRES_MINIMUM:
                sans_progres = 0
            else:
                sans_progres += 1
            if sans_progres >= seuil_blocage:
                return _declencher_secours(titre, ident, tentatives, journal_strategie)

        angle = ANGLES_REPLI[min(sans_progres, len(ANGLES_REPLI) - 1)]
        cible = calculer_cible(joueur, sortie, matrice, angle_degres=angle)
        if cible is None:
            return {"succes": False, "raison": "cible de déplacement invalide",
                    "tentatives": tentatives, "strategie": journal_strategie}

        boite = cadre(brut)
        entree = {
            "tentative": numero,
            "joueur": joueur,
            "sortie": sortie,
            "distance_sortie": round(distance_actuelle, 2),
            "angle": angle,
            "cible": cible,
        }
        journal_strategie.append(entree)
        print(
            f"[QUITTER LA ZONE] {numero}/{maximum} joueur={joueur} "
            f"sortie={sortie} distance={distance_actuelle:.1f} "
            f"strategie_angle={angle:+} cible={cible}",
            flush=True,
        )

        valide, raison = _viser_cible(cible, ident, zone, boite, titre)
        entree["validation"] = raison
        if not valide:
            entree["clic_effectue"] = False
            print(f"[QUITTER LA ZONE] Clic annulé : {raison}", flush=True)
            sans_progres += 1
            distance_precedente = None  # cette tentative n’a pas déplacé le personnage
            if sans_progres >= seuil_blocage:
                return _declencher_secours(titre, ident, tentatives, journal_strategie)
            continue

        _double_cliquer(ident)
        entree["clic_effectue"] = True
        tentatives += 1
        distance_precedente = distance_actuelle
        time.sleep(PAUSE_DEPLACEMENT)

        _, _, apres = _observer(titre)
        nouvel_etat = mode(apres)
        if nouvel_etat == "mappemonde":
            return {"succes": True, "raison": "mappemonde atteinte",
                    "tentatives": tentatives, "strategie": journal_strategie}
        if nouvel_etat != "exploration":
            return {"succes": False, "raison": f"mode après déplacement : {nouvel_etat}",
                    "tentatives": tentatives, "strategie": journal_strategie}

    return {
        "succes": False,
        "raison": "maximum de tentatives atteint sans transition confirmée",
        "tentatives": tentatives,
        "strategie": journal_strategie,
    }


def main():
    parser = argparse.ArgumentParser(prog="agent.quitterlazone")
    parser.add_argument("--maximum", type=int, default=8)
    parser.add_argument("--seuil-blocage", type=int, default=SEUIL_BLOCAGE)
    parser.add_argument("--titre", default="FALLOUT")
    args = parser.parse_args()
    print("Bilan :", executer(args.titre, maximum=args.maximum,
                             seuil_blocage=args.seuil_blocage))


if __name__ == "__main__":
    main()
