from types import SimpleNamespace

from agent.strategie import Strategie


def choix(action="explore", objectif="trouver un meilleur équipement"):
    return SimpleNamespace(action=action, objectif=objectif)


def test_trois_echecs_suspendent_objectif(tmp_path):
    s = Strategie(tmp_path / "strategie.json")
    c = choix()
    for _ in range(2):
        resultat = s.noter(c, {"succes": True, "details": {"atteint": False, "cases_nouvelles": 0}})
        assert resultat["type"] == "echec_progression"
    resultat = s.noter(c, {"succes": True, "details": {"atteint": False, "cases_nouvelles": 0}})
    assert resultat["type"] == "objectif_suspendu"
    assert s.contexte()["objectif_actif_suspendu"] is True


def test_panne_technique_ne_compte_pas_comme_echec(tmp_path):
    s = Strategie(tmp_path / "strategie.json")
    resultat = s.noter(choix(), {"succes": False, "panne_technique": True})
    assert resultat["type"] == "panne_technique"
    assert s.etat.echecs.get("exploration", 0) == 0


def test_repli_python_apres_suspension(tmp_path):
    s = Strategie(tmp_path / "strategie.json")
    c = choix()
    for _ in range(3):
        s.noter(c, {"succes": True, "details": {"atteint": False, "cases_nouvelles": 0}})
    repli = s.choisir(c, "exploration")
    assert repli.action == "explore"
    assert "autre zone" in repli.objectif
    assert repli.confiance == 1.0


def test_progression_reinitialise_compteur(tmp_path):
    s = Strategie(tmp_path / "strategie.json")
    c = choix()
    s.noter(c, {"succes": True, "details": {"atteint": False, "cases_nouvelles": 0}})
    s.noter(c, {"succes": True, "details": {"atteint": True, "cases_nouvelles": 1}})
    assert s.etat.echecs["exploration"] == 0
    assert "exploration" not in s.etat.objectifs_suspendus


def test_etat_persiste(tmp_path):
    chemin = tmp_path / "strategie.json"
    s = Strategie(chemin)
    s.noter(choix(), {"succes": True, "details": {"atteint": False, "cases_nouvelles": 0}})
    recharge = Strategie(chemin)
    assert recharge.etat.echecs["exploration"] == 1
