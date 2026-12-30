from solution import hexagones_distance


def test_exemple_1():
    assert hexagones_distance('(0, 0)', '(0, 1)') == 1


def test_exemple_2():
    assert hexagones_distance('(0, 0)', '(1, 0)') == 1


def test_exemple_3():
    assert hexagones_distance('(0, 0)', '(1, 1)') == 2


def test_exemple_4():
    assert hexagones_distance('(0, 0)', '(2, 0)') == 2


def test_exemple_5():
    assert hexagones_distance('(0, 0)', '(2, 1)') == 3
