"""Mode autonome : planifier, coder, tester, redécouper les échecs, rendre compte."""
import shutil
import time
from collections import deque
from pathlib import Path

from . import llm
from .loop import resoudre
from .plan import planifier


def _planifier(racine, nom, objectif, cfg, demander, essais=3):
    for _ in range(essais):
        try:
            dossiers = planifier(racine, nom, objectif, cfg, demander=demander)
        except (ValueError, KeyError) as e:
            print("Plan rejeté :", e)
            continue
        if dossiers:
            return dossiers
    return []


def travailler(racine: Path, projet: str, objectif: str, cfg: dict, memoire,
               minutes: int = 30, maximum: int = 12, isoler: bool = True,
               demander=llm.demander) -> Path:
    fin = time.monotonic() + 60 * minutes
    # Bibliothèque de brouillons : vos skills validées restent intactes.
    atelier = racine / "brouillons" / projet
    atelier.mkdir(parents=True, exist_ok=True)
    for skill in (racine / "skills").glob("*.py"):
        shutil.copy(skill, atelier / skill.name)

    # (dossier de la tâche, niveau de redécoupage)
    file = deque((d, 0) for d in _planifier(racine, projet, objectif, cfg, demander))
    bilan, essayees = [], 0
    while file and essayees < maximum and time.monotonic() < fin:
        dossier, niveau = file.popleft()
        nom = dossier.name
        essayees += 1
        ok = resoudre(racine, nom, cfg, memoire, isoler=isoler, demander=demander,
                      source=dossier, bibliotheque=atelier)
        bilan.append((nom, "réussie" if ok else "échouée"))
        if not ok and niveau == 0:
            print(f"[{nom}] échec : je la redécoupe.")
            sous = _planifier(racine, f"{projet}_r{essayees}",
                              (dossier / "mission.md").read_text(encoding="utf-8"),
                              cfg, demander)
            if sous:
                # Les morceaux d'abord, puis un second essai de la tâche d'origine.
                file.extendleft([(dossier, 1)] + [(d, 1) for d in reversed(sous)])

    lignes = [f"# Projet {projet}", "", objectif, "",
              "Les tests viennent du modèle : « réussie » ne prouve pas que le "
              "résultat est juste. Relisez avant de copier dans skills/.", ""]
    lignes += [f"- {nom} : {etat}" for nom, etat in bilan] or ["- Aucun plan exploitable."]
    lignes += [f"- {d.name} : non essayée (budget atteint)" for d, _ in file]
    rapport = atelier / "rapport.md"
    rapport.write_text("\n".join(lignes) + "\n", encoding="utf-8")
    return rapport
