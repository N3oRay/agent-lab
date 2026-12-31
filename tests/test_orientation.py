from PIL import Image

from agent.carte import Carte
from agent.orientation import Orientation


def test_orientation_persiste_les_cases_et_les_blocages(tmp_path):
    fichier = tmp_path / "carte.json"
    orientation = Orientation.charger(fichier)
    image = Image.new("RGB", (640, 480), "black")

    mesure = orientation.actualiser(
        "cliquer_droite", image, image, True,
        mesurer=lambda a, b: (-140, 0, 30.0),
    )
    assert mesure.fiable
    assert mesure.mouvement
    assert mesure.nouvelle_case
    orientation.enregistrer(fichier)

    recharge = Orientation.charger(fichier)
    assert recharge.carte.position == (140, 0)
    assert len(recharge.carte.visites) == 2


def test_orientation_ne_deplace_pas_sur_mesure_incertaine():
    orientation = Orientation(Carte())
    image = Image.new("RGB", (640, 480), "black")
    mesure = orientation.actualiser(
        "cliquer_haut", image, image, True,
        mesurer=lambda a, b: (0, 0, 2.0),
    )
    assert not mesure.fiable
    assert orientation.carte.position == (0, 0)


def test_orientation_enregistre_une_direction_sans_effet():
    orientation = Orientation(Carte())
    image = Image.new("RGB", (640, 480), "black")
    mesure = orientation.actualiser(
        "cliquer_haut", image, image, True,
        mesurer=lambda a, b: (0, 0, 30.0),
    )
    assert mesure.fiable and not mesure.mouvement
    assert orientation.carte.essais[((0, 0), "cliquer_haut")] == 1
