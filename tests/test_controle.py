import pytest
pytest.importorskip("mss")

from agent.controle import vers_ecran


def test_coordonnees_fenetre_avec_bande_noire():
    fenetre = {"left": 1920, "top": 0}
    assert vers_ecran(0, 0, (0, 150, 1680, 1200), fenetre) == (1920, 150)
    assert vers_ecran(320, 240, (0, 150, 1680, 1200), fenetre) == (2760, 675)


def test_viser_corrige_un_curseur_decale():
    from agent.controle import viser
    souris = [100, 100]

    def deplacer(dx, dy):  # souris relative imprécise
        souris[0] += dx * 0.7
        souris[1] += dy * 0.7

    ok, pos = viser((320, 200), lambda: tuple(souris), deplacer, (1, 1))
    assert ok and abs(pos[0] - 320) <= 18
