# agent-lab : agent de recherche autonome local

Un agent généraliste basé sur llama.cpp. Chaque problème est une **mission** ;
les solutions validées deviennent des fichiers dans `skills/`.

## Installation (Debian / Mint)

    sudo apt install python3-venv bubblewrap git xdotool x11-utils tesseract-ocr
    python3 -m venv .venv && . .venv/bin/activate
    pip install pytest pillow mss numpy
    pytest

## Utilisation

    ./scripts/serveur_coder.sh            # terminal 1
    python -m agent run exemple_romain    # terminal 2
    python -m agent historique
    python -m agent auto carte "Cartographier des cases hexagonales : voisins, distance, plus court chemin avec obstacles"
    python -m agent.perception apprendre data/captures/avant.png 029 007
    python -m agent.controle clic 320 200      # déplace, vérifie, puis clique
    python -m agent.controle touche i
    python -m agent.controle touche Escape
    python -m agent.controle curseur 320 200
    python -m agent.controle voir
    python -m agent.jouer --pas 8
    python -m agent.evoluer --generations 3 --pas 8



    source .venv/bin/activate && pytest


    # Installation (une fois)
    sudo apt install python3-venv bubblewrap git xdotool x11-utils tesseract-ocr
    python3 -m venv .venv && . .venv/bin/activate
    pip install pytest pillow mss numpy
    pytest


    # Terminal 1 : le modèle
    ./scripts/serveur_coder.sh

    # Terminal 2 : l'agent
    . .venv/bin/activate
    python -m agent.controle voir
    python -m agent.perception apprendre data/captures/avant.png 029 007  # valeurs affichées
    python -m agent.sauvegarde sauver --emplacement 1   # écrase l'emplacement 1
    python -m agent.infos personnage
    python -m agent.explorer --pas 20 --emplacement 1
    python -m agent.jouer --pas 8
    python -m agent.evoluer --generations 3 --pas 8 --emplacement 1


Python 3.11 ou plus récent est requis.

## Nouvelle mission

Créer `missions/<nom>/mission.md` et `missions/<nom>/test_solution.py`
(qui importe `solution`). Le nom sert aussi de nom de fichier dans `skills/`.

## Sécurité

Le code généré s'exécute sans réseau dans bubblewrap. Les tests sont écrits
par vous et montés en lecture seule.

## Feuille de route

- v0.1 : boucle code, test, correction (ce paquet)
- v0.2 : découpage d'un objectif en sous-tâches
- v0.3 : outils (lecture de documents, recherche) et notes avec leurs sources
- v0.4 : vision et actions à l'écran (mission Fallout 1)

Les skills ne sont pas encore réutilisées d'une mission à l'autre.
