"""Arbitre central : choisit la prochaine action de l'agent à partir du contexte.

Ce module ne pilote pas directement Fallout. Il transforme les observations,
les objectifs et les actions disponibles en une décision validée du modèle.
"""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from . import llm

ACTIONS = ("observe", "move", "talk", "attack", "explore")
TONS = ("polite", "neutral", "hostile")


@dataclass(frozen=True)
class Decision:
    action: str
    objectif: str
    raison: str
    cible: str = ""
    destination: str = ""
    ton: str = "neutral"
    confiance: float = 0.5


def _texte(data: dict, cle: str, obligatoire: bool = True) -> str:
    valeur = data.get(cle, "")
    if not isinstance(valeur, str) or (obligatoire and not valeur.strip()):
        raise ValueError(f"Champ '{cle}' invalide ou manquant")
    return valeur.strip()


def valider(data: dict, actions_disponibles: list[str] | None = None) -> Decision:
    """Valide strictement la décision produite par le modèle."""
    if not isinstance(data, dict):
        raise ValueError("La décision doit être un objet JSON")

    action = _texte(data, "action")
    autorisees = set(actions_disponibles or ACTIONS)
    if action not in ACTIONS or action not in autorisees:
        raise ValueError(f"Action non autorisée : {action}")

    objectif = _texte(data, "objectif")
    raison = _texte(data, "raison")
    cible = _texte(data, "cible", obligatoire=False)
    destination = _texte(data, "destination", obligatoire=False)
    ton = data.get("ton", "neutral")
    confiance = data.get("confiance", 0.5)

    if ton not in TONS:
        raise ValueError(f"Ton invalide : {ton}")
    if isinstance(confiance, bool) or not isinstance(confiance, (int, float)):
        raise ValueError("'confiance' doit être un nombre entre 0 et 1")
    if not 0 <= confiance <= 1:
        raise ValueError("'confiance' doit être compris entre 0 et 1")

    if action == "move" and not destination:
        raise ValueError("Un déplacement doit avoir une destination explicite")
    if action in ("talk", "attack") and not cible:
        raise ValueError(f"L'action '{action}' doit désigner une cible")
    if action == "explore" and not objectif:
        raise ValueError("L'exploration doit préciser ce qu'elle cherche")

    return Decision(action, objectif, raison, cible, destination, ton, float(confiance))


def decider(
    contexte: dict[str, Any],
    url: str = "http://127.0.0.1:8090",
    actions_disponibles: list[str] | None = None,
    demander=llm.demander,
) -> Decision:
    """Demande au modèle d'arbitrer la prochaine action.

    Le contexte devrait contenir notamment : mode du jeu, observations,
    personnages visibles, dialogue courant, objectifs connus, historique,
    état de l'arme et derniers résultats d'action.
    """
    if not isinstance(contexte, dict):
        raise ValueError("Le contexte doit être un objet JSON")

    autorisees = list(actions_disponibles or ACTIONS)
    if not autorisees or any(a not in ACTIONS for a in autorisees):
        raise ValueError("Liste d'actions disponibles invalide")

    systeme = """Tu es le décideur d'un agent autonome qui joue à Fallout.
Tu arbitres la prochaine action à partir des seules informations du contexte.
Tu dois choisir exactement une action parmi les actions_disponibles.

RÈGLES DE DÉCISION :
- observe : examen complet des alentours. À choisir si observation_proche
  signale un personnage ou un objet qui mérite d'en savoir plus ; sinon,
  poursuivre la routine (explore, move ou talk).
- move : rejoindre une destination concrète liée à un objectif identifié.
- talk : engager ou poursuivre une conversation avec une cible identifiée.
- attack : attaquer uniquement si les éléments observés justifient le combat.
- explore : rechercher de nouveaux personnages, lieux ou objectifs si aucun
  objectif concret prioritaire n'est disponible.
- Ne propose jamais un déplacement sans destination et sans objectif.
- Ne prétends pas qu'une action a réussi : tu proposes seulement la prochaine action.
- Tiens compte de l'historique pour éviter de répéter une action sans effet.
- Si un dialogue est déjà ouvert, privilégie talk tant qu'il peut progresser
  et renseigne cible avec "interlocuteur courant".
- Si une conversation doit être engagée et que l'arme est sortie, le rangement
  de l'arme devra être demandé dans la raison ou l'objectif ; l'orchestrateur
  devra le faire avant l'approche.
- Le ton décrit le ton à adopter pour une éventuelle réponse : polite, neutral
  ou hostile. Reste prudent et ne choisis hostile que si le contexte le justifie.

Réponds uniquement par un objet JSON avec les champs :
action, objectif, raison, cible, destination, ton, confiance.
Les champs cible et destination peuvent être des chaînes vides si non pertinents.
"""
    demande = {
        "contexte": contexte,
        "actions_disponibles": autorisees,
        "format_attendu": {
            "action": "une action autorisée",
            "objectif": "objectif concret poursuivi",
            "raison": "justification fondée sur le contexte",
            "cible": "personnage ou ennemi, sinon chaîne vide",
            "destination": "lieu ou point à rejoindre, sinon chaîne vide",
            "ton": "polite, neutral ou hostile",
            "confiance": "nombre entre 0 et 1",
        },
    }
    brut = demander(
        url,
        [
            {"role": "system", "content": systeme},
            {"role": "user", "content": json.dumps(demande, ensure_ascii=False)},
        ],
        max_tokens=300,
        schema={
            "type": "object",
            "required": ["action", "objectif", "raison", "cible", "destination", "ton", "confiance"],
            "properties": {
                "action": {"type": "string", "enum": autorisees},
                "objectif": {"type": "string"},
                "raison": {"type": "string"},
                "cible": {"type": "string"},
                "destination": {"type": "string"},
                "ton": {"type": "string", "enum": list(TONS)},
                "confiance": {"type": "number", "minimum": 0, "maximum": 1},
            },
        },
    )
    try:
        data = json.loads(brut)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Réponse JSON invalide du modèle : {exc}") from exc
    return valider(data, autorisees)


def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m agent.decision")
    parser.add_argument("--contexte", type=Path, help="Fichier JSON de contexte (stdin si absent)")
    parser.add_argument("--url", default="http://127.0.0.1:8090")
    parser.add_argument("--actions", nargs="+", choices=ACTIONS, default=list(ACTIONS))
    args = parser.parse_args()

    try:
        brut = args.contexte.read_text(encoding="utf-8") if args.contexte else sys.stdin.read()
        contexte = json.loads(brut or "{}")
        decision = decider(contexte, args.url, args.actions)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"Erreur décision : {exc}", file=sys.stderr)
        return 1

    print(json.dumps(asdict(decision), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
