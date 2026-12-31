from agent.pilote import DESTINATIONS, _actions


def test_actions_dialogue():
    assert _actions("dialogue") == ["talk", "observe"]


def test_attack_not_offered_without_executor():
    assert "attack" not in _actions("exploration")
    assert _actions("combat") == ["observe"]


def test_destinations_are_explicit():
    assert DESTINATIONS["nord"] == "cliquer_haut"
    assert DESTINATIONS["sud-est"] == "cliquer_bas_droite"
