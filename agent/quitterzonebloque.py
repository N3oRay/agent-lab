"""Stratégie de secours quand quitterlazone ne parvient plus à progresser.

Cette stratégie ne cherche pas un marqueur de sortie sur la carte.
Elle teste les directions praticables et mesure le déplacement du joueur
sur la carte du scanner après chaque action.
"""
from __future__ import annotations

import argparse
import time

import numpy as np

from . import controle, jouer
from .perception import cadre, mode

ACTIONS = (
    "cliquer_haut",
    "cliquer_droite",
    "cliquer_bas",
    "cliquer_gauche",
    "cliquer_haut_droite",
    "cliquer_bas_droite",
    "cliquer_bas_gauche",
    "cliquer_haut_gauche",
)
PAUSE_DEPLACEMENT = 2.0
PROGRES_MINIMUM = 3.0


def mesurer_progres(
    avant: tuple[int, int] | None,
    apres: tuple[int, int] | None,
    seuil: float = PROGRES_MINIMUM,
) -> tuple[bool, float | None]:
    """Compare deux positions du joueur sur la carte du scanner."""
    if avant is None or apres is None:
        return False, None
    distance = float(np.linalg.norm(
        np.asarray(apres, dtype=float) - np.asarray(avant, dtype=float)
    ))
    return distance >= seuil, round(distance, 2)


def _lire_joueur(ident: str, titre: str):
    """Lit le joueur sur le scanner sans dépendre d'un marqueur de sortie."""
    from . import quitterlazone
    from .infos import point_rouge

    quitterlazone._verifier_fenetre(ident)
    controle.xdotool("keydown", "Tab")
    time.sleep(0.12)
    controle.xdotool("keyup", "Tab")
    time.sleep(1.0)
    try:
        zone, brut, image = quitterlazone._observer(titre)
        if mode(image) != "carte":
            return zone, None, "ouverture_carte_non_confirmee"
        joueur = point_rouge(image)
        return zone, joueur, None if joueur is not None else "position_joueur_introuvable"
    finally:
        # Toujours refermer le scanner, même si la détection échoue.
        quitterlazone._verifier_fenetre(ident)
        controle.xdotool("keydown", "Tab")
        time.sleep(0.12)
        controle.xdotool("keyup", "Tab")
        time.sleep(0.8)


def executer(
    titre: str = "FALLOUT",
    ident: str | None = None,
    maximum: int = 16,
) -> dict:
    """Teste les directions, en privilégiant la dernière qui a fait avancer."""
    if maximum < 1:
        raise ValueError("maximum doit être supérieur ou égal à 1")

    from . import quitterlazone

    if ident is None:
        ident, _ = controle.trouver_fenetre(titre)
    controle.activer(ident)

    historique = []
    index_action = 0
    deplacements = 0

    for numero in range(1, maximum + 1):
        if controle.xdotool("getactivewindow") != ident:
            return {
                "succes": False,
                "raison": "Fallout n'est plus la fenêtre active",
                "tentatives": numero - 1,
                "strategie": historique,
            }

        jouer.recentrer(ident)
        zone, brut, vue = quitterlazone._observer(titre)
        etat = mode(vue)
        if etat == "mappemonde":
            return {
                "succes": True, "raison": "mappemonde atteinte",
                "tentatives": numero - 1, "deplacements": deplacements,
                "strategie": historique,
            }
        if etat != "exploration":
            return {
                "succes": False, "raison": f"mode non géré : {etat}",
                "tentatives": numero - 1, "deplacements": deplacements,
                "strategie": historique,
            }

        _zone_carte, joueur_avant, erreur = _lire_joueur(ident, titre)
        if erreur:
            return {
                "succes": False, "raison": erreur,
                "tentatives": numero - 1, "deplacements": deplacements,
                "strategie": historique,
            }

        action = ACTIONS[index_action % len(ACTIONS)]
        cible = jouer.CIBLES[action]
        entree = {
            "tentative": numero,
            "action": action,
            "joueur_avant": joueur_avant,
        }
        historique.append(entree)

        valide, raison = quitterlazone._viser_cible(
            cible, ident, zone, cadre(brut), titre
        )
        entree["validation"] = raison
        if not valide:
            entree["deplacement_confirme"] = False
            entree["raison"] = "destination_non_accessible"
            index_action += 1  # destination inaccessible : direction suivante
            print(
                f"[QUITTER ZONE BLOQUE] {numero}/{maximum} "
                f"{action} refusée : {raison}",
                flush=True,
            )
            continue

        quitterlazone._double_cliquer(ident)
        time.sleep(PAUSE_DEPLACEMENT)

        _zone_apres, joueur_apres, erreur = _lire_joueur(ident, titre)
        if erreur:
            return {
                "succes": False, "raison": erreur,
                "tentatives": numero, "deplacements": deplacements,
                "strategie": historique,
            }

        _, _, apres = quitterlazone._observer(titre)
        nouvel_etat = mode(apres)
        if nouvel_etat == "mappemonde":
            entree["transition"] = True
            return {
                "succes": True, "raison": "mappemonde atteinte",
                "tentatives": numero, "deplacements": deplacements,
                "strategie": historique,
            }

        progresse, distance = mesurer_progres(joueur_avant, joueur_apres)
        entree["joueur_apres"] = joueur_apres
        entree["deplacement_carte"] = distance
        entree["deplacement_confirme"] = progresse
        print(
            f"[QUITTER ZONE BLOQUE] {numero}/{maximum} {action} "
            f"joueur={joueur_avant}->{joueur_apres} "
            f"progression={progresse}",
            flush=True,
        )

        if progresse:
            # Tant que le joueur avance, on conserve exactement la même direction.
            deplacements += 1
        else:
            # Aucun déplacement mesurable : le joueur est bloqué, on tourne.
            index_action += 1

    return {
        "succes": False,
        "raison": "aucune sortie confirmée après exploration des directions",
        "tentatives": maximum,
        "deplacements": deplacements,
        "strategie": historique,
    }


def main():
    parser = argparse.ArgumentParser(prog="agent.quitterzonebloque")
    parser.add_argument("--maximum", type=int, default=16)
    parser.add_argument("--titre", default="FALLOUT")
    args = parser.parse_args()
    print("Bilan :", executer(args.titre, maximum=args.maximum))


if __name__ == "__main__":
    main()
