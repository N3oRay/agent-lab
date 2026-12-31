"""Qui est visible, dans quelle direction, et à qui l'agent a déjà parlé."""
import json
import math
import re
from pathlib import Path

FICHIER = Path(__file__).resolve().parent.parent / "data" / "rencontres.json"
ESSAIS_MAXIMUM = 2
PERSONNAGE = (320, 190)  # après la touche Début
DIRECTIONS = ("est", "sud-est", "sud", "sud-ouest", "ouest", "nord-ouest", "nord", "nord-est")


def nom_personne(phrase: str) -> str | None:
    """« You see Katrina. » nomme quelqu'un ; « You see: Wall. » est un objet."""
    m = re.match(r"You see ([A-Z][A-Za-z'-]+)", phrase)
    return m.group(1) if m and m.group(1) != "Yourself" else None


def situer(point: tuple[int, int]) -> dict:
    dx, dy = point[0] - PERSONNAGE[0], point[1] - PERSONNAGE[1]
    secteur = round(math.atan2(dy, dx) / (math.pi / 4)) % 8
    return {"direction": DIRECTIONS[secteur],
            "distance": "proche" if math.hypot(dx, dy) <= 90 else "plus loin"}


def charger(fichier: Path = FICHIER) -> dict:
    try:
        return json.loads(fichier.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def noter(nom: str, fichier: Path = FICHIER, **champs):
    connus = charger(fichier)
    connus.setdefault(nom, {"parle": False, "essais": 0}).update(champs)
    fichier.parent.mkdir(parents=True, exist_ok=True)
    fichier.write_text(json.dumps(connus, ensure_ascii=False, indent=2), encoding="utf-8")


def visibles(vus: list) -> list[dict]:
    """À partir des survols (vue, x, y, phrase) : les personnes présentes."""
    trouves = {}
    for _, x, y, phrase in vus:
        nom = nom_personne(phrase)
        if nom:
            trouves[nom] = {"nom": nom, "point": (x, y), **situer((x, y))}
    return list(trouves.values())


def a_aborder(personnes: list[dict], connus: dict) -> dict | None:
    """La première personne visible à qui l'on n'a pas encore parlé."""
    for p in personnes:
        fiche = connus.get(p["nom"], {})
        if not fiche.get("parle") and fiche.get("essais", 0) < ESSAIS_MAXIMUM:
            return p
    return None
