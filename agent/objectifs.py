"""Objectifs tirés des dialogues : qui aller voir, et dans quelle direction."""
import argparse
import json
import re
from pathlib import Path

FICHIER = Path(__file__).resolve().parent.parent / "data" / "objectifs.json"
CAPS = {"north": "nord", "south": "sud", "east": "est", "west": "ouest"}


def extraire(replique: str) -> dict | None:
    """« You should speak to Aradesh … the building to the south. »"""
    qui = re.search(r"(?:speak|talk) (?:to|with) ([A-Z][a-z]+)", replique)
    if not qui:
        return None
    cap = re.search(r"\bto the (north|south|east|west)\b", replique)
    return {"qui": qui.group(1), "direction": CAPS[cap.group(1)] if cap else None}


def charger(fichier: Path = FICHIER) -> list[dict]:
    try:
        return json.loads(fichier.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []


def ajouter(qui: str, direction: str | None, fichier: Path = FICHIER):
    buts = charger(fichier)
    ancien = next((b for b in buts if b["qui"] == qui), None)
    if ancien:
        ancien["direction"] = direction or ancien["direction"]
    else:
        buts.append({"qui": qui, "direction": direction})
    fichier.parent.mkdir(parents=True, exist_ok=True)
    fichier.write_text(json.dumps(buts, ensure_ascii=False, indent=2), encoding="utf-8")


def actif(connus: dict, fichier: Path = FICHIER) -> dict | None:
    """Le premier objectif dont la personne n'a pas encore été rencontrée."""
    return next((b for b in charger(fichier)
                 if not connus.get(b["qui"], {}).get("parle")), None)


def main():
    p = argparse.ArgumentParser(prog="agent.objectifs")
    sous = p.add_subparsers(dest="commande")
    a = sous.add_parser("ajouter")
    a.add_argument("qui")
    a.add_argument("direction", choices=list(CAPS.values()))
    args = p.parse_args()
    if args.commande == "ajouter":
        ajouter(args.qui, args.direction)
    print(json.dumps(charger(), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
