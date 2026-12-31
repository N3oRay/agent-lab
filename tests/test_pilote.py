from agent.pilote import DESTINATIONS, _actions, _nouveautes, _sans_bavardage, _selon_observation


def test_actions_dialogue():
    assert _actions("dialogue") == ["talk", "observe"]


def test_attack_not_offered_without_executor():
    assert "attack" not in _actions("exploration")
    assert _actions("combat") == ["observe"]


def test_destinations_are_explicit():
    assert DESTINATIONS["nord"] == "cliquer_haut"
    assert DESTINATIONS["sud-est"] == "cliquer_bas_droite"


def test_observer_seulement_s_il_y_a_du_nouveau():
    actions = _actions("exploration")
    assert "observe" not in _selon_observation(actions, "exploration",
                                               _nouveautes(["- You see: Wall."]))
    assert "observe" in _selon_observation(actions, "exploration",
                                           _nouveautes(["- You see: Dog."]))


def test_pas_de_conversation_sans_personne_a_aborder():
    actions = _actions("exploration")
    assert "talk" not in _sans_bavardage(actions, "exploration", None)
    assert "talk" in _sans_bavardage(actions, "exploration", {"nom": "Seth"})
    assert "talk" in _sans_bavardage(_actions("dialogue"), "dialogue", None)
