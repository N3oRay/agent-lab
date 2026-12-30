import pytest
pytest.importorskip("mss")
from PIL import Image

from agent.controle import lire_geometrie, placer, verifier_dans_ecran
from agent.perception import cadre


def test_position_absolue_de_xwininfo():
    texte = """  Absolute upper-left X:  0
  Absolute upper-left Y:  -3
  Relative upper-left X:  10
  Relative upper-left Y:  42
  Width: 1280
  Height: 720
"""
    assert lire_geometrie(texte) == {"left": 0, "top": -3, "width": 1280, "height": 720}


def test_refuse_une_fenetre_hors_ecran():
    ecran = {"left": 0, "top": 0, "width": 1280, "height": 720}
    verifier_dans_ecran(ecran, ecran)
    with pytest.raises(SystemExit):
        verifier_dans_ecran({**ecran, "top": 42}, ecran)


def test_zone_sombre_ne_coupe_pas_le_cadre():
    image = Image.new("RGB", (1280, 720))
    image.paste((40, 40, 40), (160, 0, 1120, 300))
    image.paste((40, 40, 40), (160, 400, 1120, 720))
    assert cadre(image) == (160, 0, 1120, 720)


def test_bascule_la_souris_en_mode_deplacement():
    mode_hexagone = []
    ok, _ = placer((320, 200), lambda: (320, 200) if mode_hexagone else None,
                   lambda dx, dy: None, (1, 1), lambda: mode_hexagone.append(1))
    assert ok and len(mode_hexagone) == 1


def test_retrouve_un_curseur_colle_au_bord():
    position = [None]

    def deplacer(dx, dy):
        if dx < -1000:
            position[0] = (0, 0)
        elif position[0] is not None:
            position[0] = (position[0][0] + dx, position[0][1] + dy)

    ok, _ = placer((320, 110), lambda: position[0] if position[0] != (0, 0) else None,
                   deplacer, (1, 1), lambda: None)
    assert ok
