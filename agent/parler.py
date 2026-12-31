"""Engage la conversation avec un personnage désigné par son nom."""
import argparse
import time

from PIL import Image, ImageChops

from . import arme, controle, sauvegarde
from .explorer import phrases
from .observer import candidats
from .perception import mode, normaliser, percevoir


def icone_apparue(avant, apres, point) -> bool:
    """Une icône surgit à droite de la flèche quand elle reste sur un objet."""
    x, y = point
    boite = (x + 5, y - 15, x + 80, y + 55)
    ecart = ImageChops.difference(avant.crop(boite), apres.crop(boite)).convert("L")
    return sum(ecart.histogram()[30:]) / (75 * 70) > 0.12


def parler(nom: str, titre: str = "FALLOUT", nombre: int = 14) -> bool:
    if not arme.ranger(titre):  # on n'aborde personne l'arme à la main
        return False
    ident, _ = controle.trouver_fenetre(titre)

    def verifier():
        if controle.xdotool("getactivewindow") != ident:
            raise SystemExit("Le jeu n'est plus au premier plan : arrêt.")

    def capture():
        verifier()
        _, zone = controle.trouver_fenetre(titre)
        return controle.capturer(zone, "parler")

    def voir():
        return normaliser(Image.open(capture()))

    def deplacer(dx, dy):
        verifier()
        controle.xdotool("mousemove_relative", "--", str(dx), str(dy))
        time.sleep(0.4)

    def recentrer():
        verifier()
        sauvegarde.appuyer("Home")
        time.sleep(1)

    recentrer()
    # Les plus proches d'abord : on aborde en général son voisin.
    proches = sorted(candidats(voir(), nombre),
                     key=lambda c: (c[0] - 320) ** 2 + (c[1] - 190) ** 2)
    for x, y in proches:
        ok, _ = controle.placer((x, y), lambda: controle.curseur(Image.open(capture())),
                                deplacer, controle.GAIN_SOURIS, controle.clic_droit)
        if not ok:
            continue
        recentrer()
        controle.clic_droit()  # flèche
        aborde = False
        try:
            avant = voir()
            time.sleep(2)
            fichier = capture()
            messages = phrases(percevoir(str(fichier))["messages"])
            # Deux preuves : la flèche est sur un objet, et le dernier message le nomme.
            if (messages and nom.lower() in messages[-1].lower()
                    and icone_apparue(avant, normaliser(Image.open(fichier)), (x, y))):
                print(f"{nom} trouvé en ({x},{y}) : clic.")
                verifier()
                controle.xdotool("mousedown", "1")
                time.sleep(0.1)
                controle.xdotool("mouseup", "1")
                aborde = True
        finally:
            if not aborde and controle.xdotool("getactivewindow") == ident:
                controle.clic_droit()  # retour à l'hexagone
        if aborde:
            for _ in range(8):  # le personnage marche jusqu'à son interlocuteur
                time.sleep(1.5)
                if mode(voir()) == "dialogue":
                    print("Conversation ouverte.")
                    return True
            print("Aucun dialogue après le clic.")
            return False
    print(f"{nom} introuvable autour du personnage.")
    return False


def main():
    p = argparse.ArgumentParser(prog="agent.parler")
    p.add_argument("nom", help="nom affiché par « You see », par exemple Katrina")
    p.add_argument("--titre", default="FALLOUT")
    a = p.parse_args()
    raise SystemExit(0 if parler(a.nom, a.titre) else 1)


if __name__ == "__main__":
    main()
