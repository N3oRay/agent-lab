def hexagones_distance(point1, point2):
    x1, y1 = eval(point1)  # Convertir les chaînes de caractères en expressions Python
    x2, y2 = eval(point2)  # Convertir les chaînes de caractères en expressions Python
    return abs(x1 - x2) + abs(y1 - y2)

# Tests à réussir :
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
