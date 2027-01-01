"""Moteur commun d'observation : amène la flèche sur des points et lit « You see ».

Aucun clic gauche. La position de la flèche est vérifiée à l'écran à chaque point.
"""
import time

from PIL import Image, ImageChops

from . import controle, sauvegarde
from .explorer import noter_messages, phrases
from .fleche import fleche_vue
from .perception import MESSAGES, mode, normaliser, percevoir

VUES = {"centre": None, "bas": "Down", "haut": "Up", "gauche": "Left", "droite": "Right"}
CRANS = 8  # appuis sur la touche fléchée pour changer de vue
ATTENTE = 2.0  # secondes au plus avant de conclure que rien n'est décrit


def survoler(titre: str, choisir_points, vues=("centre",), patience: int | None = None,
             vus: list | None = None, modes=("exploration",)) -> list[str]:
    """`choisir_points(image 640x480)` donne les points ; renvoie les notes neuves.

    `patience` : abandonne une vue après autant de points muets à la suite.
    `vus` reçoit (vue, x, y, phrase) pour tout ce qui est décrit, même déjà connu.
    """
    ident, _ = controle.trouver_fenetre(titre)
    controle.activer(ident)

    def verifier():
        if controle.xdotool("getactivewindow") != ident:
            raise SystemExit("Le jeu n'est plus au premier plan : arrêt.")

    def capture():
        verifier()
        _, zone = controle.trouver_fenetre(titre)
        return controle.capturer(zone, "survol")

    def voir():
        return normaliser(Image.open(capture()))

    def cadrer(vue):
        verifier()
        sauvegarde.appuyer("Home")
        time.sleep(0.3)
        for _ in range(CRANS if VUES[vue] else 0):
            verifier()
            sauvegarde.appuyer(VUES[vue])
            time.sleep(0.08)
        time.sleep(0.3)

    def fremir():  # relance la description du jeu
        for dx in (2, -2):
            verifier()
            controle.xdotool("mousemove_relative", "--", str(dx), "0")

    notes, position, en_fleche = [], None, False

    def viser(x, y, vue) -> bool:
        nonlocal position, en_fleche
        if position:  # trajet direct : rapide, et la vue ne bouge pas
            controle.deplacer_souris(ident, x - position[0], y - position[1])
            fremir()
            if fleche_vue(voir(), x, y):
                return True
        controle.poser(ident, x, y)  # repère absolu, par le coin de l'écran
        cadrer(vue)
        fremir()
        if fleche_vue(voir(), x, y):
            en_fleche = True
            return True
        for _ in range(2):  # en combat, la souris a trois modes
            verifier()
            controle.clic_droit()
            en_fleche = fleche_vue(voir(), x, y)
            if en_fleche:
                break
        return en_fleche

    try:
        for vue in vues:
            cadrer(vue)
            image = voir()
            if mode(image) not in modes:
                print(f"Mode {mode(image)} : rien à examiner.")
                break
            points = choisir_points(image)
            print(f"Vue : {vue}, {len(points)} point(s)")
            muets = 0
            for n, (x, y) in enumerate(points, 1):
                if patience and muets >= patience:
                    print(f"{muets} points muets : vue terminée")
                    break
                avant = voir().crop(MESSAGES)
                if not viser(x, y, vue):
                    position = None
                    print(f"{n}. ({x},{y}) flèche non reconnue")
                    muets += 1
                    continue
                position = (x, y)
                fin = time.monotonic() + ATTENTE
                while True:
                    fichier = capture()
                    apres = normaliser(Image.open(fichier)).crop(MESSAGES)
                    change = ImageChops.difference(avant, apres).getbbox() is not None
                    if change or time.monotonic() >= fin:
                        break
                    time.sleep(0.2)
                texte = percevoir(str(fichier))["messages"] if change else ""
                neuves = noter_messages(texte) if change else []
                decrit = phrases(texte)
                if decrit and vus is not None:
                    vus.append((vue, x, y, decrit[-1]))
                muets = 0 if neuves else muets + 1
                notes += neuves
                lu = ", ".join(l[2:] for l in neuves) or "rien de nouveau"
                print(f"{n}. ({x},{y}) {lu}")
    finally:
        if controle.xdotool("getactivewindow") == ident:
            if en_fleche:
                controle.clic_droit()  # retour au mode déplacement
            sauvegarde.appuyer("Home")
            time.sleep(0.3)
            fremir()  # l'hexagone ne se redessine qu'après un mouvement
    return notes
