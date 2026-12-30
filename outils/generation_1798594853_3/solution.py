from typing import List

def choisir(actions: List[str], historique: List[List[str]]) -> str:
    faites = [h[0] for h in historique]
    # Prioriser les actions qui ont le plus d'effets positifs
    actions = sorted(actions, key=lambda a: faites.count(a) - faites.count(a) + 1)
    # Si plusieurs actions ont le même nombre d'effets positifs, choisir la première
    return actions[0]
