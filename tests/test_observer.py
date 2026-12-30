import pytest
pytest.importorskip("mss")
from PIL import Image

from agent.observer import candidats


def test_repere_un_objet_sur_le_sol():
    image = Image.new("RGB", (640, 480), (110, 90, 70))
    image.paste((20, 40, 200), (420, 280, 445, 330))
    points = candidats(image)
    assert points and all(415 <= x <= 455 and 270 <= y <= 340 for x, y in points)
