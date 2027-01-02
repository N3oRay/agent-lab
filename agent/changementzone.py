
"""Déplacement forcé pour tenter de rejoindre une autre zone de Fallout.

Le module effectue des double-clics dans des directions progressivement
plus éloignées du personnage. Les tentatives sont mémorisées afin de ne
pas recommencer systématiquement le même parcours.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

from PIL import Image

from . import controle
from .agents import doubleclick
from .jouer import CIBLES
from .perception import mode, normaliser


RACINE = Path(__file__).resolve().parent.parent
FICHIER = RACINE / "data" / "changementzone.json"

# Centre de l'écran de jeu après recentrage avec Home.
CENTRE = (320, 190)

# Directions de déplacement, du plus proche au plus éloigné.
DIRECTIONS = (
    "cliquer_haut",
    "cliquer_bas",
    "cliquer_gauche",
    "cliquer_droite",
    "cliquer_haut_gauche",
    "cliquer_haut_droite",
    "cliquer_bas_gauche",
    "cliquer_bas_droite",
)

# Distances successives depuis le personnage.
NIVEAUX = (0.55, 0.75, 0.90, 1.0)

PAUSE_DEPLACEMENT = 1.5


def charger() -> dict:
    """Charge la progression des tentatives."""
    if not FICHIER.exists():
        return {"niveau": 0, "direction": 0, "tentatives": 0}

    try:
        data = json.loads(FICHIER.read_text(encoding="utf-8"))

        return {
            "niveau": max(0, int(data.get("niveau", 0))),
            "direction": max(0, int(data.get("direction", 0))),
            "tentatives": max(0, int(data.get("tentatives", 0))),
        }
    except (OSError, ValueError, TypeError):
        return {"niveau": 0, "direction": 0, "tentatives": 0}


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
    """Vérifie que Fallout est toujours au premier plan."""
    if controle.xdotool("getactivewindow") != ident:
        raise RuntimeError("Fallout n'est plus actif.")


def observer(titre: str):
    """Capture l'écran et retourne son mode actuel."""
    _, zone = controle.trouver_fenetre(titre)

    chemin = controle.capturer(zone, "changementzone")

    with Image.open(chemin) as image:
        capture = normaliser(image.copy())

    return zone, capture, mode(capture)


def recentrer(ident: str, titre: str):
    """Recentre la vue sur le personnage."""
    verifier_fenetre(ident)

    controle.xdotool("keydown", "Home")
    time.sleep(0.1)
    controle.xdotool("keyup", "Home")

    time.sleep(1)

    return observer(titre)


def destination(direction: str, niveau: int) -> tuple[int, int]:
    """Calcule une destination de plus en plus éloignée du personnage."""
    cible = CIBLES[direction]
    facteur = NIVEAUX[min(niveau, len(NIVEAUX) - 1)]

    x = round(CENTRE[0] + (cible[0] - CENTRE[0]) * facteur)
    y = round(CENTRE[1] + (cible[1] - CENTRE[1]) * facteur)

    return x, y


def prochaine_tentative(etat: dict) -> tuple[str, tuple[int, int]]:
    """Retourne la prochaine direction et sa distance."""
    niveau = min(etat["niveau"], len(NIVEAUX) - 1)
    direction = etat["direction"] % len(DIRECTIONS)

    nom = DIRECTIONS[direction]
    cible = destination(nom, niveau)

    return nom, cible


def avancer(etat: dict) -> None:
    """Passe à la prochaine direction ou au niveau de distance suivant."""
    etat["direction"] += 1

    if etat["direction"] >= len(DIRECTIONS):
        etat["direction"] = 0
        etat["niveau"] += 1

    if etat["niveau"] >= len(NIVEAUX):
        etat["niveau"] = len(NIVEAUX) - 1

    etat["tentatives"] += 1
    enregistrer(etat)


def executer(
    titre: str = "FALLOUT",
    ident: str | None = None,
    maximum: int = 8,
) -> dict:
    """Tente de rejoindre une autre zone par des double-clics éloignés.

    Args:
        titre: titre de la fenêtre Fallout.
        ident: identifiant de la fenêtre déjà détectée.
        maximum: nombre maximal de double-clics pour cet appel.

    Returns:
        Bilan des tentatives et état de progression.
    """
    if maximum < 1:
        raise ValueError("maximum doit être supérieur ou égal à 1")

    if ident is None:
        ident, _ = controle.trouver_fenetre(titre)

    controle.activer(ident)

    etat = charger()
    tentatives_session = 0

    print(
        f"[CHANGEMENT ZONE] niveau={etat['niveau']} "
        f"direction={etat['direction']}",
        flush=True,
    )

    for _ in range(maximum):
        verifier_fenetre(ident)

        zone, image, mode_actuel = recentrer(ident, titre)

        if mode_actuel == "combat":
            return {
                "succes": False,
                "raison": "combat engagé",
                "tentatives": tentatives_session,
            }

        if mode_actuel != "exploration":
            return {
                "succes": False,
                "raison": f"mode non géré : {mode_actuel}",
                "tentatives": tentatives_session,
            }

        direction, cible = prochaine_tentative(etat)

        print(
            f"[CHANGEMENT ZONE] niveau={etat['niveau'] + 1} "
            f"direction={direction} cible={cible}",
            flush=True,
        )

        verifier_fenetre(ident)

        boite = controle.cadre(image) if hasattr(controle, "cadre") else None

        if boite is None:
            from .perception import cadre
            boite = cadre(image)

        doubleclick.executer(cible, ident, zone, boite)

        tentatives_session += 1

        # Laisser le temps au personnage de marcher.
        time.sleep(PAUSE_DEPLACEMENT)

        _, apres, nouveau_mode = observer(titre)

        if nouveau_mode != "exploration":
            return {
                "succes": True,
                "raison": f"changement de mode : {nouveau_mode}",
                "tentatives": tentatives_session,
            }

        avancer(etat)

    return {
        "succes": False,
        "raison": "aucun changement de zone confirmé",
        "tentatives": tentatives_session,
        "niveau": etat["niveau"],
        "direction": etat["direction"],
    }


if __name__ == "__main__":
    bilan = executer()
    print("Bilan :", bilan)
