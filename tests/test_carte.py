import numpy as np
from PIL import Image

from agent.carte import Carte, decalage


def test_decalage_retrouve_le_defilement():
    monde = np.random.default_rng(1).integers(0, 90, (700, 900), dtype=np.uint8)

    def vue(x, y):
        a = monde[y:y + 480, x:x + 640].copy()
        a[150:230, 305:335] = 250  # personnage immobile à l'écran
        return Image.fromarray(a)

    dx, dy, nettete = decalage(vue(100, 100), vue(160, 70))
    assert (dx, dy) == (-60, 30) and nettete > 8


def test_carte_evite_un_blocage(tmp_path):
    cibles = {"droite": (450, 190), "gauche": (190, 190)}
    c = Carte()
    premiere = c.choisir(cibles)
    c.noter(premiere, 0, 0)
    assert c.choisir(cibles) != premiere
    assert c.noter("gauche", -130, 0)
    c.enregistrer(tmp_path / "c.json")
    assert Carte.charger(tmp_path / "c.json").visites == c.visites
