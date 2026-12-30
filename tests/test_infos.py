import pytest
pytest.importorskip("mss")
from PIL import Image

from agent.infos import lire_valeurs, point_rouge
from agent.perception import mode


def test_point_rouge_de_la_minicarte():
    image = Image.new("RGB", (640, 480))
    assert point_rouge(image) is None
    image.paste((255, 0, 0), (321, 234, 324, 237))
    assert point_rouge(image) == (322, 235)


def test_lecture_des_valeurs():
    assert lire_valeurs("Hit Points 29/43\nPoison Res.  45%\nbruit") == {
        "Hit Points": "29/43", "Poison Res": "45"}


def test_voyants_de_combat_ternes():
    image = Image.new("RGB", (640, 480))
    image.paste((40, 130, 40), (580, 413, 590, 423))
    assert mode(image) == "combat"
