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


def test_sans_ennemi_clique_arme_puis_fin_de_tour_puis_fin_de_combat(tmp_path):
    from contextlib import ExitStack
    from unittest.mock import patch

    souris, clics = [None], []
    Image.new("RGB", (640, 480)).save(tmp_path / "c.png")

    def xdotool(*a):
        if a[0] == "mousedown":
            clics.append(souris[0])
        return "1"

    remplacements = [
        (combat.controle, "trouver_fenetre", lambda t: ("1", {})),
        (combat.controle, "activer", lambda i: None),
        (combat.controle, "xdotool", xdotool),
        (combat.controle, "capturer", lambda z, n: tmp_path / "c.png"),
        (combat.controle, "poser", lambda i, x, y: souris.__setitem__(0, (x, y))),
        (combat.sauvegarde, "appuyer", lambda t: None),
        (combat.time, "sleep", lambda s: None),
        (combat, "percevoir", lambda c: {"pv": 12, "messages": ""}),
        (combat, "mode", lambda i: "exploration" if combat.FIN_COMBAT in clics else "combat"),
        (combat, "voyants", lambda i: (True, 6)),
        (combat, "ennemis", lambda i: []),
        (combat, "normaliser", lambda i: i),
    ]
    with ExitStack() as pile:
        for cible, nom, valeur in remplacements:
            pile.enter_context(patch.object(cible, nom, valeur))
        assert combat.combattre()

    assert clics == [combat.ARME, combat.FIN_TOUR, combat.ARME, combat.FIN_COMBAT]


def test_reconnait_des_tours_qui_se_repetent():
    avant = ([(291, 172), (462, 79)], 6, None)
    assert combat.meme_situation(avant, ([(462, 79), (290, 172)], 6, None))
    assert not combat.meme_situation(avant, ([(291, 172), (430, 90)], 6, None))
    assert not combat.meme_situation(avant, ([(291, 172), (462, 79)], 3, None))
