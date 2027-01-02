import numpy as np
from PIL import Image

from agent.quitterlazone import calculer_cible, detecter_sortie


def test_detecter_sortie_retient_le_groupe_orange_le_plus_a_droite():
    image = Image.new("RGB", (640, 480), (0, 0, 0))
    for x, y in ((180, 120), (181, 120), (182, 120), (500, 210), (501, 210), (500, 211), (501, 211)):
        image.putpixel((x, y), (230, 130, 35))
    assert detecter_sortie(image) == (500, 210)


def test_detecter_sortie_retourne_none_sans_orange():
    assert detecter_sortie(Image.new("RGB", (640, 480), "black")) is None


def test_calculer_cible_convertit_vecteur_carte():
    matrice = np.array([[2.0, 0.0], [0.0, 2.0]])
    assert calculer_cible((100, 100), (140, 120), matrice) == (340, 200)


def test_calculer_cible_limite_la_longueur():
    assert calculer_cible((0, 0), (1000, 0), np.eye(2), 100) == (420, 190)


def test_calculer_cible_refuse_matrice_singuliere():
    assert calculer_cible((10, 10), (20, 20), np.zeros((2, 2))) is None
