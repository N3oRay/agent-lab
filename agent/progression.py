"""La mesure de progression : l'expérience annoncée par le jeu."""
import json
import re
from collections import Counter
from pathlib import Path

FICHIER = Path(__file__).resolve().parent.parent / "data" / "progression.json"
GAIN = re.compile(r"you earn (\d+) exp", re.IGNORECASE)


def gains(avant: str, apres: str) -> list[int]:
    """Gains apparus dans la boîte de messages entre deux lectures."""
    lus = lambda t: Counter(int(n) for n in GAIN.findall(" ".join(t.split())))
    return list((lus(apres) - lus(avant)).elements())


def charger(fichier: Path = FICHIER) -> dict:
    try:
        return json.loads(fichier.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"exp_gagnee": 0}


def noter(points: int, fichier: Path = FICHIER) -> int:
    etat = charger(fichier)
    etat["exp_gagnee"] += points
    fichier.parent.mkdir(parents=True, exist_ok=True)
    fichier.write_text(json.dumps(etat), encoding="utf-8")
    return etat["exp_gagnee"]
