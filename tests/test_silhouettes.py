import pytest
pytest.importorskip("numpy")
from PIL import Image

from agent.silhouettes import silhouettes


def test_retient_les_formes_debout_et_ignore_les_murs():
    image = Image.new("RGB", (640, 480), (110, 90, 70))
    image.paste((200, 170, 40), (200, 180, 215, 230))  # personnage
    image.paste((200, 200, 200), (300, 300, 420, 340))  # mur
    points = silhouettes(image)
    assert len(points) == 1
    assert 200 <= points[0][0] < 215 and 180 <= points[0][1] < 230
