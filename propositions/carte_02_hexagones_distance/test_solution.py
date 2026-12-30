from solution import hexagones_distance


def test_exemple_1():
    assert hexagones_distance('(0, 0)', '(1, 0)', '1') == 1


def test_exemple_2():
    assert hexagones_distance('(0, 0)', '(1, 1)', '1.4142135623730951') == 1.4142135623730951


def test_exemple_3():
    assert hexagones_distance('(0, 0)', '(2, 2)', '2.8284271247461903') == 2.8284271247461903
