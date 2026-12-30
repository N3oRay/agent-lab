from solution import choisir

A = ["cliquer_haut", "cliquer_bas", "inventaire"]

def test_debut():
    assert choisir(A, []) in A

def test_long_historique():
    h = [["cliquer_haut", False, False], ["cliquer_bas", True, True]] * 20
    assert choisir(A, h) in A

def test_choix_unique():
    assert choisir(["fermer"], [["inventaire", True, False]]) == "fermer"
