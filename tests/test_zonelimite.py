from contextlib import ExitStack
from unittest.mock import patch

import pytest
pytest.importorskip("mss")
from PIL import Image

from agent import voyagerzone, zonelimite
from agent.perception import mode
from agent.voyager import cap_explicite


def _mappemonde():
    image = Image.new("RGB", (640, 480))
    for i in range(12):
        y = round(68 + 27.6 * i)
        image.paste((170, 20, 20), (510, y - 5, 521, y + 6))
    image.paste((40, 230, 40), (262, 104, 272, 112))
    return image


def test_reconnait_la_mappemonde_et_la_position():
    assert mode(_mappemonde()) == "mappemonde"
    assert mode(Image.new("RGB", (640, 480))) == "exploration"
    assert zonelimite.destination(zonelimite.marqueur(_mappemonde()), "sud") == (266, 157)


def test_lit_un_cap_sans_confondre_le_verbe_etre():
    assert cap_explicite("It is due east of here.") == "est"
    assert cap_explicite("Aradesh se trouve au sud") == "sud"
    assert cap_explicite("Le village est calme") is None
    assert cap_explicite("to the north or to the south") is None


def test_refuse_un_cap_invente():
    invente = lambda *a, **k: ('{"action": "direction", "direction": "nord",'
                               ' "raison": "au hasard", "confiance": 1}')
    choix = voyagerzone.decider({"objectif": "explorer", "dialogue": ""}, demander=invente)
    assert choix.action == "indetermine"


def test_appelle_quitterlazone_puis_voyagerzone():
    appels, ecrans = [], iter(["exploration", "mappemonde"])
    choix = voyagerzone.valider({"action": "direction", "direction": "est",
                                 "raison": "dialogue", "confiance": 1})
    remplacements = [
        (zonelimite.controle, "activer", lambda i: None),
        (zonelimite, "_voir", lambda t: None),
        (zonelimite, "mode", lambda i: next(ecrans)),
        (zonelimite.quitterlazone, "executer",
         lambda **k: appels.append("quitter") or {"succes": True}),
        (zonelimite.voyagerzone, "decider",
         lambda c, u: appels.append("decider") or choix),
        (zonelimite, "voyager_sur_la_carte",
         lambda i, t, d: appels.append(d) or {"succes": True}),
    ]
    with ExitStack() as pile:
        for cible, nom, valeur in remplacements:
            pile.enter_context(patch.object(cible, nom, valeur))
        bilan = zonelimite.executer(ident="1", contexte={"objectif": "x"})

    assert appels == ["quitter", "decider", "est"]
    assert bilan["succes"] and bilan["sur_mappemonde"]


def test_ne_retient_que_le_cap_utile_au_voyage(tmp_path):
    journal = tmp_path / "j.md"
    journal.write_text("- Dialogue : « It is due east of here. » -> ok\\n"
                       "- Dialogue : « The building to the south. » -> [Done]\\n")
    with patch.object(zonelimite, "JOURNAL", journal), \
            patch.object(zonelimite.objectifs, "actif", lambda c: None):
        dialogue = zonelimite.contexte_courant()["dialogue"]
    assert "east" in dialogue and "south" not in dialogue
