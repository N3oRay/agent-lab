from solution import hexagones_voisins


def test_exemple_1():
    assert hexagones_voisins('(0, 0)', '[(1, 0), (0, 1), (-1, 0), (0, -1), (1, 1), (-1, 1)]') == '(1, 0), (0, 1), (-1, 0), (0, -1), (1, 1), (-1, 1)'


def test_exemple_2():
    assert hexagones_voisins('(2, 2)', '[(1, 1), (2, 0), (3, 1), (2, 2), (1, 3), (2, 3)]') == '(1, 1), (2, 0), (3, 1), (2, 2), (1, 3), (2, 3)'


def test_exemple_3():
    assert hexagones_voisins('(0, 0)', '[(1, 0), (0, 1), (-1, 0), (0, -1), (1, 1), (-1, 1)]') == '(1, 0), (0, 1), (-1, 0), (0, -1), (1, 1), (-1, 1)'
