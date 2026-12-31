from contextlib import ExitStack
from unittest.mock import patch

import pytest
pytest.importorskip("mss")
from PIL import Image

from agent import observer
from agent.observer import candidats


def test_repere_un_objet_sur_le_sol():
    image = Image.new("RGB", (640, 480), (110, 90, 70))
    image.paste((20, 40, 200), (420, 280, 445, 330))
    points = candidats(image)
    assert points and all(415 <= x <= 455 and 270 <= y <= 340 for x, y in points)


def test_chaque_point_est_vise_puis_survole_en_mode_fleche(tmp_path):
    Image.new("RGB", (640, 480)).save(tmp_path / "observer.png")
    fleche, vises, touches = [False], [], []

    def placer(cible, *_):
        assert not fleche[0]  # on ne vise qu'avec l'hexagone
        vises.append(cible)
        return True, cible

    remplacements = [
        (observer.controle, "trouver_fenetre", lambda t: ("1", {})),
        (observer.controle, "activer", lambda i: None),
        (observer.controle, "xdotool", lambda *a: "1"),
        (observer.controle, "capturer", lambda z, n: tmp_path / "observer.png"),
        (observer.controle, "placer", placer),
        (observer.controle, "clic_droit", lambda: fleche.__setitem__(0, not fleche[0])),
        (observer.sauvegarde, "appuyer", touches.append),
        (observer.time, "sleep", lambda s: None),
        (observer, "normaliser", lambda i: i),
        (observer, "mode", lambda i: "exploration"),
        (observer, "candidats", lambda i, n: [(100, 100), (300, 250)]),
        (observer, "percevoir", lambda c: {"messages": "You see: Tire."}),
        (observer, "noter_messages", lambda t: ["- You see: Tire."]),
    ]
    with ExitStack() as pile:
        for cible, nom, valeur in remplacements:
            pile.enter_context(patch.object(cible, nom, valeur))
        observer.examiner()

    assert vises == [(100, 100), (300, 250)] * 2 and fleche == [False]
    assert "Down" in touches and touches[-1] == "Home"
