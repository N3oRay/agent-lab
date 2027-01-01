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


def test_la_boucle_confie_le_combat_et_s_arrete_s_il_echoue():
    from contextlib import ExitStack
    from unittest.mock import patch

    from agent import controle, pilote

    issues, appels = iter([True, False]), []
    remplacements = [
        (controle, "trouver_fenetre", lambda t: ("1", {})),
        (controle, "activer", lambda i: None),
        (pilote, "_contexte", lambda *a: ({"jeu": {"mode": "combat"}}, {})),
        (pilote.combat, "combattre", lambda t: appels.append(t) or next(issues)),
    ]
    with ExitStack() as pile:
        for cible, nom, valeur in remplacements:
            pile.enter_context(patch.object(cible, nom, valeur))
        pilote.jouer(maximum=5)

    assert len(appels) == 2
