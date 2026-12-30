"""Boucle : proposer du code, le tester, corriger."""
import re
import shutil
import subprocess
from pathlib import Path

from . import llm, sandbox, skills

CONSIGNE = (
    "Tu es un développeur Python. Réponds avec un seul bloc ```python contenant "
    "le fichier solution.py complet. Bibliothèque standard uniquement."
)


def extraire_code(texte: str) -> str:
    blocs = re.findall(r"```(?:python)?[ \t]*\n(.*?)```", texte, re.DOTALL)
    return (blocs[-1] if blocs else texte).strip() + "\n"


def resoudre(racine: Path, mission: str, cfg: dict, memoire,
             isoler=True, demander=llm.demander, source: Path | None = None,
             bibliotheque: Path | None = None) -> bool:
    source = source or racine / "missions" / mission
    officielle = bibliotheque is None  # skills/ : validées sur vos propres tests
    bibliotheque = bibliotheque or racine / "skills"
    enonce = (source / "mission.md").read_text(encoding="utf-8")
    tests = (source / "test_solution.py").read_text(encoding="utf-8")
    travail = racine / "workspace" / mission
    utiles = skills.choisir(racine, mission, enonce, dossier=bibliotheque)
    if utiles:
        print("Skills proposées :", ", ".join(f["nom"] for f in utiles))
    enonce += skills.presenter(utiles)
    depart = [
        {"role": "system", "content": CONSIGNE},
        {"role": "user", "content": f"{enonce}\n\nTests à réussir :\n```python\n{tests}```"},
    ]
    messages = depart

    for numero in range(1, cfg["essais_max"] + 1):
        print(f"[{mission}] essai {numero}/{cfg['essais_max']}…", flush=True)
        reponse = demander(cfg["url"], messages)
        code = extraire_code(reponse)

        shutil.rmtree(travail, ignore_errors=True)
        travail.mkdir(parents=True)
        # Copie jetable : le code généré ne peut pas altérer les originaux.
        shutil.copytree(bibliotheque, travail / "skills",
                        ignore=shutil.ignore_patterns("__pycache__"))
        (travail / "solution.py").write_text(code, encoding="utf-8")
        (travail / "test_solution.py").write_text(tests, encoding="utf-8")

        reussi, sortie = sandbox.tester(travail, cfg["delai"], isoler)
        memoire.noter(mission, numero, reussi, code, sortie)
        if reussi:
            if officielle:
                conserver(racine, mission, code)
            else:
                (bibliotheque / f"{mission}.py").write_text(code, encoding="utf-8")
            return True
        # On ne garde que le dernier échec : le contexte du modèle est petit.
        messages = depart + [
            {"role": "assistant", "content": f"```python\n{code}```"},
            {"role": "user", "content": f"Les tests échouent :\n{sortie}\nCorrige le fichier."},
        ]
    return False


def conserver(racine: Path, mission: str, code: str):
    cible = racine / "skills" / f"{mission}.py"
    cible.write_text(code, encoding="utf-8")
    if not (racine / ".git").exists():
        return
    fichier = str(cible.relative_to(racine))
    subprocess.run(["git", "add", fichier], cwd=racine)
    r = subprocess.run(["git", "commit", "-m", f"skill: {mission}", "--", fichier],
                       cwd=racine, capture_output=True, text=True)
    if r.returncode:
        print("Commit non effectué :", (r.stderr or r.stdout).strip())
