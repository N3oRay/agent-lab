"""Choisit une direction cardinale pour le clic sur la carte Fallout.

Ce module décide uniquement du cap. Le contrôleur d'interface est responsable
du clic physique sur la flèche correspondante.
"""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from . import llm
from .voyager import cap_explicite, cap_soutenu

DIRECTIONS = ("nord", "sud", "est", "ouest")
ACTIONS = ("direction", "indetermine")


@dataclass(frozen=True)
class DecisionVoyagerZone:
    action: str
    direction: str = ""
    raison: str = ""
    confiance: float = 0.5

    def vers_dict(self) -> dict[str, Any]:
        resultat: dict[str, Any] = {"action": self.action}
        if self.action == "direction":
            resultat["direction"] = self.direction
        resultat["raison"] = self.raison
        resultat["confiance"] = self.confiance
        return resultat


def _texte(data: dict, cle: str, obligatoire: bool = False) -> str:
    valeur = data.get(cle, "")
    if not isinstance(valeur, str) or (obligatoire and not valeur.strip()):
        raise ValueError(f"Champ '{cle}' invalide ou manquant")
    return valeur.strip()


def valider(data: dict) -> DecisionVoyagerZone:
    """Valide une décision de direction cardinale."""
    if not isinstance(data, dict):
        raise ValueError("La décision doit être un objet JSON")

    action = _texte(data, "action", obligatoire=True)
    direction = _texte(data, "direction")
    raison = _texte(data, "raison", obligatoire=True)
    confiance = data.get("confiance", 0.5)

    if action not in ACTIONS:
        raise ValueError(f"Action invalide : {action}")
    if isinstance(confiance, bool) or not isinstance(confiance, (int, float)):
        raise ValueError("'confiance' doit être un nombre entre 0 et 1")
    if not 0 <= confiance <= 1:
        raise ValueError("'confiance' doit être compris entre 0 et 1")

    if action == "direction" and direction not in DIRECTIONS:
        raise ValueError("Une action direction doit préciser nord, sud, est ou ouest")
    if action == "indetermine" and direction:
        raise ValueError("Une action indéterminée ne doit pas définir de direction")

    return DecisionVoyagerZone(
        action=action,
        direction=direction if action == "direction" else "",
        raison=raison,
        confiance=float(confiance),
    )


def decider(
    contexte: dict[str, Any],
    url: str = "http://127.0.0.1:8090",
    demander=llm.demander,
) -> DecisionVoyagerZone:
    """Choisit un cap uniquement à partir de l'objectif et du dialogue."""
    if not isinstance(contexte, dict):
        raise ValueError("Le contexte doit être un objet JSON")

    objectif = _texte(contexte, "objectif", obligatoire=True)
    dialogue = _texte(contexte, "dialogue")
    entree = {"objectif": objectif, "dialogue": dialogue}

    systeme = """Tu es agent.voyagerzone dans un jeu Fallout.
Ton unique tâche est de choisir un déplacement cardinal sur la carte.
Le contrôleur traduira la direction en clic sur la flèche correspondante :
nord = haut, sud = bas, est = droite, ouest = gauche.

Tu ne cliques pas toi-même et tu ne choisis jamais une destination dans une liste.
Choisis action « direction » uniquement si l'objectif ou le dialogue donne
un indice suffisamment clair pour aller au nord, sud, est ou ouest.
Sinon, choisis action « indetermine » et n'invente aucune direction.

Réponds uniquement en JSON avec action, direction, raison et confiance.
Pour action « indetermine », direction doit être vide.
La confiance est un nombre entre 0 et 1.
"""
    schema = {
        "type": "object",
        "required": ["action", "direction", "raison", "confiance"],
        "properties": {
            "action": {"type": "string", "enum": list(ACTIONS)},
            "direction": {"type": "string", "enum": ["", *DIRECTIONS]},
            "raison": {"type": "string"},
            "confiance": {"type": "number", "minimum": 0, "maximum": 1},
        },
    }
    texte = f"{objectif}\n{dialogue}"
    sur = cap_explicite(texte)
    repli = {"action": "direction", "direction": sur,
             "raison": "cap écrit dans l'objectif ou le dialogue", "confiance": 1.0}
    try:
        brut = demander(
        url,
        [
            {"role": "system", "content": systeme},
            {"role": "user", "content": json.dumps(entree, ensure_ascii=False)},
        ],
        max_tokens=160,
        schema=schema,
        )
        choix = valider(json.loads(brut))
    except (OSError, ValueError) as exc:
        if sur:  # pas besoin du modèle quand le cap est écrit
            return valider(repli)
        if isinstance(exc, json.JSONDecodeError):
            raise ValueError(f"Réponse JSON invalide du modèle : {exc}") from exc
        raise
    if sur and choix.direction != sur:
        return valider(repli)
    if choix.direction and not cap_soutenu(choix.direction, texte):
        return valider({"action": "indetermine", "direction": "", "confiance": 0.0,
                        "raison": f"cap « {choix.direction} » absent du texte"})
    return choix


def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m agent.voyagerzone")
    parser.add_argument("--contexte", type=Path, help="Fichier JSON de contexte (stdin si absent)")
    parser.add_argument("--url", default="http://127.0.0.1:8090")
    args = parser.parse_args()
    try:
        brut = args.contexte.read_text(encoding="utf-8") if args.contexte else sys.stdin.read()
        decision = decider(json.loads(brut or "{}"), args.url)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"Erreur voyagerzone : {exc}", file=sys.stderr)
        return 1
    print(json.dumps(decision.vers_dict(), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
