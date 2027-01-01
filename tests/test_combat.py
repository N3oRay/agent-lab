import pytest
pytest.importorskip("mss")
from PIL import Image

from agent import combat, progression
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


def test_repere_le_contour_et_ignore_le_sang():
    image = Image.new("RGB", (640, 480), (20, 20, 25))
    for n, x in enumerate(range(400, 422)):  # anneau aux rouges variés
        teinte = (60 + 40 * (n % 3), 5, 5)
        image.putpixel((x, 180), teinte)
        image.putpixel((x, 196), teinte)
    for y in range(181, 196):
        image.putpixel((400, y), (100, 8, 8))
        image.putpixel((421, y), (60, 5, 5))
    image.paste((90, 0, 0), (200, 180, 225, 192))  # flaque de sang
    assert combat.ennemis(image) == [(410, 188)]


def test_compte_seulement_les_nouveaux_gains(tmp_path):
    avant = "You earn 25 exp"
    apres = "You earn 25 exp.\nYou are victorious in\ncombat, you earn 75 exp."
    assert progression.gains(avant, apres) == [75]
    fichier = tmp_path / "p.json"
    progression.noter(25, fichier)
    assert progression.noter(75, fichier) == 100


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
