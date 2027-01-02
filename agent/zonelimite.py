"""Orchestre le franchissement de limite d'une zone Fallout.

Contrairement à changementzone, cet agent ne gère pas les déplacements
progressifs vers la sortie. Il délègue la sortie à quitterlazone, puis le
choix du déplacement cardinal à voyagerzone.
"""
from __future__ import annotations

import json

from . import quitterlazone, voyagerzone


def executer(
    titre: str = "FALLOUT",
    ident: str | None = None,
    maximum: int = 8,
    objectif: str = "continuer l'exploration",
    dialogue: str = "",
    url: str = "http://127.0.0.1:8090",
) -> dict:
    """Tente de quitter la zone puis de poursuivre dans la direction indiquée."""
    if maximum < 1:
        raise ValueError("maximum doit être supérieur ou égal à 1")

    print("[ZONE LIMITE] Étape 1/2 : quitter la zone.", flush=True)
    bilan_sortie = quitterlazone.executer(
        titre=titre,
        ident=ident,
        maximum=maximum,
    )
    print(
        "[ZONE LIMITE] Bilan quitterlazone : "
        + json.dumps(bilan_sortie, ensure_ascii=False),
        flush=True,
    )

    print("[ZONE LIMITE] Étape 2/2 : choisir la direction de franchissement.", flush=True)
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
        "[ZONE LIMITE] Bilan voyagerzone : "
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
