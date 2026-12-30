"""Catalogue des skills validées et choix de celles utiles à une mission."""
import ast
import re
from pathlib import Path


def _mots(texte: str) -> set[str]:
    return {m for m in re.findall(r"[a-zà-ÿ]{4,}", texte.lower().replace("_", " "))} - {"fonction", "renvoie", "écris", "liste", "avec", "pour"}


def catalogue(racine: Path, dossier: Path | None = None) -> list[dict]:
    fiches = []
    for f in sorted((dossier or racine / "skills").glob("*.py")):
        if not f.stem.isidentifier():
            continue
        try:
            arbre = ast.parse(f.read_text(encoding="utf-8"))
        except SyntaxError:
            continue
        signatures = [
            f"from skills.{f.stem} import {n.name}  # {n.name}({ast.unparse(n.args)})"
            for n in arbre.body
            if isinstance(n, ast.FunctionDef) and not n.name.startswith("_")
        ]
        if not signatures:
            continue
        enonce = racine / "missions" / f.stem / "mission.md"
        description = enonce.read_text(encoding="utf-8").strip() if enonce.exists() else ""
        fiches.append({"nom": f.stem, "signatures": signatures, "description": description})
    return fiches


def choisir(racine: Path, mission: str, enonce: str, maximum: int = 3,
            dossier: Path | None = None) -> list[dict]:
    """Classement par mots communs : simple, sans modèle supplémentaire."""
    voulus = _mots(enonce)
    notes = []
    for fiche in catalogue(racine, dossier):
        if fiche["nom"] == mission:  # ne pas se copier soi-même
            continue
        texte = " ".join([fiche["nom"], fiche["description"], *fiche["signatures"]])
        score = len(voulus & _mots(texte))
        if score >= 2:
            notes.append((score, fiche["nom"], fiche))
    return [fiche for *_, fiche in sorted(notes, key=lambda n: (-n[0], n[1]))[:maximum]]


def presenter(fiches: list[dict]) -> str:
    if not fiches:
        return ""
    blocs = [f"# {f['description'][:200]}\n" + "\n".join(f["signatures"]) for f in fiches]
    return ("\n\nFonctions déjà validées, à importer si elles sont utiles "
            "(ne les réécris pas) :\n" + "\n".join(blocs))
