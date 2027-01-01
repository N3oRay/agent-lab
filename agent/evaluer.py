"""Évalue si l'exploration actuelle est suffisamment approfondie.

Ce module ne pilote pas Fallout. Il évalue l'exploration en cours
et décide si elle mérite de continuer ou si elle peut être terminée.
"""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from . import llm


@dataclass(frozen=True)
class Evaluation:
    continuer: bool
    raison: str
    confiance: float = 0.5


def valider(data: dict) -> Evaluation:
    """Valide strictement l'évaluation produite par le modèle."""

    if not isinstance(data, dict):
        raise ValueError("L'évaluation doit être un objet JSON")

    continuer = data.get("continuer")
    raison = data.get("raison")
    confiance = data.get("confiance", 0.5)

    if not isinstance(continuer, bool):
        raise ValueError("'continuer' doit être un booléen")

    if not isinstance(raison, str) or not raison.strip():
        raise ValueError("'raison' doit être une chaîne non vide")

    if isinstance(confiance, bool) or not isinstance(confiance, (int, float)):
        raise ValueError("'confiance' doit être un nombre entre 0 et 1")

    if not 0 <= confiance <= 1:
        raise ValueError("'confiance' doit être compris entre 0 et 1")

    return Evaluation(
        continuer=continuer,
        raison=raison.strip(),
        confiance=float(confiance),
    )


def evaluer(
    contexte: dict[str, Any],
    url: str = "http://127.0.0.1:8090",
    demander=llm.demander,
) -> Evaluation:
    """Demande au modèle si l'exploration doit continuer."""

    if not isinstance(contexte, dict):
        raise ValueError("Le contexte doit être un objet JSON")

    systeme = """
Tu es l'évaluateur d'un agent autonome qui explore Fallout.

TON RÔLE
Tu dois décider si l'exploration du monde doit continuer
ou si elle est suffisamment approfondie pour être terminée.

L'objectif prioritaire est la découverte et la compréhension
du monde, et non la réalisation rapide des quêtes.

L'exploration doit privilégier :
- la découverte des lieux ;
- la compréhension de la carte ;
- la rencontre des personnages ;
- les dialogues et les informations recueillies ;
- la découverte des bâtiments et des passages ;
- la recherche de nouvelles zones accessibles.

CRITÈRES D'ÉVALUATION

1. CARTE
Examine le nombre de cases visitées et la représentation de la carte.
Une carte largement inconnue indique que l'exploration doit continuer.

2. DÉCOUVERTES
Cherche les indices de lieux, bâtiments, passages ou zones encore
inexplorés.

3. PERSONNAGES
Prends en compte les personnages rencontrés et les possibilités
de dialogue ou de rencontre encore inconnues.

4. INFORMATIONS
Évalue la richesse des informations recueillies sur le monde,
ses habitants et ses lieux.

5. POSSIBILITÉS RESTANTES
Détermine si des découvertes supplémentaires semblent encore possibles.

RÈGLES DE DÉCISION IMPÉRATIVES

- Si la carte semble encore largement inconnue :
  continuer = true.

- Si des zones accessibles semblent encore inexplorées :
  continuer = true.

- Si des personnages ou des passages importants restent à découvrir :
  continuer = true.

- Si les informations disponibles ne permettent pas de conclure
  que l'exploration est suffisante :
  continuer = true.

- Ne décide jamais d'arrêter uniquement parce qu'un certain nombre
  de cases ont été visitées.

- Ne confonds jamais exploration suffisante et quête terminée.

- Ne considère pas une zone comme explorée simplement parce que
  l'agent a parcouru plusieurs fois les mêmes endroits.

- Tu dois être exigeant avant de déclarer l'exploration terminée.

COHÉRENCE OBLIGATOIRE

La valeur de "continuer" est la décision principale.

La justification doit impérativement être cohérente avec cette décision.

Si ta justification mentionne :
- des zones encore inexplorées ;
- des personnages encore à rencontrer ;
- des passages encore à découvrir ;
- des informations importantes encore manquantes ;
- ou toute autre raison de poursuivre ;

alors "continuer" doit obligatoirement être true.

Tu ne peux répondre false que si tu estimes que l'essentiel
des découvertes accessibles a été réalisé et que tu ne identifies
pas de raison importante de poursuivre.

En cas d'hésitation, réponds true.

FORMAT DE RÉPONSE

Réponds uniquement avec un objet JSON contenant :

{
  "continuer": true,
  "raison": "Justification cohérente avec la décision.",
  "confiance": 0.8
}

"continuer" :
- true : poursuivre l'exploration ;
- false : considérer l'exploration comme suffisamment approfondie.

"raison" :
- explique clairement les éléments qui justifient la décision ;
- ne contredis jamais la valeur de "continuer".

"confiance" :
- nombre compris entre 0 et 1.
"""

    demande = {
        "contexte": contexte,
        "question": (
            "À partir des informations fournies, l'exploration est-elle "
            "suffisamment approfondie pour être terminée ? "
            "Si des découvertes intéressantes restent possibles, "
            "l'agent doit continuer. En cas de doute, réponds true."
        ),
        "format_attendu": {
            "continuer": (
                "booléen : true pour continuer, "
                "false uniquement si l'exploration est suffisante"
            ),
            "raison": (
                "justification précise et cohérente avec la décision"
            ),
            "confiance": "nombre entre 0 et 1",
        },
    }

    brut = demander(
        url,
        [
            {"role": "system", "content": systeme},
            {
                "role": "user",
                "content": json.dumps(demande, ensure_ascii=False),
            },
        ],
        max_tokens=250,
        schema={
            "type": "object",
            "required": ["continuer", "raison", "confiance"],
            "additionalProperties": False,
            "properties": {
                "continuer": {"type": "boolean"},
                "raison": {"type": "string"},
                "confiance": {
                    "type": "number",
                    "minimum": 0,
                    "maximum": 1,
                },
            },
        },
    )

    try:
        data = json.loads(brut)
    except (json.JSONDecodeError, TypeError) as exc:
        raise ValueError(
            f"Réponse JSON invalide du modèle : {exc}"
        ) from exc

    return valider(data)


def main() -> int:
    parser = argparse.ArgumentParser(
        prog="python -m agent.evaluer"
    )

    parser.add_argument(
        "--contexte",
        type=Path,
        help="Fichier JSON de contexte (stdin si absent)",
    )

    parser.add_argument(
        "--url",
        default="http://127.0.0.1:8090",
    )

    args = parser.parse_args()

    try:
        brut = (
            args.contexte.read_text(encoding="utf-8")
            if args.contexte
            else sys.stdin.read()
        )

        contexte = json.loads(brut or "{}")
        resultat = evaluer(contexte, args.url)

    except (OSError, ValueError, json.JSONDecodeError, RuntimeError) as exc:
        print(
            f"Erreur évaluation : {exc}",
            file=sys.stderr,
        )
        return 1

    print(
        json.dumps(
            asdict(resultat),
            ensure_ascii=False,
            indent=2,
        )
    )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
