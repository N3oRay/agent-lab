from solution import hexagones_distance


def test_exemple_1():
    assert hexagones_distance('(0, 0)', '(1, 1)') == '1.4142135623730951'


def test_exemple_2():
    assert hexagones_distance('(1, 1)', '(2, 2)') == '1.4142135623730951'


def test_exemple_3():
    assert hexagones_distance('(2, 2)', '(0, 0)') == '1.4142135623730951'
