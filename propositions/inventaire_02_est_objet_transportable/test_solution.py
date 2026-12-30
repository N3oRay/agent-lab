from solution import est_objet_transportable


def test_exemple_1():
    assert est_objet_transportable('[10, 20, 30], 15') == True


def test_exemple_2():
    assert est_objet_transportable('[5, 15, 25, 35], 20') == False


def test_exemple_3():
    assert est_objet_transportable('[10, 20, 30], 40') == False
