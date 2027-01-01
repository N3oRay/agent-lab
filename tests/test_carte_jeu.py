import numpy as np
from PIL import Image

from agent import carte_jeu
from agent.controle import type_curseur
from agent.jouer import CIBLES


def test_apprend_la_carte_et_voit_un_mur(tmp_path):
    fichier = tmp_path / "c.json"
    for marche in ((100, 0), (0, 80), (-100, 0)):
        carte_jeu.apprendre(marche, (marche[0] // 10, marche[1] // 10), fichier)
    matrice = carte_jeu.transformation(carte_jeu.charger(fichier))
    assert np.allclose(matrice, np.eye(2) / 10, atol=0.01)

    masque = np.zeros((480, 640), bool)
    masque[150:250, 308] = True  # mur à l'ouest du point
    murees = carte_jeu.directions_murees(masque, (320, 200), CIBLES, matrice)
    assert "cliquer_gauche" in murees and "cliquer_droite" not in murees


def _hexagone(fond, croix):
    image = Image.new("RGB", (640, 480), fond)
    image.paste((200, 0, 0), (300, 240, 331, 254))
    image.paste(fond, (303, 242, 328, 252))
    if croix:
        image.paste((200, 0, 0), (312, 244, 319, 250))
    return image


def test_la_croix_est_rouge_et_le_sol_noir_n_en_est_pas_une():
    assert type_curseur(_hexagone((10, 10, 12), croix=False)) == "accessible"
    assert type_curseur(_hexagone((110, 90, 70), croix=True)) == "inaccessible"
