"""Vérifie la boucle avec un faux modèle (sans llama-server)."""
import shutil
from pathlib import Path

from agent.loop import extraire_code, resoudre
from agent.memory import Memoire

RACINE = Path(__file__).resolve().parent.parent
BON = '''```python
def romain(n):
    if not 1 <= n <= 3999:
        raise ValueError(n)
    r = ""
    for v, s in zip((1000,900,500,400,100,90,50,40,10,9,5,4,1),
                    "M CM D CD C XC L XL X IX V IV I".split()):
        q, n = divmod(n, v)
        r += s * q
    return r
```'''


def test_extraire_code():
    assert extraire_code("x\n```python\na = 1\n```") == "a = 1\n"


def test_corrige_apres_echec(tmp_path):
    shutil.copytree(RACINE / "missions", tmp_path / "missions")
    (tmp_path / "skills").mkdir()
    reponses = iter(["```python\nimport os\nos._exit(0)\n```", BON])
    memoire = Memoire(tmp_path / "data" / "a.db")
    cfg = {"url": "", "essais_max": 3, "delai": 30}
    assert resoudre(tmp_path, "exemple_romain", cfg, memoire, isoler=False,
                    demander=lambda *_: next(reponses))
    assert [l[3] for l in memoire.historique()] == [0, 1]
    assert (tmp_path / "skills" / "exemple_romain.py").exists()
