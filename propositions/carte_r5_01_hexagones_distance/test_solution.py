from solution import hexagones_distance


def test_exemple_1():
    assert hexagones_distance('(0, 0)', '(1, 1)') == 1.7320508075688772


def test_exemple_2():
    assert hexagones_distance('(2, 2)', '(4, 4)') == 2.8284271247461903


def test_exemple_3():
    assert hexagones_distance('(3, 3)', '(6, 6)') == 4.242640687119285
