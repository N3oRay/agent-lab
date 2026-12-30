"""Découpe un objectif en sous-missions à relire avant exécution."""
import json
import keyword
import re
from pathlib import Path

from . import llm

CONSIGNE = (
    "Découpe l'objectif en 2 à 5 petites fonctions Python pures et indépendantes "
    "(bibliothèque standard, sans fichier ni réseau). Pour chacune : un nom en "
    "snake_case, une description précise et au moins 3 exemples exacts "
    "(arguments et résultat). Réponds en JSON."
)
SCHEMA = {
    "type": "object",
    "required": ["taches"],
    "properties": {"taches": {"type": "array", "minItems": 2, "maxItems": 5, "items": {
        "type": "object",
        "required": ["nom", "description", "exemples"],
        "properties": {
            "nom": {"type": "string"},
            "description": {"type": "string"},
            "exemples": {"type": "array", "minItems": 3, "maxItems": 6, "items": {
                "type": "object", "required": ["args", "resultat"],
                "properties": {"args": {"type": "array"}, "resultat": {}}}},
        }}}},
}


def _valide(nom: str) -> bool:
    return bool(re.fullmatch(r"[a-z][a-z0-9_]{0,40}", nom)) and not keyword.iskeyword(nom)


def planifier(racine: Path, projet: str, objectif: str, cfg: dict,
              demander=llm.demander) -> list[Path]:
    if not _valide(projet):
        raise ValueError("Nom de projet : minuscules, chiffres et _ uniquement")
    reponse = demander(
        cfg["url"],
        [{"role": "system", "content": CONSIGNE}, {"role": "user", "content": objectif}],
        max_tokens=1500,
        schema=SCHEMA,
    )
    try:
        taches = json.loads(reponse)["taches"]
    except (json.JSONDecodeError, KeyError, TypeError):
        raise ValueError("Plan illisible (réponse tronquée ?) : relancez")

    crees = []
    for i, t in enumerate(taches, 1):
        nom = t.get("nom", "")
        if not _valide(nom) or not t.get("exemples"):
            print(f"Tâche {i} ignorée : nom ou exemples invalides")
            continue
        dossier = racine / "propositions" / f"{projet}_{i:02d}_{nom}"
        dossier.mkdir(parents=True, exist_ok=True)
        (dossier / "mission.md").write_text(
            f"Écris la fonction `{nom}`.\n{t['description']}\n", encoding="utf-8")
        # Python écrit les tests à partir des valeurs : le modèle n'écrit pas de code ici.
        lignes = [f"from solution import {nom}", ""]
        for j, ex in enumerate(t["exemples"], 1):
            args = ", ".join(repr(a) for a in ex["args"])
            lignes += ["", f"def test_exemple_{j}():",
                       f"    assert {nom}({args}) == {ex['resultat']!r}", ""]
        (dossier / "test_solution.py").write_text("\n".join(lignes), encoding="utf-8")
        crees.append(dossier)
    return crees
