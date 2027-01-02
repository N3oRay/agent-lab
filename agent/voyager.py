"""Choisit une direction ou un lieu à rejoindre pour poursuivre un objectif.

Voyager décide de la destination stratégique ; il ne pilote pas le personnage.
L'exécution reste confiée à explorer et quitterlazone.
"""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from . import llm

DIRECTIONS = ("nord", "sud", "est", "ouest")
TYPES = ("direction", "lieu", "indetermine")


@dataclass(frozen=True)
class Voyage:
    objectif: str
    type: str
    direction: str = ""
    destination: str = ""
    cible: str = ""
    raison: str = ""
    confiance: float = 0.5

    @property
    def cap(self) -> str | None:
        """Cap directement transmissible à agent.explorer."""
        return self.direction if self.type == "direction" else None


def _texte(data: dict, cle: str, obligatoire: bool = False) -> str:
    valeur = data.get(cle, "")
    if not isinstance(valeur, str) or (obligatoire and not valeur.strip()):
        raise ValueError(f"Champ '{cle}' invalide ou manquant")
    return valeur.strip()


def valider(data: dict) -> Voyage:
    """Valide la réponse du modèle et empêche les destinations incohérentes."""
    if not isinstance(data, dict):
        raise ValueError("Le voyage doit être un objet JSON")

    objectif = _texte(data, "objectif", obligatoire=True)
    type_voyage = _texte(data, "type", obligatoire=True)
    direction = _texte(data, "direction")
    destination = _texte(data, "destination")
    cible = _texte(data, "cible")
    raison = _texte(data, "raison", obligatoire=True)
    confiance = data.get("confiance", 0.5)

    if type_voyage not in TYPES:
        raise ValueError(f"Type de voyage invalide : {type_voyage}")
    if isinstance(confiance, bool) or not isinstance(confiance, (int, float)):
        raise ValueError("'confiance' doit être un nombre entre 0 et 1")
    if not 0 <= confiance <= 1:
        raise ValueError("'confiance' doit être compris entre 0 et 1")

    if type_voyage == "direction":
        if direction not in DIRECTIONS:
            raise ValueError("Un voyage directionnel doit préciser nord, sud, est ou ouest")
        # Le modèle peut répéter le nom de la cible dans "destination".
        # En mode directionnel, seul le cap pilote l'exploration :
        # on neutralise donc ce champ plutôt que d'échouer inutilement.
        destination = ""
    elif type_voyage == "lieu":
        if not destination:
            raise ValueError("Un voyage vers un lieu doit préciser destination")
        if direction:
            raise ValueError("Un voyage vers un lieu ne doit pas définir de direction")
    elif direction or destination:
        raise ValueError("Un voyage indéterminé ne doit pas définir de destination")

    return Voyage(
        objectif=objectif,
        type=type_voyage,
        direction=direction,
        destination=destination,
        cible=cible,
        raison=raison,
        confiance=float(confiance),
    )


def decider(
    contexte: dict[str, Any],
    url: str = "http://127.0.0.1:8090",
    demander=llm.demander,
) -> Voyage:
    """Déduit la meilleure destination à partir de l'objectif et du contexte.

    Le contexte peut contenir un objectif, un dialogue, des lieux connus,
    la zone actuelle et l'historique des voyages.
    """
    if not isinstance(contexte, dict):
        raise ValueError("Le contexte doit être un objet JSON")

    systeme = """Tu es agent.voyager dans un jeu Fallout.
Tu choisis où aller pour poursuivre l'objectif, mais tu ne contrôles jamais
le personnage et ne déclenches aucun déplacement.

RÈGLES :
- Choisis type='direction' si l'objectif ou un dialogue indique un cap
  cardinal (nord, sud, est, ouest), notamment pour explorer une région inconnue.
- Choisis type='lieu' uniquement si une destination géographique connue est
  explicitement identifiable dans le contexte ou la liste des lieux connus.
- Un personnage recherché n'est pas automatiquement un lieu : par exemple,
  « trouver Aradesh (sud) » signifie cible='Aradesh', type='direction',
  direction='sud', destination=''. Le champ destination doit impérativement
  rester vide en mode directionnel ; le nom de la personne recherchée va
  uniquement dans cible.
- Si un lieu connu correspond clairement à l'objectif, privilégie ce lieu.
- Si aucune direction ni aucun lieu fiable n'est déterminable, choisis
  type='indetermine'. N'invente jamais une destination.
- La raison doit expliquer les indices utilisés. La confiance doit refléter
  la qualité réelle des indices.
Réponds uniquement en JSON avec objectif, type, direction, destination,
cible, raison, confiance. Les chaînes non pertinentes doivent être vides.
"""
    schema = {
        "type": "object",
        "required": ["objectif", "type", "direction", "destination", "cible", "raison", "confiance"],
        "properties": {
            "objectif": {"type": "string"},
            "type": {"type": "string", "enum": list(TYPES)},
            "direction": {"type": "string", "enum": ["", *DIRECTIONS]},
            "destination": {"type": "string"},
            "cible": {"type": "string"},
            "raison": {"type": "string"},
            "confiance": {"type": "number", "minimum": 0, "maximum": 1},
        },
    }
    brut = demander(
        url,
        [
            {"role": "system", "content": systeme},
            {"role": "user", "content": json.dumps(contexte, ensure_ascii=False)},
        ],
        max_tokens=250,
        schema=schema,
    )
    try:
        data = json.loads(brut)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Réponse JSON invalide du modèle : {exc}") from exc
    return valider(data)


def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m agent.voyager")
    parser.add_argument("--contexte", type=Path, help="Fichier JSON de contexte (stdin si absent)")
    parser.add_argument("--url", default="http://127.0.0.1:8090")
    args = parser.parse_args()
    try:
        brut = args.contexte.read_text(encoding="utf-8") if args.contexte else sys.stdin.read()
        voyage = decider(json.loads(brut or "{}"), args.url)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"Erreur voyage : {exc}", file=sys.stderr)
        return 1
    print(json.dumps(asdict(voyage), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
