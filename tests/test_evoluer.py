import shutil

import pytest
pytest.importorskip("mss")

from agent import sandbox
from agent.evoluer import CONTRAT, DEPART, evoluer
from agent.memory import Memoire


def test_garde_seulement_un_progres(tmp_path):
    (tmp_path / "skills").mkdir()
    codes = iter(["def choisir(a, h):\n    return a[0]  # mieux",
                  "def choisir(a, h):\n    return a[-1]  # pire"])

    def resoudre_faux(racine, nom, cfg, memoire, source, bibliotheque):
        (bibliotheque / "strategie.py").write_text(next(codes))
        return True

    scores = iter([1, 3, 2])

    def jouer(_):
        return [["cliquer_haut", True, True]] * next(scores)

    assert evoluer(tmp_path, {}, 2, jouer, Memoire(tmp_path / "a.db"),
                   resoudre=resoudre_faux) == 3
    assert "mieux" in (tmp_path / "outils" / "strategie" / "solution.py").read_text()


@pytest.mark.skipif(not shutil.which("bwrap"), reason="bubblewrap absent")
def test_depart_respecte_le_contrat(tmp_path):
    (tmp_path / "solution.py").write_text(DEPART)
    (tmp_path / "test_solution.py").write_text(CONTRAT)
    assert sandbox.tester(tmp_path)[0]
    assert sandbox.appeler(tmp_path, ["a", "b"], [["a", True, True]]) == "b"
