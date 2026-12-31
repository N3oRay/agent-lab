from contextlib import ExitStack
from unittest.mock import patch

import pytest
pytest.importorskip("mss")
from PIL import Image

from agent import observationproche, survol
from agent.observer import candidats
from agent.perception import MESSAGES


def test_repere_un_objet_sur_le_sol():
    image = Image.new("RGB", (640, 480), (110, 90, 70))
    image.paste((20, 40, 200), (420, 280, 445, 330))
    trouves = candidats(image)
    assert trouves and all(415 <= x <= 455 and 270 <= y <= 340 for x, y in trouves)


def test_observation_proche_ignore_ce_qui_est_loin():
    image = Image.new("RGB", (640, 480), (110, 90, 70))
    image.paste((200, 170, 40), (370, 170, 385, 220))  # voisin
    image.paste((20, 40, 200), (560, 290, 575, 340))  # loin
    trouves = observationproche.candidats(image)
    assert trouves and all(abs(x - 377) < 20 for x, _ in trouves)


def test_passe_en_fleche_puis_va_de_point_en_point(tmp_path):
    souris, fleche, poses, directs = [(0, 0)], [False], [], []

    def poser(ident, x, y):
        poses.append((x, y))
        souris[0] = (x, y)

    def deplacer(ident, dx, dy):
        directs.append((dx, dy))
        souris[0] = (souris[0][0] + dx, souris[0][1] + dy)

    def ecran(_):
        image = Image.new("RGB", (640, 480))
        image.paste((len(poses) + len(directs), 0, 0), MESSAGES)  # message changé
        return image

    Image.new("RGB", (640, 480)).save(tmp_path / "s.png")
    remplacements = [
        (survol.controle, "trouver_fenetre", lambda t: ("1", {})),
        (survol.controle, "activer", lambda i: None),
        (survol.controle, "xdotool", lambda *a: "1"),
        (survol.controle, "capturer", lambda z, n: tmp_path / "s.png"),
        (survol.controle, "poser", poser),
        (survol.controle, "deplacer_souris", deplacer),
        (survol.controle, "clic_droit", lambda: fleche.__setitem__(0, not fleche[0])),
        (survol.sauvegarde, "appuyer", lambda t: None),
        (survol.time, "sleep", lambda s: None),
        (survol, "normaliser", ecran),
        (survol, "mode", lambda i: "exploration"),
        (survol, "fleche_vue", lambda i, x, y: fleche[0] and souris[0] == (x, y)),
        (survol, "percevoir", lambda c: {"messages": "You see: Dog."}),
        (survol, "noter_messages", lambda t: ["- You see: Dog."]),
    ]
    with ExitStack() as pile:
        for cible, nom, valeur in remplacements:
            pile.enter_context(patch.object(cible, nom, valeur))
        notes = survol.survoler("F", lambda i: [(100, 100), (300, 250)])

    assert len(notes) == 2
    assert poses == [(100, 100)] and directs == [(200, 150)]
    assert fleche == [False]  # mode déplacement rétabli
