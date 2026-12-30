Écris `choisir(actions: list[str], historique: list) -> str`, la stratégie d'exploration d'un jeu. Elle renvoie une valeur de `actions`. `historique` contient des listes [action, effet, nouveau], la plus récente en dernier. But : maximiser les lieux nouveaux. Actions de déplacement : cliquer_haut, cliquer_bas, cliquer_gauche, cliquer_droite, cliquer_haut_gauche, cliquer_haut_droite, cliquer_bas_gauche, cliquer_bas_droite. Sans import.
Stratégie actuelle (score 0) :
from typing import List

def choisir(actions: List[str], historique: List[List[str]]) -> str:
    faites = [h[0] for h in historique]
    # Prioriser les actions qui ont le plus d'effets positifs
    actions = sorted(actions, key=lambda a: faites.count(a) - (1 if a in ["cliquer_haut", "cliquer_bas", "cliquer_gauche", "cliquer_droite"] else 0))
    # Si plusieurs actions ont le même nombre d'effets positifs, choisir la première
    return actions[0]

Dernier essai :
cliquer_bas_droite effet=False nouveau=False
inventaire effet=True nouveau=False
fermer effet=True nouveau=False
cliquer_haut effet=False nouveau=False
cliquer_bas effet=False nouveau=False
cliquer_gauche effet=False nouveau=False
cliquer_droite effet=False nouveau=False
cliquer_haut_gauche effet=False nouveau=False
cliquer_haut_droite effet=False nouveau=False
cliquer_bas_gauche effet=False nouveau=False
cliquer_bas_droite effet=False nouveau=False
inventaire effet=True nouveau=False
fermer effet=True nouveau=False
cliquer_haut effet=False nouveau=False
cliquer_bas effet=False nouveau=False
cliquer_gauche effet=False nouveau=False
cliquer_droite effet=False nouveau=False
cliquer_haut_gauche effet=False nouveau=False
cliquer_haut_droite effet=False nouveau=False
cliquer_bas_gauche effet=False nouveau=False
Corrige sa faiblesse principale.