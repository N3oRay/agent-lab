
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
) -> dict:
    """Effectue des double-clics progressivement plus éloignés."""

    if maximum < 1:
        raise ValueError("maximum doit être supérieur ou égal à 1")

    if ident is None:
        ident, _ = controle.trouver_fenetre(titre)

    controle.activer(ident)

    etat = charger()
    tentatives_session = 0

    print(
        f"[CHANGEMENT ZONE] niveau={etat['niveau'] + 1} "
        f"direction={etat['direction']}",
        flush=True,
    )

    for _ in range(maximum):
        verifier_fenetre(ident)

        zone, brut, mode_actuel = recentrer(ident, titre)

        if mode_actuel != "exploration":
            return {
                "succes": False,
                "raison": f"mode non géré : {mode_actuel}",
                "tentatives": tentatives_session,
                "niveau": etat["niveau"] + 1,
            }

        direction, cible = prochaine_tentative(etat)

        print(
            f"[CHANGEMENT ZONE] "
            f"niveau={etat['niveau'] + 1}/{len(NIVEAUX)} "
            f"direction={direction} cible={cible}",
            flush=True,
        )

        verifier_fenetre(ident)

        # Important : cadre calculé sur la capture brute,
        # et non sur l'image normalisée.
        boite = cadre(brut)

        doubleclick.executer(cible, ident, zone, boite)

        tentatives_session += 1

        # On mémorise immédiatement la tentative pour ne pas
        # recommencer la même direction au prochain déclenchement.
        avancer(etat)

        time.sleep(PAUSE_DEPLACEMENT)

        _, _, nouveau_mode = observer(titre)

        if nouveau_mode != "exploration":
            print(
                f"[CHANGEMENT ZONE] Mode détecté après le clic : "
                f"{nouveau_mode}. Changement de zone non confirmé.",
                flush=True,
            )

            return {
                "succes": False,
                "raison": f"mode après déplacement : {nouveau_mode}",
                "tentatives": tentatives_session,
                "niveau": etat["niveau"] + 1,
            }

    return {
        "succes": False,
        "raison": "déplacements effectués, changement de zone non confirmé",
        "tentatives": tentatives_session,
        "niveau": etat["niveau"] + 1,
        "direction": etat["direction"],
        "total_tentatives": etat["tentatives"],
    }


if __name__ == "__main__":
    bilan = executer()
    print("Bilan :", bilan)
