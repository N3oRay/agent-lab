import pytest
pytest.importorskip("mss")
from PIL import Image

from agent.jouer import a_change, choisir, permises


def test_choix_limites():
    assert permises("inventaire", []) == ["fermer"]
    assert permises("combat", []) == []
    echec = [("cliquer_haut", False)] * 2
    assert "cliquer_haut" not in permises("exploration", echec)
    assert choisir("", "exploration", [], ["a", "b"],
                   demander=lambda *x, **k: '{"action": "pirate"}') == "a"


def test_effet():
    a = Image.new("RGB", (640, 480), (40, 40, 40))
    b = a.copy()
    assert not a_change(a, b)
    b.paste((200, 200, 200), (100, 100, 140, 160))
    assert a_change(a, b)


def test_sol_sombre_essaie_plus_pres_sans_passer_en_fleche(tmp_path):
    from contextlib import ExitStack
    from unittest.mock import patch

    from agent import jouer

    souris, gestes, clics = [None], [], []
    Image.new("RGB", (640, 480)).save(tmp_path / "curseur.png")
    remplacements = [
        (jouer.controle, "poser", lambda i, x, y: souris.__setitem__(0, (x, y))),
        (jouer.controle, "xdotool", lambda *a: gestes.append(a) or "1"),
        (jouer.controle, "capturer", lambda z, n: tmp_path / "curseur.png"),
        # L'hexagone n'est visible que sur le sol éclairé, près du personnage.
        (jouer.controle, "curseur", lambda i: souris[0] if souris[0][1] < 250 else None),
        (jouer.controle, "type_curseur", lambda i: "accessible"),
        (jouer.controle, "clic_droit", lambda: gestes.append(("droit",))),
        (jouer, "fleche_vue", lambda *a: False),
        (jouer, "normaliser", lambda i: i),
        (jouer, "recentrer", lambda i: None),
        (jouer, "cadre", lambda i: (0, 0, 640, 480)),
        (jouer.doubleclick, "executer", lambda point, *a: clics.append(point) or True),
        (jouer.time, "sleep", lambda s: None),
    ]
    with ExitStack() as pile:
        for cible, nom, valeur in remplacements:
            pile.enter_context(patch.object(cible, nom, valeur))
        assert jouer.viser_eclaire((320, 270), "1", {})

    assert souris[0] == (320, 234)
    assert ("droit",) not in gestes
    assert clics == [(320, 234)]
