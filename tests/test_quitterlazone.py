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


def test_calculer_cible_angle_repli_change_la_cible():
    matrice = np.eye(2)
    directe = calculer_cible((100, 100), (200, 100), matrice)
    repliee = calculer_cible((100, 100), (200, 100), matrice, angle_degres=60)
    assert directe == (420, 190)
    assert repliee != directe


def test_calculer_cible_angle_negatif_change_la_cible_dans_autre_sens():
    matrice = np.eye(2)
    gauche = calculer_cible((100, 100), (200, 100), matrice, angle_degres=-30)
    droite = calculer_cible((100, 100), (200, 100), matrice, angle_degres=30)
    assert gauche is not None
    assert droite is not None
    assert gauche != droite


def test_calculer_cible_conserve_la_limite_de_distance_apres_rotation():
    cible = calculer_cible((0, 0), (1000, 0), np.eye(2), distance_max=100,
                           angle_degres=90)
    assert cible == (320, 290)


def test_v3_refuse_un_clic_si_le_curseur_est_inaccessible(monkeypatch):
    from agent import quitterlazone

    appels = []
    monkeypatch.setattr(quitterlazone, "_verifier_fenetre", lambda ident: None)
    monkeypatch.setattr(quitterlazone.controle, "vers_ecran",
                        lambda x, y, boite, zone: (100, 100))
    monkeypatch.setattr(quitterlazone.controle, "xdotool",
                        lambda *args: appels.append(args) or "")
    monkeypatch.setattr(quitterlazone.time, "sleep", lambda secondes: None)
    monkeypatch.setattr(quitterlazone, "_observer",
                        lambda titre: ({}, Image.new("RGB", (640, 480)), None))
    monkeypatch.setattr(quitterlazone.controle, "curseur", lambda image: (320, 190))
    monkeypatch.setattr(quitterlazone.controle, "placer",
                        lambda *args: (True, (320, 190)))
    monkeypatch.setattr(quitterlazone.controle, "type_curseur",
                        lambda image: "inaccessible")

    valide, raison = quitterlazone._viser_cible(
        (320, 190), "123", {}, (0, 0, 640, 480), "FALLOUT"
    )

    assert not valide
    assert raison == "destination_inaccessible"
    assert not any(args[:2] == ("mousedown", "1") for args in appels)


def test_v3_accepte_une_destination_accessible(monkeypatch):
    from agent import quitterlazone

    monkeypatch.setattr(quitterlazone, "_verifier_fenetre", lambda ident: None)
    monkeypatch.setattr(quitterlazone.controle, "vers_ecran",
                        lambda x, y, boite, zone: (100, 100))
    monkeypatch.setattr(quitterlazone.controle, "xdotool", lambda *args: "")
    monkeypatch.setattr(quitterlazone.time, "sleep", lambda secondes: None)
    monkeypatch.setattr(quitterlazone, "_observer",
                        lambda titre: ({}, Image.new("RGB", (640, 480)), None))
    monkeypatch.setattr(quitterlazone.controle, "curseur", lambda image: (320, 190))
    monkeypatch.setattr(quitterlazone.controle, "placer",
                        lambda *args: (True, (320, 190)))
    monkeypatch.setattr(quitterlazone.controle, "type_curseur",
                        lambda image: "accessible")

    valide, raison = quitterlazone._viser_cible(
        (320, 190), "123", {}, (0, 0, 640, 480), "FALLOUT"
    )

    assert valide
    assert raison == "destination_accessible"
