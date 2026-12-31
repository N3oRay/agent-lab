from contextlib import ExitStack
from unittest.mock import patch

import pytest
pytest.importorskip("mss")
from PIL import Image

from agent import arme, parler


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


def test_detecte_l_icone_pres_de_la_fleche():
    avant, apres = _ecran(False), _ecran(False)
    assert not parler.icone_apparue(avant, apres, (200, 200))
    apres.paste((150, 120, 90), (230, 200, 270, 240))
    assert parler.icone_apparue(avant, apres, (200, 200))
