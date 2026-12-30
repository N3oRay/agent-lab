"""Explore en suivant la position du personnage sur une carte."""
import argparse
import time
from pathlib import Path

from PIL import Image

from . import controle, sauvegarde
from .carte import Carte, decalage
from .infos import point_rouge
from .jouer import CIBLES, a_change, agir
from .perception import mode, normaliser

FICHIER = Path(__file__).resolve().parent.parent / "data" / "carte.json"


def main():
    p = argparse.ArgumentParser(prog="agent.explorer")
    p.add_argument("--pas", type=int, default=20)
    p.add_argument("--emplacement", type=int, choices=range(1, 11),
                   help="recharge cette sauvegarde et complète la carte existante")
    p.add_argument("--titre", default="FALLOUT")
    a = p.parse_args()

    if a.emplacement:
        sauvegarde.lancer("charger", a.emplacement, a.titre)
    carte = Carte.charger(FICHIER) if a.emplacement else Carte()
    ident, _ = controle.trouver_fenetre(a.titre)
    controle.activer(ident)

    def verifier():
        if controle.xdotool("getactivewindow") != ident:
            raise SystemExit("Le jeu n'est plus au premier plan : arrêt.")

    def voir():
        _, zone = controle.trouver_fenetre(a.titre)
        return zone, normaliser(Image.open(controle.capturer(zone, "explorer")))

    def centrer():
        verifier()
        sauvegarde.appuyer("Home")
        time.sleep(1)
        return voir()

    def minicarte():
        verifier()
        sauvegarde.appuyer("Tab")
        time.sleep(1.5)
        point = point_rouge(voir()[1])
        verifier()
        sauvegarde.appuyer("Tab")
        time.sleep(1)
        return point

    def quitter_combat() -> bool:
        """Entrée met fin au combat, sauf si des ennemis sont proches."""
        verifier()
        sauvegarde.appuyer("Return")
        time.sleep(2)
        return mode(voir()[1]) == "exploration"

    for i in range(1, a.pas + 1):
        zone, avant = centrer()
        if mode(avant) == "combat":
            if not quitter_combat():
                print("Combat en cours, ennemis proches : arrêt. Terminez-le à la main.")
                break
            zone, avant = centrer()
        if mode(avant) != "exploration":
            print(f"Mode {mode(avant)} : arrêt.")
            break
        action = carte.choisir(CIBLES)
        verifier()
        clic = agir(action, ident, zone)
        # Attendre la fin de la marche : deux images identiques de suite.
        precedente = voir()[1]
        for _ in range(8):
            time.sleep(1)
            image = voir()[1]
            if not a_change(precedente, image):
                break
            precedente = image
        _, apres = centrer()
        if mode(apres) != "exploration":
            print(f"Mode {mode(apres)} : arrêt.")
            break
        dx, dy, nettete = decalage(avant, apres)
        if nettete < 8:
            print(f"[{i}] {action} : position incertaine, arrêt (nettete {nettete:.0f})")
            break
        # Le décor glisse à l'opposé du déplacement du personnage.
        neuve = carte.noter(action, -dx, -dy) if clic else carte.noter(action, 0, 0)
        print(f"[{i}/{a.pas}] {action} : déplacement ({-dx},{-dy}), netteté {nettete:.0f}"
              f"{', case nouvelle' if neuve else ''}")
        carte.enregistrer(FICHIER)
        if i % 5 == 0:  # repère absolu, pour contrôler la dérive de l'estimation
            print(f"    minicarte : {minicarte()}")

    print(f"{len(carte.visites)} cases visitées (@ = position)\n{carte.dessin()}")


if __name__ == "__main__":
    main()
