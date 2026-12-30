Écris `choisir(actions: list[str], historique: list) -> str`, la stratégie d'exploration d'un jeu. Elle renvoie une valeur de `actions`. `historique` contient des listes [action, effet, nouveau], la plus récente en dernier. But : maximiser les lieux nouveaux. Actions de déplacement : cliquer_haut, cliquer_bas, cliquer_gauche, cliquer_droite, cliquer_haut_gauche, cliquer_haut_droite, cliquer_bas_gauche, cliquer_bas_droite. Sans import.
Stratégie actuelle (score 22) :
from typing import List

def choisir(actions: List[str], historique: List[List[str]]) -> str:
    faites = [h[0] for h in historique]
    # Prioriser les actions qui ont le plus d'effets positifs
    actions = sorted(actions, key=lambda a: faites.count(a) - (1 if a in ["cliquer_haut", "cliquer_bas", "cliquer_gauche", "cliquer_droite"] else 0))
    # Si plusieurs actions ont le même nombre d'effets positifs, choisir la première
    return actions[0]

# Tests à réussir
from solution import choisir

A = ["cliquer_haut", "cliquer_bas", "inventaire"]

def test_debut():
    assert choisir(A, []) in A

def test_long_historique():
    h = [["cliquer_haut", False, False], ["cliquer_bas", True, True]] * 20
    assert choisir(A, h) in A

def test_choix_unique():
    assert choisir(["fermer"], [["inventaire", True, False]]) == "fermer"

Dernier essai :
cliquer_bas_gauche effet=False nouveau=False
cliquer_bas_droite effet=True nouveau=True
inventaire effet=True nouveau=False
fermer effet=True nouveau=False
cliquer_haut effet=True nouveau=True
cliquer_bas effet=True nouveau=True
cliquer_gauche effet=True nouveau=True
cliquer_droite effet=True nouveau=True
cliquer_haut_gauche effet=True nouveau=True
cliquer_haut_droite effet=True nouveau=True
cliquer_bas_gauche effet=True nouveau=True
cliquer_bas_droite effet=False nouveau=False
inventaire effet=True nouveau=False
fermer effet=True nouveau=False
cliquer_haut effet=True nouveau=True
cliquer_bas effet=True nouveau=True
cliquer_gauche effet=True nouveau=False
cliquer_droite effet=False nouveau=False
cliquer_haut_gauche effet=True nouveau=True
cliquer_haut_droite effet=True nouveau=True
Corrige sa faiblesse principale.