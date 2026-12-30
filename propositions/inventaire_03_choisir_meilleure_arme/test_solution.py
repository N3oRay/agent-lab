from solution import choisir_meilleure_arme


def test_exemple_1():
    assert choisir_meilleure_arme('[10, 20, 30], [5, 15, 25, 35], [10, 20, 30, 40]]', 'resultat') == 25


def test_exemple_2():
    assert choisir_meilleure_arme('[10, 20, 30], [5, 15, 25, 35], [10, 20, 30]]', 'resultat') == 25


def test_exemple_3():
    assert choisir_meilleure_arme('[10, 20, 30], [5, 15, 25, 35], [10, 20, 30]]', 'resultat') == 25
