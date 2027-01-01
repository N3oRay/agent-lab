
"""Planification de détours autour des obstacles connus."""
from collections import deque

from .carte import CAPS, CASE

# Les huit directions disponibles dans agent.jouer.
DIRECTIONS = {
    "cliquer_haut": (0, -1),
    "cliquer_bas": (0, 1),
    "cliquer_gauche": (-1, 0),
    "cliquer_droite": (1, 0),
    "cliquer_haut_gauche": (-1, -1),
    "cliquer_haut_droite": (1, -1),
    "cliquer_bas_gauche": (-1, 1),
    "cliquer_bas_droite": (1, 1),
}

OPPOSES = {
    "cliquer_haut": "cliquer_bas",
    "cliquer_bas": "cliquer_haut",
    "cliquer_gauche": "cliquer_droite",
    "cliquer_droite": "cliquer_gauche",
    "cliquer_haut_gauche": "cliquer_bas_droite",
    "cliquer_haut_droite": "cliquer_bas_gauche",
    "cliquer_bas_gauche": "cliquer_haut_droite",
    "cliquer_bas_droite": "cliquer_haut_gauche",
}


def bloquee(carte, case, action):
    """Une liaison est bloquée après un déplacement fiable sans effet."""
    return carte.essais.get((case, action), 0) >= 1


def voisins(carte, case):
    """Retourne les déplacements possibles depuis une case."""
    x, y = case

    for action, (dx, dy) in DIRECTIONS.items():
        destination = (x + dx, y + dy)

        if bloquee(carte, case, action):
            continue

        # Une liaison bloquée dans l'autre sens est également interdite.
        if bloquee(carte, destination, OPPOSES[action]):
            continue

        yield destination, action


def chemin(carte, depart, arrivee, limites):
    """BFS : retourne les actions à effectuer pour rejoindre une case."""
    attente = deque([depart])
    precedent = {depart: None}
    action_vers = {}

    while attente:
        courant = attente.popleft()

        if courant == arrivee:
            break

        for suivant, action in voisins(carte, courant):
            if suivant in precedent:
                continue

            x, y = suivant
            xmin, xmax, ymin, ymax = limites

            if not (xmin <= x <= xmax and ymin <= y <= ymax):
                continue

            precedent[suivant] = courant
            action_vers[suivant] = action
            attente.append(suivant)

    if arrivee not in precedent:
        return []

    resultat = []
    courant = arrivee

    while courant != depart:
        resultat.append(action_vers[courant])
        courant = precedent[courant]

    return list(reversed(resultat))


def choisir(carte, cibles, cap=None, marge=6):
    """
    Choisit le premier mouvement d'un itinéraire vers une case inconnue.

    Les cases inconnues sont explorées de manière optimiste :
    seules les liaisons déjà reconnues comme bloquées sont interdites.
    """
    depart = carte.case(carte.position)
    visitees = set(carte.visites)

    if not visitees:
        return None

    xs = [p[0] for p in visitees]
    ys = [p[1] for p in visitees]

    limites = (
        min(xs) - marge,
        max(xs) + marge,
        min(ys) - marge,
        max(ys) + marge,
    )

    direction = CAPS.get(cap) if cap else None

    candidats = []

    for y in range(limites[2], limites[3] + 1):
        for x in range(limites[0], limites[1] + 1):
            cible = (x, y)

            if cible in visitees:
                continue

            dx = x - depart[0]
            dy = y - depart[1]

            progression = (
                dx * direction[0] + dy * direction[1]
                if direction else 0
            )

            # Avec un objectif directionnel, ne retenir que
            # les cases qui progressent dans la bonne direction.
            if direction and progression <= 0:
                continue

            actions = chemin(carte, depart, cible, limites)

            if not actions:
                continue

            # Préfère un chemin court qui avance vers l'objectif.
            score = len(actions) - 1.5 * progression
            candidats.append((score, actions, cible))

    if not candidats and direction:
        # Si aucune case ne permet de progresser directement,
        # on cherche une case inconnue pour élargir la carte.
        return choisir(carte, cibles, cap=None, marge=marge)

    if not candidats:
        return None

    _, actions, cible = min(candidats, key=lambda item: item[0])

    print(
        f"[CONTOURNEMENT] destination={cible} "
        f"itinéraire={actions}",
        flush=True,
    )

    return actions[0]
