from contextlib import ExitStack
from unittest.mock import patch

import pytest
pytest.importorskip("mss")
from PIL import Image

from agent import explorer


def test_s_arrete_quand_l_objectif_est_atteint(tmp_path):
    image = Image.new("RGB", (640, 480))
    remplacements = [
        (explorer.controle, "trouver_fenetre", lambda t: ("1", {})),
        (explorer.controle, "activer", lambda i: None),
        (explorer.controle, "xdotool", lambda *a: "1"),
        (explorer.controle, "capturer", lambda z, n: tmp_path / "v.png"),
        (explorer.sauvegarde, "appuyer", lambda t: None),
        (explorer.time, "sleep", lambda s: None),
        (explorer, "normaliser", lambda i: image),
        (explorer, "mode", lambda i: "exploration"),
        (explorer, "agir", lambda *a: True),
        (explorer, "a_change", lambda a, b: False),
        (explorer, "decalage", lambda a, b: (-140, 0, 100.0)),
        (explorer, "point_rouge", lambda i: None),
        (explorer, "percevoir", lambda c: {"messages": "eYou see: Beeds."}),
        (explorer, "FICHIER", tmp_path / "carte.json"),
    ]
    image.save(tmp_path / "v.png")
    with ExitStack() as pile:
        for cible, nom, valeur in remplacements:
            pile.enter_context(patch.object(cible, nom, valeur))
        pile.enter_context(patch.object(explorer.noter_messages, "__defaults__",
                                        (tmp_path / "journal.md",)))
        bilan = explorer.explorer(pas=10, objectif=3)

    assert bilan == {"atteint": True, "raison": "objectif atteint",
                     "cases_nouvelles": 3, "pas": 3}
    assert (tmp_path / "journal.md").read_text() == "- You see: Beeds.\n"


def test_une_phrase_sur_deux_lignes_est_notee_entiere(tmp_path):
    texte = "eYou see Katrina. She has\n\na very pretty smile.\n\neYou see: Wall."
    assert explorer.noter_messages(texte, tmp_path / "j.md") == [
        "- You see Katrina. She has a very pretty smile.", "- You see: Wall."]
