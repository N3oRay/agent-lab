import pytest
Image = pytest.importorskip("PIL.Image")

from agent.perception import mode, normaliser


def test_normalise_retire_les_bandes_noires():
    image = Image.new("RGB", (1680, 1200))
    image.paste((90, 80, 70), (0, 150, 1680, 1200))
    n = normaliser(image)
    assert n.size == (640, 480) and n.getpixel((320, 2)) == (90, 80, 70)
    assert mode(n) == "exploration"
