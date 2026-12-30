import json
import shutil

from agent import sandbox
from agent.plan import planifier


def test_plan_genere_des_tests_executables(tmp_path):
    ex = [{"args": [1, 2], "resultat": 3}] * 3
    faux = json.dumps({"taches": [
        {"nom": "ajouter", "description": "Somme.", "exemples": ex},
        {"nom": "../x", "description": "", "exemples": ex}]})
    dossiers = planifier(tmp_path, "calc", "additionner", {"url": ""},
                         demander=lambda *a, **k: faux)
    assert [d.name for d in dossiers] == ["calc_01_ajouter"]
    travail = tmp_path / "w"
    shutil.copytree(dossiers[0], travail)
    (travail / "solution.py").write_text("def ajouter(a, b): return a + b\n")
    assert sandbox.tester(travail, isoler=False)[0]
