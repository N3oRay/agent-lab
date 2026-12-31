from agent import objectifs
from agent.carte import Carte
from agent.jouer import CIBLES


def test_tire_un_objectif_d_un_dialogue(tmp_path):
    replique = ("You should speak to Aradesh, our leader. He should be in our "
                "Town Hall, the vuilding to the south.")
    but = objectifs.extraire(replique)
    assert but == {"qui": "Aradesh", "direction": "sud"}

    fichier = tmp_path / "o.json"
    objectifs.ajouter(but["qui"], but["direction"], fichier)
    assert objectifs.actif({}, fichier) == but
    assert objectifs.actif({"Aradesh": {"parle": True}}, fichier) is None


def test_suit_le_cap_et_contourne_un_blocage():
    carte = Carte()
    assert carte.choisir(CIBLES, "sud") == "cliquer_bas"
    carte.noter("cliquer_bas", 0, 0)  # mur au sud
    assert carte.choisir(CIBLES, "sud") in ("cliquer_bas_gauche", "cliquer_bas_droite")
