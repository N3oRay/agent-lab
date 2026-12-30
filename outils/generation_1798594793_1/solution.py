from typing import List

def choisir(actions: List[str], historique: List[List[str]]) -> str:
    faites = [h[0] for h in historique]
    if faites:
        return min(actions, key=faites.count)
    else:
        return actions[0]  # Si historique est vide, choisir la première action par défaut
