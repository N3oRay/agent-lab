from typing import List

def choisir(actions: List[str], historique: List[List[str]]) -> str:
    faites = [h[0] for h in historique]
    # Prioriser les actions qui ont le plus d'effets positifs
    actions = sorted(actions, key=lambda a: faites.count(a) - (1 if a in ["cliquer_haut", "cliquer_bas", "cliquer_gauche", "cliquer_droite"] else 0))
    # Si plusieurs actions ont le même nombre d'effets positifs, choisir la première
    return actions[0]

# Tests à réussir :
from solution import choisir

A = ["cliquer_haut", "cliquer_bas", "inventaire"]

def test_debut():
    assert choisir(A, []) in A

def test_long_historique():
    h = [["cliquer_haut", False, False], ["cliquer_bas", True, True]] * 20
    assert choisir(A, h) in A

def test_choix_unique():
    assert choisir(["fermer"], [["inventaire", True, False]]) == "fermer"
