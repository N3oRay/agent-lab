from unittest.mock import patch

from agent import controle


def test_la_souris_reste_dans_la_fenetre():
    pointeur, trace = [0, 0], []

    def xdotool(*a):
        if a[0] == "mousemove":
            pointeur[:] = [int(a[-2]), int(a[-1])]
        elif a[0] == "mousemove_relative":
            pointeur[0] += int(a[-2])
            pointeur[1] += int(a[-1])
        trace.append(tuple(pointeur))
        return "1"

    with patch.object(controle, "xdotool", xdotool), \
            patch.object(controle, "geometrie",
                         lambda i: {"width": 1280, "height": 720}), \
            patch.object(controle.time, "sleep", lambda s: None):
        controle.poser("1", 639, 479)

    assert all(0 <= x < 1280 and 0 <= y < 720 for x, y in trace)
