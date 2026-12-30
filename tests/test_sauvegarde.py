import pytest
pytest.importorskip("mss")

from agent.sauvegarde import valider


def test_entree_jusqu_au_retour_au_jeu():
    ecrans = ["sauvegarde"] * 3 + ["exploration"]  # emplacement, nom, confirmation
    touches = []
    assert valider(lambda: ecrans[len(touches)], touches.append, pause=0)
    assert touches == ["Return"] * 3


def test_abandonne_si_ecran_bloque():
    assert not valider(lambda: "sauvegarde", lambda t: None, pause=0)
