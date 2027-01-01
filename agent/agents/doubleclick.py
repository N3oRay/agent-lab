"""Agent de déplacement de secours par double-clic."""
import time

from .. import controle


def executer(cible, ident, zone, boite):
    """Positionne la souris et effectue un double-clic dans Fallout."""

    # Activer explicitement le jeu.
    controle.activer(ident)

    # Convertir la cible du jeu en coordonnées absolues du bureau.
    sx, sy = controle.vers_ecran(*cible, boite, zone)

    # Positionner le pointeur.
    controle.xdotool("mousemove", str(sx), str(sy))
    time.sleep(0.3)

    # Vérifier que le jeu est toujours actif.
    controle.activer(ident)

    # Vérifier la position réellement atteinte.
    position = controle.xdotool("getmouselocation")
    print(
        f"[DOUBLECLICK] cible={cible} écran=({sx},{sy}) "
        f"position={position}",
        flush=True,
    )

    # Envoyer deux clics gauches distincts.
    controle.xdotool("mousedown", "1")
    time.sleep(0.12)
    controle.xdotool("mouseup", "1")

    time.sleep(0.25)

    controle.xdotool("mousedown", "1")
    time.sleep(0.12)
    controle.xdotool("mouseup", "1")

    time.sleep(0.4)
    return True
