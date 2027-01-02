import pytest

from agent.quitterzonebloque import ACTIONS, mesurer_progres


def test_mesurer_progres_confirme_un_deplacement_suffisant():
    confirme, distance = mesurer_progres((200, 150), (210, 155))
    assert confirme
    assert distance == pytest.approx(11.18, abs=0.01)


def test_mesurer_progres_refuse_un_deplacement_trop_faible():
    confirme, distance = mesurer_progres((200, 150), (202, 151))
    assert not confirme
    assert distance == pytest.approx(2.24, abs=0.01)


def test_mesurer_progres_refuse_les_positions_absentes():
    assert mesurer_progres(None, (200, 150)) == (False, None)
    assert mesurer_progres((200, 150), None) == (False, None)


def test_strategie_teste_huit_directions_distinctes():
    assert len(ACTIONS) == 8
    assert len(set(ACTIONS)) == 8
