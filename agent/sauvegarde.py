"""Sauvegarde et chargement rapides, avec validation des écrans par Entrée."""
import argparse
import time

from PIL import Image

from . import controle
from .perception import mode, normaliser


def appuyer(touche: str):
    controle.xdotool("keydown", touche)
    time.sleep(0.1)
    controle.xdotool("keyup", touche)


def valider(lire_mode, appui, maximum: int = 4, pause: float = 1.5) -> bool:
    """Entrée tant qu'un écran de sauvegarde est affiché (emplacement, nom, confirmation)."""
    for _ in range(maximum):
        time.sleep(pause)
        if lire_mode() != "sauvegarde":
            return True
        appui("Return")
    time.sleep(pause)
    return lire_mode() != "sauvegarde"


def lancer(action: str, emplacement: int | None = None, titre: str = "FALLOUT"):
    ident, _ = controle.trouver_fenetre(titre)
    controle.activer(ident)

    def appui(touche):
        if controle.xdotool("getactivewindow") != ident:
            raise SystemExit("Le jeu n'est plus au premier plan : arrêt.")
        appuyer(touche)

    def lire_mode():
        _, zone = controle.trouver_fenetre(titre)
        return mode(normaliser(Image.open(controle.capturer(zone, "sauvegarde"))))

    appui({"sauver": "F6", "charger": "F7"}[action])
    time.sleep(1.5)
    if emplacement and lire_mode() == "sauvegarde":
        for _ in range(10):  # remonter en haut de la liste, puis descendre
            appui("Up")
        for _ in range(emplacement - 1):
            appui("Down")
    if not valider(lire_mode, appui):
        raise SystemExit("L'écran de sauvegarde est resté ouvert : arrêt.")
    time.sleep(2)


def main():
    p = argparse.ArgumentParser(prog="agent.sauvegarde")
    p.add_argument("action", choices=["sauver", "charger"])
    p.add_argument("--emplacement", type=int, choices=range(1, 11))
    p.add_argument("--titre", default="FALLOUT")
    a = p.parse_args()
    lancer(a.action, a.emplacement, a.titre)
    print("Terminé")


if __name__ == "__main__":
    main()
