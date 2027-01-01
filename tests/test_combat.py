import pytest
pytest.importorskip("mss")
from PIL import Image

from agent import combat
from agent.perception import mode


def _ecran(diode):
    image = Image.new("RGB", (640, 480))
    for x in combat.DIODES[:4]:
        image.paste(diode, (x - 2, 392, x + 3, 400))
    return image


def test_lit_le_tour_et_les_points_d_action():
    assert combat.voyants(_ecran((71, 201, 71))) == (True, 4)
    rouge = Image.new("RGB", (640, 480))
    for x in combat.DIODES:
        rouge.paste((231, 81, 54), (x - 2, 392, x + 3, 400))
    assert combat.voyants(rouge) == (False, 0)


def test_attaque_les_vivants_hostiles_seulement():
    vus = [("centre", 400, 190, "You see: Cave Rat."),
           ("centre", 330, 250, "You see a dead: Cave Rat."),
           ("centre", 250, 190, "You see the remains of: Cave Rat."),
           ("centre", 300, 150, "You see Katrina.")]
    assert combat.ennemis(vus) == [(400, 190)]


def test_reconnait_le_viseur():
    image = Image.new("RGB", (640, 480), (20, 20, 20))
    for j, ligne in enumerate(combat.VISEUR):
        for i, c in enumerate(ligne):
            if c == "#":
                image.putpixel((192 + i, 192 + j), (200, 0, 0))
    assert combat.viseur_vu(image, 200, 200)
    assert not combat.viseur_vu(image, 300, 200)


def test_le_tour_ennemi_reste_du_combat():
    image = Image.new("RGB", (640, 480))
    image.paste((220, 40, 40), (582, 416, 590, 424))
    assert mode(image) == "combat"
