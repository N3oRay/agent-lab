"""Engage la conversation avec un personnage désigné par son nom."""
import argparse
import time

from PIL import Image

from . import arme, controle, sauvegarde
from .explorer import phrases
from .fleche import fleche_vue
from .observer import candidats
from .perception import mode, normaliser, percevoir
from .silhouettes import silhouettes


def points(image, nombre: int) -> list[tuple[int, int]]:
    """Les formes debout d'abord, puis les autres points remarquables."""
    trouves = silhouettes(image)
    for x, y in candidats(image, nombre):
        if all(abs(x - a) > 25 or abs(y - b) > 35 for a, b in trouves):
            trouves.append((x, y))
    # Le personnage du joueur est au centre après la touche Début.
    return [(x, y) for x, y in trouves
            if not (abs(x - 320) < 18 and -50 < y - 190 < 25)][:nombre]


def parler(nom: str, titre: str = "FALLOUT", nombre: int = 14,
           d_abord: tuple[int, int] | None = None) -> bool:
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

    def recentrer():
        verifier()
        sauvegarde.appuyer("Home")
        time.sleep(1)

    def montrer_fleche(x, y) -> bool:
        """Passe en mode flèche si besoin, et le vérifie à l'écran."""
        for essai in range(2):
            if fleche_vue(voir(), x, y):
                return True
            if essai == 0:
                verifier()
                controle.clic_droit()
        return False

    recentrer()
    cibles = points(voir(), nombre)
    if d_abord:  # là où la personne vient d'être vue
        cibles.insert(0, d_abord)
    for n, (x, y) in enumerate(cibles, 1):
        controle.poser(ident, x, y)
        recentrer()  # le passage par le coin a fait défiler la vue
        for dx in (2, -2):  # un frémissement relance la description du jeu
            verifier()
            controle.xdotool("mousemove_relative", "--", str(dx), "0")
        if not montrer_fleche(x, y):
            # Sans flèche confirmée, un clic gauche ferait marcher le personnage.
            print(f"{n}. ({x},{y}) flèche non reconnue : aucun clic.")
            continue
        time.sleep(2)  # le temps que le jeu décrive ce qui est sous la flèche
        fichier = capture()
        Image.open(fichier).save(fichier.with_name(f"parler_{n}.png"))
        messages = phrases(percevoir(str(fichier))["messages"])
        dernier = messages[-1] if messages else ""
        print(f"{n}. ({x},{y}) dernier message : {dernier or 'aucun'}")
        if nom.lower() in dernier.lower():
            print("   clic gauche")
            verifier()
            controle.xdotool("mousedown", "1")
            time.sleep(0.1)
            controle.xdotool("mouseup", "1")
            for _ in range(5):  # le personnage marche jusqu'à son interlocuteur
                time.sleep(1.5)
                if mode(voir()) == "dialogue":
                    print("Conversation ouverte.")
                    return True
            print("   pas de dialogue, point suivant")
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
