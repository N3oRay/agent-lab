"""Planification de détours autour des obstacles connus."""
from collections import deque

from .carte import CAPS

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
    """Vrai si cette liaison a été confirmée comme infranchissable."""
    return carte.essais.get((case, action), 0) >= 1


def liaison_bloquee(carte, case, action):
    """Vérifie les deux sens d'une liaison."""
    dx, dy = DIRECTIONS[action]
    destination = (case[0] + dx, case[1] + dy)

    return (
        bloquee(carte, case, action)
        or bloquee(carte, destination, OPPOSES[action])
    )


def chemin(carte, depart, arrivee, visitees, eviter=()):
    """BFS limité aux cases déjà visitées. Renvoie None si inaccessible."""
    attente = deque([depart])
    precedent = {depart: None}
    action_vers = {}

    while attente:
        courant = attente.popleft()

        if courant == arrivee:
            break

        for action, (dx, dy) in DIRECTIONS.items():
            suivant = (courant[0] + dx, courant[1] + dy)

            if suivant not in visitees or suivant in precedent:
                continue

            # Les murs de la mini-carte ne concernent que la position actuelle.
            if courant == depart and action in eviter:
                continue

            if liaison_bloquee(carte, courant, action):
                continue

            precedent[suivant] = courant
            action_vers[suivant] = action
            attente.append(suivant)

    if arrivee not in precedent:
        return None

    resultat = []
    courant = arrivee

    while courant != depart:
        resultat.append(action_vers[courant])
        courant = precedent[courant]

    return list(reversed(resultat))


def choisir(carte, cibles, cap=None, eviter=(), marge=6):
    """
    Rejoint une frontière connue, puis explore une case inconnue adjacente.

    Le trajet jusqu'à la frontière ne passe que par des cases visitées.
    """
    depart = carte.case(carte.position)
    visitees = set(carte.visites)

    if depart not in visitees:
        visitees.add(depart)

    direction_cap = CAPS.get(cap) if cap else None
    candidats = []

    for origine in visitees:
        trajet = chemin(carte, depart, origine, visitees, eviter)

        if trajet is None:
            continue

        for action, (dx, dy) in DIRECTIONS.items():
            destination = (origine[0] + dx, origine[1] + dy)

            # Une frontière est une case inconnue voisine d'une case connue.
            if destination in visitees:
                continue

            # Ne pas réessayer une liaison déjà confirmée comme bloquée.
            if liaison_bloquee(carte, origine, action):
                continue

            # À la position actuelle, respecter aussi les murs détectés
            # sur la mini-carte du jeu.
            if origine == depart and action in eviter:
                continue

            progression = 0
            if direction_cap:
                progression = (
                    (destination[0] - depart[0]) * direction_cap[0]
                    + (destination[1] - depart[1]) * direction_cap[1]
                )

            frequentation = carte.visites.get(origine, 0)

            # Le cap favorise la progression, sans interdire un détour
            # temporaire dans la direction opposée.
            score = (
                len(trajet)
                + 0.8 * frequentation
                - 1.5 * progression
            )

            itineraire = trajet + [action]
            candidats.append((score, itineraire, destination, origine))

    if not candidats:
        print(
            "[CONTOURNEMENT] aucune frontière accessible "
            "(aucune route connue ou toutes les sorties sont bloquées)",
            flush=True,
        )
        return None

    _, itineraire, destination, origine = min(
        candidats,
        key=lambda element: element[0],
    )

    print(
        f"[CONTOURNEMENT] frontière={origine} "
        f"case_inconnue={destination} itinéraire={itineraire}",
        flush=True,
    )

    return itineraire[0]
