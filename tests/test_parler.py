from contextlib import ExitStack
from unittest.mock import patch

import pytest
pytest.importorskip("mss")
from PIL import Image

from agent import arme, parler
from agent.fleche import POINTS, fleche_vue


def _ecran(vide: bool):
    image = Image.new("RGB", (640, 480))
    if vide:
        image.paste(arme.MAIN_VIDE.resize((120, 40), Image.NEAREST).convert("RGB"), (300, 405))
    return image


def test_reconnait_la_main_vide():
    assert arme.desarme(_ecran(True))
    assert not arme.desarme(_ecran(False))


def test_range_l_arme_avec_une_seule_bascule(tmp_path):
    vide, touches = [False], []

    def appuyer(touche):
        touches.append(touche)
        vide[0] = True

    remplacements = [
        (arme.controle, "trouver_fenetre", lambda t: ("1", {})),
        (arme.controle, "activer", lambda i: None),
        (arme.controle, "xdotool", lambda *a: "1"),
        (arme.controle, "capturer", lambda z, n: tmp_path / "a.png"),
        (arme.sauvegarde, "appuyer", appuyer),
        (arme.time, "sleep", lambda s: None),
        (arme, "normaliser", lambda i: _ecran(vide[0])),
        (arme, "mode", lambda i: "exploration"),
    ]
    _ecran(False).save(tmp_path / "a.png")
    with ExitStack() as pile:
        for cible, nom, valeur in remplacements:
            pile.enter_context(patch.object(cible, nom, valeur))
        assert arme.ranger()
    assert touches == ["b"]



def test_clique_des_que_le_dernier_message_nomme_la_personne(tmp_path):
    image = _ecran(True)
    image.save(tmp_path / "parler.png")
    gestes = []
    modes = iter(["dialogue"])

    def xdotool(*a):
        gestes.append(a[0])
        return "1"

    remplacements = [
        (parler.arme, "ranger", lambda t: True),
        (parler.controle, "trouver_fenetre", lambda t: ("1", {})),
        (parler.controle, "xdotool", xdotool),
        (parler.controle, "capturer", lambda z, n: tmp_path / "parler.png"),
        (parler, "fleche_vue", lambda i, x, y: True),
        (parler.controle, "poser", lambda i, x, y: None),
        (parler.controle, "clic_droit", lambda: None),
        (parler.sauvegarde, "appuyer", lambda t: None),
        (parler.time, "sleep", lambda s: None),
        (parler, "normaliser", lambda i: image),
        (parler, "points", lambda i, n: [(100, 100)]),
        (parler, "percevoir", lambda c: {"messages": "You see Katrina."}),
        (parler, "mode", lambda i: next(modes)),
    ]
    with ExitStack() as pile:
        for cible, nom, valeur in remplacements:
            pile.enter_context(patch.object(cible, nom, valeur))
        assert parler.parler("Katrina")
    assert gestes.count("mousedown") == 1


def test_reconnait_la_fleche_a_sa_place():
    image = Image.new("RGB", (640, 480), (110, 90, 70))
    assert not fleche_vue(image, 200, 200)
    for y, x in POINTS:
        image.putpixel((200 + int(x), 200 + int(y)), (180, 160, 40))
    assert fleche_vue(image, 202, 198)
    assert not fleche_vue(image, 260, 200)
