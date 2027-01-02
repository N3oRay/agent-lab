from unittest.mock import patch

from agent import zonelimite


def test_zonelimite_appelle_quitter_puis_voyager():
    ordre = []

    def quitter(**kwargs):
        ordre.append(("quitter", kwargs))
        return {"succes": False, "raison": "sortie approchée"}

    def voyager(contexte, **kwargs):
        ordre.append(("voyager", contexte, kwargs))
        return {
            "action": "clique",
            "direction": "sud",
            "clique_effectue": True,
        }

    with (
        patch("agent.zonelimite.quitterlazone.executer", side_effect=quitter),
        patch("agent.zonelimite.voyagerzone.executer", side_effect=voyager),
    ):
        bilan = zonelimite.executer(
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


def test_zonelimite_refuse_maximum_invalide():
    with patch("agent.zonelimite.quitterlazone.executer") as quitter:
        try:
            zonelimite.executer(maximum=0)
        except ValueError:
            pass
        else:
            raise AssertionError("maximum invalide accepté")
    quitter.assert_not_called()
