from solution import calculer_poids_total


def test_exemple_1():
    assert calculer_poids_total('[10, 20, 30]') == 60


def test_exemple_2():
    assert calculer_poids_total('[5, 15, 25, 35]') == 125


def test_exemple_3():
    assert calculer_poids_total('[]') == 0
