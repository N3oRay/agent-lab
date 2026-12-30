import json

from agent.autonome import travailler
from agent.memory import Memoire


def test_redecoupe_apres_echec(tmp_path):
    (tmp_path / "skills").mkdir()

    def plan(*noms):
        ex = [{"args": [1], "resultat": 2}] * 3
        return json.dumps({"taches": [
            {"nom": n, "description": "Double.", "exemples": ex} for n in noms]})

    plans = iter([plan("difficile"), plan("facile")])
    essais = []

    def faux(url, messages, max_tokens=0, schema=None):
        if schema:
            return next(plans)
        essais.append(1)
        enonce = messages[1]["content"]
        nom = "facile" if "`facile`" in enonce else "difficile"
        valeur = "x * 2" if nom == "facile" or len(essais) > 2 else "0"
        return f"```python\ndef {nom}(x): return {valeur}\n```"

    rapport = travailler(tmp_path, "demo", "doubler", {"url": "", "essais_max": 1, "delai": 30},
                         Memoire(tmp_path / "a.db"), demander=faux).read_text()
    assert "demo_01_difficile : échouée" in rapport
    assert "demo_r1_01_facile : réussie" in rapport
    assert "demo_01_difficile : réussie" in rapport
    assert not list((tmp_path / "skills").glob("*.py"))
