"""Interprète un objectif et choisit une direction ou un lieu.

Voyager ne pilote pas le personnage. Il transmet une décision stratégique
à explorer ou à l'agent chargé des déplacements.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass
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

    def vers_dict(self) -> dict[str, Any]:
        """N'expose que les champs utiles au type de voyage choisi."""
        resultat: dict[str, Any] = {
            "objectif": self.objectif,
            "type": self.type,
            "raison": self.raison,
            "confiance": self.confiance,
        }
        if self.type == "direction":
            resultat["direction"] = self.direction
            if self.cible:
                resultat["cible"] = self.cible
        elif self.type == "lieu":
            resultat["destination"] = self.destination
        return resultat


_CAPS = {"nord": "nord", "north": "nord", "sud": "sud", "south": "sud",
         "est": "est", "east": "est", "ouest": "ouest", "west": "ouest"}
_EXPLICITE = re.compile(
    r"\b(?:au|vers le|direction|plein) (nord|sud|est|ouest)\b"
    r"|(?:à|vers) l['’](est|ouest)\b"
    r"|\b(?:to the|due|head) (north|south|east|west)\b"
    r"|\b(north|south|east|west) of\b", re.IGNORECASE)
_EVOQUE = re.compile(r"\b(nord|sud|ouest|north|south|east|west)\b", re.IGNORECASE)


def _caps(texte: str) -> set[str]:
    return {_CAPS[next(g for g in m.groups() if g).lower()]
            for m in _EXPLICITE.finditer(texte)}


def cap_explicite(texte: str) -> str | None:
    """Le cap donné par le texte, s'il n'y en a qu'un."""
    caps = _caps(texte)
    return caps.pop() if len(caps) == 1 else None


def cap_soutenu(direction: str, texte: str) -> bool:
    """Le texte évoque-t-il la direction proposée par le modèle ?"""
    return direction in _caps(texte) | {_CAPS[m.lower()] for m in _EVOQUE.findall(texte)}


def _texte(data: dict, cle: str, obligatoire: bool = False) -> str:
    valeur = data.get(cle, "")
    if not isinstance(valeur, str) or (obligatoire and not valeur.strip()):
        raise ValueError(f"Champ '{cle}' invalide ou manquant")
    return valeur.strip()


def valider(data: dict) -> Voyage:
    """Valide et normalise la décision du modèle."""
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
        # La direction suffit : la cible recherchée reste distincte du lieu.
        destination = ""
    elif type_voyage == "lieu":
        if not destination:
            raise ValueError("Un voyage vers un lieu doit préciser destination")
        if direction:
            raise ValueError("Un voyage vers un lieu ne doit pas définir de direction")
        cible = ""
    else:
        if direction or destination:
            raise ValueError("Un voyage indéterminé ne doit pas définir de destination")
        cible = ""

    return Voyage(
        objectif=objectif,
        type=type_voyage,
        direction=direction if type_voyage == "direction" else "",
        destination=destination if type_voyage == "lieu" else "",
        cible=cible,
        raison=raison,
        confiance=float(confiance),
    )


def decider(
    contexte: dict[str, Any],
    url: str = "http://127.0.0.1:8090",
    demander=llm.demander,
) -> Voyage:
    """Décide à partir de l'objectif et du dialogue, sans carte ni liste de lieux."""
    if not isinstance(contexte, dict):
        raise ValueError("Le contexte doit être un objet JSON")

    objectif = _texte(contexte, "objectif", obligatoire=True)
    dialogue = _texte(contexte, "dialogue")
    entree = {"objectif": objectif, "dialogue": dialogue}

    systeme = """Tu es agent.voyager dans un jeu Fallout.
Tu interprètes l'objectif et le dialogue pour choisir la prochaine destination.
Tu ne contrôles jamais le personnage et ne déclenches aucun déplacement.

Tu ne reçois volontairement ni carte, ni zone actuelle, ni liste de lieux connus.
N'invente donc jamais qu'un lieu est connu ou accessible.

Choisis exactement l'un de ces types :
- direction : un dialogue ou l'objectif indique clairement nord, sud, est ou ouest.
  Renseigne direction et, si une personne est recherchée, cible.
  N'ajoute PAS de champ destination pour ce type.
- lieu : l'objectif ou le dialogue nomme explicitement une destination géographique.
  Renseigne destination. N'ajoute pas de direction.
- indetermine : aucun cap ni lieu géographique explicite n'est donné.

Exemple : objectif « trouver Aradesh », dialogue « Aradesh se trouve au sud »
=> type « direction », direction « sud », cible « Aradesh ».

Réponds uniquement en JSON avec objectif, type, direction, cible, raison et confiance.
Ajoute destination uniquement si type vaut « lieu ».
Les champs textuels inutiles doivent être omis ou vides.
La confiance est un nombre entre 0 et 1.
"""
    schema = {
        "type": "object",
        "required": ["objectif", "type", "direction", "cible", "raison", "confiance"],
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
    texte = f"{objectif}\n{dialogue}"
    sur = cap_explicite(texte)
    repli = {"objectif": objectif, "type": "direction", "direction": sur,
             "raison": "cap écrit dans l'objectif ou le dialogue", "confiance": 1.0}
    try:
        brut = demander(
        url,
        [
            {"role": "system", "content": systeme},
            {"role": "user", "content": json.dumps(entree, ensure_ascii=False)},
        ],
        max_tokens=200,
        schema=schema,
        )
        voyage = valider(json.loads(brut))
    except (OSError, ValueError) as exc:
        if sur:  # pas besoin du modèle quand le cap est écrit
            return valider(repli)
        if isinstance(exc, json.JSONDecodeError):
            raise ValueError(f"Réponse JSON invalide du modèle : {exc}") from exc
        raise
    if sur and voyage.cap != sur and voyage.type != "lieu":
        return valider({**repli, "cible": voyage.cible})
    if voyage.cap and not cap_soutenu(voyage.cap, texte):
        return valider({"objectif": objectif, "type": "indetermine", "confiance": 0.0,
                        "raison": f"cap « {voyage.cap} » absent du texte"})
    return voyage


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
    print(json.dumps(voyage.vers_dict(), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
