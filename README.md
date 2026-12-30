# agent-lab : agent de recherche autonome local

Un agent généraliste basé sur llama.cpp. Chaque problème est une **mission** ;
les solutions validées deviennent des fichiers dans `skills/`.

## Installation (Debian / Mint)

    sudo apt install python3-venv bubblewrap git
    python3 -m venv .venv && . .venv/bin/activate
    pip install pytest
    pytest

## Utilisation

    ./scripts/serveur_coder.sh            # terminal 1
    python -m agent run exemple_romain    # terminal 2
    python -m agent historique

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
