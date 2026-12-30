from solution import hexagones_voisins


def test_exemple_1():
    assert hexagones_voisins('(0, 0)') == ['(0, 1)', '(1, 0)', '(1, 1)']


def test_exemple_2():
    assert hexagones_voisins('(3, 3)') == ['(3, 4)', '(4, 3)', '(4, 4)']


def test_exemple_3():
    assert hexagones_voisins('(1, 2)') == ['(1, 3)', '(2, 2)', '(2, 3)']
