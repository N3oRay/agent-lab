
"""Déplacements progressifs pour tenter de rejoindre une autre zone de Fallout."""

from __future__ import annotations

import json
import time
from pathlib import Path

from PIL import Image

from . import controle
from .agents import doubleclick
from .perception import cadre, mode, normaliser


RACINE = Path(__file__).resolve().parent.parent
FICHIER = RACINE / "data" / "changementzone.json"

CENTRE = (320, 190)

# Limites prudentes de la zone de jeu 640x480.
# La partie située sous y=378 contient l'interface.
BORDS = {
    "cliquer_haut": (320, 35),
    "cliquer_bas": (320, 345),
    "cliquer_gauche": (40, 190),
    "cliquer_droite": (600, 190),
    "cliquer_haut_gauche": (40, 35),
    "cliquer_haut_droite": (600, 35),
    "cliquer_bas_gauche": (40, 345),
    "cliquer_bas_droite": (600, 345),
}

DIRECTIONS = tuple(BORDS)

# Chaque niveau rapproche progressivement le clic du bord.
NIVEAUX = (0.40, 0.60, 0.78, 0.92, 1.0)

PAUSE_DEPLACEMENT = 1.5


def nouvel_etat() -> dict:
    return {"niveau": 0, "direction": 0, "tentatives": 0}


def charger() -> dict:
    """Charge la progression des déplacements."""
    if not FICHIER.exists():
        return nouvel_etat()

    try:
        data = json.loads(FICHIER.read_text(encoding="utf-8"))

        return {
            "niveau": min(
                max(0, int(data.get("niveau", 0))),
                len(NIVEAUX) - 1,
            ),
            "direction": max(0, int(data.get("direction", 0)))
            % len(DIRECTIONS),
            "tentatives": max(0, int(data.get("tentatives", 0))),
        }
    except (OSError, ValueError, TypeError):
        return nouvel_etat()


def enregistrer(etat: dict) -> None:
    """Enregistre la progression de manière atomique."""
    FICHIER.parent.mkdir(parents=True, exist_ok=True)

    temporaire = FICHIER.with_suffix(".json.tmp")
    temporaire.write_text(
        json.dumps(etat, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    temporaire.replace(FICHIER)


def verifier_fenetre(ident: str) -> None:
    """Vérifie que Fallout est toujours la fenêtre active."""
    if controle.xdotool("getactivewindow") != ident:
        raise RuntimeError("Fallout n'est plus actif.")


def observer(titre: str):
    """Retourne la fenêtre, la capture brute et le mode détecté."""
    _, zone = controle.trouver_fenetre(titre)
    chemin = controle.capturer(zone, "changementzone")

    with Image.open(chemin) as image:
        brut = image.copy()

    image_jeu = normaliser(brut)
    return zone, brut, mode(image_jeu)


def recentrer(ident: str, titre: str):
    """Recentre la vue sur le personnage."""
    verifier_fenetre(ident)

    controle.xdotool("keydown", "Home")
    time.sleep(0.1)
    controle.xdotool("keyup", "Home")
    time.sleep(1)

    return observer(titre)


def destination(direction: str, niveau: int) -> tuple[int, int]:
    """Calcule une destination progressivement plus éloignée."""
    bord = BORDS[direction]
    facteur = NIVEAUX[min(niveau, len(NIVEAUX) - 1)]

    x = round(CENTRE[0] + (bord[0] - CENTRE[0]) * facteur)
    y = round(CENTRE[1] + (bord[1] - CENTRE[1]) * facteur)

    return x, y


def prochaine_tentative(etat: dict):
    """Retourne la prochaine direction et sa destination."""
    niveau = min(etat["niveau"], len(NIVEAUX) - 1)
    direction = etat["direction"] % len(DIRECTIONS)

    nom = DIRECTIONS[direction]
    cible = destination(nom, niveau)

    return nom, cible


def avancer(etat: dict) -> None:
    """Passe à la direction suivante puis augmente progressivement la distance."""
    etat["direction"] += 1

    if etat["direction"] >= len(DIRECTIONS):
        etat["direction"] = 0

        if etat["niveau"] < len(NIVEAUX) - 1:
            etat["niveau"] += 1
            print(
                f"[CHANGEMENT ZONE] Distance augmentée : "
                f"niveau {etat['niveau'] + 1}/{len(NIVEAUX)}",
                flush=True,
            )

    etat["tentatives"] += 1
    enregistrer(etat)


def executer(
    titre: str = "FALLOUT",
    ident: str | None = None,
    maximum: int = 8,
    objectif: str = "continuer l'exploration",
    dialogue: str = "",
    url: str = "http://127.0.0.1:8090",
) -> dict:
    """Orchestre le changement de zone : quitter, puis choisir et cliquer une direction.

    Le module reste le point d'entrée appelé par pilote.py. Il délègue d'abord
    la sortie de la zone à agent.quitterlazone, puis la navigation cardinale
    à agent.voyagerzone. Le succès du clic ne prouve pas à lui seul une
    transition de zone : les deux bilans sont conservés séparément.
    """
    from . import quitterlazone, voyagerzone

    if maximum < 1:
        raise ValueError("maximum doit être supérieur ou égal à 1")

    if ident is None:
        ident, _ = controle.trouver_fenetre(titre)

    print("[CHANGEMENT ZONE] Étape 1/2 : quitter la zone.", flush=True)
    bilan_sortie = quitterlazone.executer(
        titre=titre,
        ident=ident,
        maximum=maximum,
    )
    print(
        "[CHANGEMENT ZONE] Bilan quitterlazone : "
        + json.dumps(bilan_sortie, ensure_ascii=False),
        flush=True,
    )

    print("[CHANGEMENT ZONE] Étape 2/2 : voyager dans la direction de l'objectif.", flush=True)
    try:
        bilan_voyage = voyagerzone.executer(
            {"objectif": objectif, "dialogue": dialogue},
            titre=titre,
            url=url,
        )
    except (OSError, ValueError, RuntimeError) as erreur:
        bilan_voyage = {
            "action": "indetermine",
            "clique_effectue": False,
            "raison": f"voyagerzone n'a pas pu agir : {erreur}",
        }

    print(
        "[CHANGEMENT ZONE] Bilan voyagerzone : "
        + json.dumps(bilan_voyage, ensure_ascii=False),
        flush=True,
    )

    return {
        "succes": bool(bilan_voyage.get("clique_effectue")),
        "quitterlazone": bilan_sortie,
        "voyagerzone": bilan_voyage,
        "transition_confirmee": False,
    }

if __name__ == "__main__":
    bilan = executer()
    print("Bilan :", bilan)
