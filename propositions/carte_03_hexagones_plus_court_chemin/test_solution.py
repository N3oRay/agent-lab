from solution import hexagones_plus_court_chemin


def test_exemple_1():
    assert hexagones_plus_court_chemin('(0, 0)', '(1, 0)', '[(1, 0), (0, 1), (-1, 0), (0, -1), (1, 1), (-1, 1)]', '[(0, 1), (1, 1)]') == '(0, 0), (1, 0)'


def test_exemple_2():
    assert hexagones_plus_court_chemin('(0, 0)', '(1, 1)', '[(1, 0), (0, 1), (-1, 0), (0, -1), (1, 1), (-1, 1)]', '[(0, 1), (1, 1)]') == '(0, 0), (1, 1)'


def test_exemple_3():
    assert hexagones_plus_court_chemin('(0, 0)', '(2, 2)', '[(1, 0), (0, 1), (-1, 0), (0, -1), (1, 1), (-1, 1)]', '[(0, 1), (1, 1)]') == '(0, 0), (1, 1)'
