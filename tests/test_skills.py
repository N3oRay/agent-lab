from agent.loop import resoudre
from agent.memory import Memoire


def test_reutilise_une_skill(tmp_path):
    (tmp_path / "skills").mkdir()
    (tmp_path / "skills" / "poids_total.py").write_text(
        "def poids_total(objets):\n    return sum(o['poids'] for o in objets)\n")
    m = tmp_path / "missions" / "surcharge"
    m.mkdir(parents=True)
    (m / "mission.md").write_text("Indique si le poids total des objets dépasse la limite.")
    (m / "test_solution.py").write_text(
        "from solution import surcharge\n"
        "def test_a(): assert surcharge([{'poids': 5}], 4)\n")
    vus = []

    def faux(url, messages):
        vus.append(messages[1]["content"])
        return ("```python\nfrom skills.poids_total import poids_total\n"
                "def surcharge(o, limite): return poids_total(o) > limite\n```")

    assert resoudre(tmp_path, "surcharge", {"url": "", "essais_max": 1, "delai": 30},
                    Memoire(tmp_path / "a.db"), demander=faux)
    assert "from skills.poids_total import poids_total" in vus[0]
