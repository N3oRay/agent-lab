from typing import List

def choisir(actions: List[str], historique: List[List[str]]) -> str:
    faites = [h[0] for h in historique]
    # Prioriser les actions qui ont le plus d'effets positifs
    actions = sorted(actions, key=lambda a: faites.count(a) - (1 if a in ["cliquer_haut", "cliquer_bas", "cliquer_gauche", "cliquer_droite"] else 0))
    # Si plusieurs actions ont le même nombre d'effets positifs, choisir la première
    return actions[0]
