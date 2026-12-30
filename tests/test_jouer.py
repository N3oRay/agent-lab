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
