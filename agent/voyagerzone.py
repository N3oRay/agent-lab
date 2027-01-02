"""Décide et exécute un déplacement cardinal sur la carte Fallout."""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from PIL import Image

from . import controle, llm, jouer
from .perception import mode, normaliser

DIRECTIONS = ("nord", "sud", "est", "ouest")
ACTIONS = ("clique", "indetermine")
ACTIONS_JEU = {
    "nord": "cliquer_haut",
    "sud": "cliquer_bas",
    "est": "cliquer_droite",
    "ouest": "cliquer_gauche",
}


@dataclass(frozen=True)
class DecisionVoyagerZone:
    action: str
    direction: str = ""
    raison: str = ""
    confiance: float = 0.5

    def vers_dict(self) -> dict[str, Any]:
        resultat: dict[str, Any] = {"action": self.action}
        if self.action == "clique":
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
    """Valide une action de clic dans une direction cardinale."""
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

    if action == "clique" and direction not in DIRECTIONS:
        raise ValueError("Une action clique doit préciser nord, sud, est ou ouest")
    if action == "indetermine" and direction:
        raise ValueError("Une action indéterminée ne doit pas définir de direction")

    return DecisionVoyagerZone(
        action=action,
        direction=direction if action == "clique" else "",
        raison=raison,
        confiance=float(confiance),
    )


def decider(
    contexte: dict[str, Any],
    url: str = "http://127.0.0.1:8090",
    demander=llm.demander,
) -> DecisionVoyagerZone:
    """Choisit une direction à partir de l'objectif et du dialogue."""
    if not isinstance(contexte, dict):
        raise ValueError("Le contexte doit être un objet JSON")

    entree = {
        "objectif": _texte(contexte, "objectif", obligatoire=True),
        "dialogue": _texte(contexte, "dialogue"),
    }

    systeme = """Tu es agent.voyagerzone dans un jeu Fallout.
Tu dois choisir un déplacement cardinal et demander son exécution par un clic.
Correspondances : nord = flèche haut, sud = flèche bas,
est = flèche droite, ouest = flèche gauche.
Ne choisis jamais une destination dans une liste.
Choisis action « clique » seulement si l'objectif ou le dialogue donne
un indice suffisamment clair pour une direction cardinale.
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
    brut = demander(
        url,
        [
            {"role": "system", "content": systeme},
            {"role": "user", "content": json.dumps(entree, ensure_ascii=False)},
        ],
        max_tokens=160,
        schema=schema,
    )
    try:
        data = json.loads(brut)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Réponse JSON invalide du modèle : {exc}") from exc
    return valider(data)


def executer(
    contexte: dict[str, Any],
    titre: str = "FALLOUT",
    url: str = "http://127.0.0.1:8090",
    demander=llm.demander,
) -> dict[str, Any]:
    """Décide puis effectue le clic dans Fallout si une direction est claire."""
    decision = decider(contexte, url=url, demander=demander)
    resultat = decision.vers_dict()

    if decision.action == "indetermine":
        resultat["clique_effectue"] = False
        return resultat

    ident, _ = controle.trouver_fenetre(titre)
    controle.activer(ident)
    _, zone = controle.trouver_fenetre(titre)

    chemin = controle.capturer(zone, "voyagerzone_avant")
    with Image.open(chemin) as capture:
        etat = mode(normaliser(capture))

    if etat != "exploration":
        raise RuntimeError(
            f"Clic annulé : Fallout est en mode « {etat} », pas en exploration."
        )

    action_jeu = ACTIONS_JEU[decision.direction]
    if controle.xdotool("getactivewindow") != ident:
        raise RuntimeError("Fallout n'est plus au premier plan : clic annulé.")

    resultat["clique_effectue"] = bool(jouer.agir(action_jeu, ident, zone))
    return resultat


def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m agent.voyagerzone")
    parser.add_argument("--contexte", type=Path, help="Fichier JSON de contexte (stdin si absent)")
    parser.add_argument("--url", default="http://127.0.0.1:8090")
    parser.add_argument("--titre", default="FALLOUT")
    args = parser.parse_args()
    try:
        brut = args.contexte.read_text(encoding="utf-8") if args.contexte else sys.stdin.read()
        resultat = executer(json.loads(brut or "{}"), titre=args.titre, url=args.url)
    except (OSError, ValueError, RuntimeError, json.JSONDecodeError) as exc:
        print(f"Erreur voyagerzone : {exc}", file=sys.stderr)
        return 1
    print(json.dumps(resultat, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
