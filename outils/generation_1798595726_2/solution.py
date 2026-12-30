from typing import List

def choisir(actions: List[str], historique: List[List[str]]) -> str:
    faites = [h[0] for h in historique]
    # Prioriser les actions qui ont le plus d'effets positifs
    actions = sorted(actions, key=lambda action: faites.count(action) - faites.count(action[::-1]))
    # Si les actions sont identiques, choisir la première
    return actions[0]
