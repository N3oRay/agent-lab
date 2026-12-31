"""Range l'arme (touche B) et vérifie à l'écran que la main est vide."""
import argparse
import base64
import time

from PIL import Image, ImageChops, ImageStat

from . import controle, sauvegarde
from .perception import mode, normaliser

# Vignette 30x10 en gris de l'emplacement actif quand il affiche « UNARMED ».
ZONE = (300, 405, 420, 445)
MAIN_VIDE = Image.frombytes("L", (30, 10), base64.b64decode(
    "HR4dHh0cHB0bHR0cGxweHx8fHh8fHBseICAgHyAnS0tOTUtQOkFGQEE3GzlDTUhLTkhLQSlcYV5YTlRTPkBESEZGLDU0LjI3MjI/RUZISUpUYVpRXFZUXGlYPjpARElFPjYwMDEwMDc7PjlCSUpWVF9aVFVcZ3lcRERBPTxHQjg2Mjo5ODUyPDc/SElcXVZQT1lZWGJZO0JBR0RBPjw2Ozw/NzE6Pjk/REA6P0dNS0VFRUBGPEREQkZCPTw8PD88Oi43OTk+Qz0+REhJREJIRkpFQUJCQ0M/MjY+PD02MzE4OjtBQ0VFQkdJQkFHSUY+QkM+PDYwKS04Nzk3KystNzU/PENBPEdERUNJSUlDPz89OjktJyo0NjU2MiwtOjs7Pj07Pj5DPT5JSUlC"
))


def desarme(image) -> bool:
    """image : capture normalisée en 640x480."""
    vue = image.crop(ZONE).convert("L").resize(MAIN_VIDE.size, Image.BOX)
    return ImageStat.Stat(ImageChops.difference(vue, MAIN_VIDE)).mean[0] < 2


def ranger(titre: str = "FALLOUT") -> bool:
    ident, _ = controle.trouver_fenetre(titre)
    controle.activer(ident)

    def voir():
        _, zone = controle.trouver_fenetre(titre)
        return normaliser(Image.open(controle.capturer(zone, "arme")))

    def basculer():
        if controle.xdotool("getactivewindow") != ident:
            raise SystemExit("Le jeu n'est plus au premier plan : arrêt.")
        sauvegarde.appuyer("b")
        time.sleep(1.5)

    image = voir()
    if mode(image) != "exploration":
        print(f"Mode {mode(image)} : impossible de changer de main.")
        return False
    if desarme(image):
        print("Déjà les mains vides.")
        return True
    basculer()
    if desarme(voir()):
        print("Arme rangée.")
        return True
    basculer()  # l'autre main est armée aussi : on revient comme avant
    print("Aucune main libre : retirez une arme dans l'inventaire.")
    return False


def main():
    p = argparse.ArgumentParser(prog="agent.arme")
    p.add_argument("--titre", default="FALLOUT")
    raise SystemExit(0 if ranger(p.parse_args().titre) else 1)


if __name__ == "__main__":
    main()
