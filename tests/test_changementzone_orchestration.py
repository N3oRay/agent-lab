from unittest.mock import patch, call

from agent import changementzone


def test_changementzone_appelle_quitter_puis_voyager():
    ordre = []

    def quitter(**kwargs):
        ordre.append(("quitter", kwargs))
        return {"succes": False, "raison": "sortie approchée"}

    def voyager(contexte, **kwargs):
        ordre.append(("voyager", contexte, kwargs))
        return {"action": "clique", "direction": "sud", "clique_effectue": True}

    with (
        patch("agent.quitterlazone.executer", side_effect=quitter),
        patch("agent.voyagerzone.executer", side_effect=voyager),
    ):
        bilan = changementzone.executer(
            titre="FALLOUT",
            ident="123",
            maximum=3,
            objectif="trouver Aradesh",
            dialogue="Aradesh se trouve au sud",
            url="http://127.0.0.1:8090",
        )

    assert [element[0] for element in ordre] == ["quitter", "voyager"]
    assert ordre[0][1] == {
        "titre": "FALLOUT",
        "ident": "123",
        "maximum": 3,
    }
    assert ordre[1][1] == {
        "objectif": "trouver Aradesh",
        "dialogue": "Aradesh se trouve au sud",
    }
    assert ordre[1][2] == {
        "titre": "FALLOUT",
        "url": "http://127.0.0.1:8090",
    }
    assert bilan["quitterlazone"]["succes"] is False
    assert bilan["voyagerzone"]["clique_effectue"] is True
    assert bilan["transition_confirmee"] is False
