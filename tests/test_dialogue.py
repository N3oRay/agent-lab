from unittest.mock import patch

import pytest
pytest.importorskip("mss")
from PIL import Image

from agent import dialogue
from agent.perception import mode


def test_reconnait_l_ecran_de_dialogue():
    image = Image.new("RGB", (640, 480))
    assert mode(image) != "dialogue"
    for y in (337, 413):
        image.paste((180, 20, 20), (593, y - 6, 606, y + 7))
    assert mode(image) == "dialogue"


def test_refuse_un_choix_hors_liste():
    with patch.object(dialogue.llm, "demander", lambda *a, **k: '{"choix": 4}'):
        with pytest.raises(ValueError):
            dialogue.choisir("u", "?", ["a", "b"], [])


def test_ecarte_une_reponse_hostile():
    reponse = '{"tons": ["hostile", "polite", "hostile"], "choix": 3}'
    with patch.object(dialogue.llm, "demander", lambda *a, **k: reponse):
        assert dialogue.choisir("u", "?", ["a", "b", "c"], []) == 2


def test_une_seule_reponse_ne_sollicite_pas_le_modele():
    with patch.object(dialogue.llm, "demander", side_effect=AssertionError):
        assert dialogue.choisir("u", "?", ["Hmm, ok."], []) == 1


def test_ne_clique_que_la_reponse_surlignee():
    curseur, clics = [500, 400], []
    hauteurs = [345, 360, 375]

    def xdotool(*a):
        if a[0] == "mousemove_relative":
            curseur[0] = max(0, curseur[0] + int(a[2]))
            curseur[1] = max(0, curseur[1] + int(a[3]))
        if a[0] == "mousedown":
            clics.append(curseur[1])
        return "1"

    puces = lambda _: [(y, abs(curseur[1] - y) < 7) for y in hauteurs]
    with patch.object(dialogue.controle, "xdotool", xdotool), \
            patch.object(dialogue, "puces", puces), \
            patch.object(dialogue.time, "sleep", lambda s: None):
        assert dialogue.cliquer(2, "1", lambda: "x")

    assert clics == [360]


def test_pose_les_questions_avant_de_partir_sans_modele():
    reponses = ["I! want to know about the Radscorpions.",
                "I want to know about the raiders.", "Nothing else, thanks."]
    passe = []
    with patch.object(dialogue.llm, "demander", side_effect=AssertionError):
        for attendu in (1, 2, 3):
            n = dialogue.choisir("u", "?", reponses, passe)
            assert n == attendu
            passe.append(("?", reponses[n - 1]))


def test_laisse_le_modele_juger_les_autres_cas():
    armes = ["Why should I? This looks like a dangerous world.", "Why's that?",
             "Maybe I will, maybe I won't."]
    assert dialogue.choix_evident(armes, []) is None
