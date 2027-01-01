
"""Boucle d'action : observer, choisir, agir, constater l'effet, noter."""
import argparse
import json
import sqlite3
import time
import tomllib
from pathlib import Path

from .agents import doubleclick

from PIL import Image, ImageChops

from . import controle, llm
from .fleche import fleche_vue
from .perception import cadre, mode, normaliser

RACINE = Path(__file__).resolve().parent.parent

# Points cliqués dans le décor (repère 640x480).
CENTRE = (320, 190)  # le personnage, après la touche Début
CIBLES = {
    "cliquer_haut": (320, 110),
    "cliquer_bas": (320, 270),
    "cliquer_gauche": (190, 190),
    "cliquer_droite": (450, 190),
    "cliquer_haut_gauche": (210, 120),
    "cliquer_haut_droite": (430, 120),
    "cliquer_bas_gauche": (210, 260),
    "cliquer_bas_droite": (430, 260),
}

TOLERANCE_CURSEUR = 16


def permises(m: str, historique: list) -> list[str]:
    """Python limite les choix : le modèle ne peut rien faire d'autre."""
    if m in ("inventaire", "fouille", "sauvegarde", "carte"):
        return ["fermer"]

    if m != "exploration":
        return []

    actions = [*CIBLES, "inventaire"]

    # Une action restée sans effet deux fois parmi les six dernières est écartée.
    utiles = [
        a for a in actions
        if sum(h == (a, False) for h in historique[-6:]) < 2
    ]

    return utiles or actions


def choisir(url, m, historique, actions, demander=llm.demander) -> str:
    essais = [a for a, _ in historique]
    defaut = min(actions, key=essais.count)

    if len(actions) == 1:
        return defaut

    passe = "\n".join(
        f"- {a} : {'effet' if ok else 'aucun effet'}"
        for a, ok in historique[-6:]
    ) or "aucune"

    try:
        reponse = demander(
            url,
            [
                {
                    "role": "system",
                    "content": "Tu explores le jeu Fallout. Choisis une action.",
                },
                {
                    "role": "user",
                    "content": (
                        f"Mode : {m}\n"
                        f"Actions passées :\n{passe}\n"
                        f"Actions possibles : {', '.join(actions)}"
                    ),
                },
            ],
            max_tokens=60,
            schema={
                "type": "object",
                "required": ["action"],
                "properties": {"action": {"enum": actions}},
            },
        )

        action = json.loads(reponse)["action"]
        return action if action in actions else defaut

    except (OSError, ValueError, KeyError, TypeError) as e:
        print("Modèle indisponible, choix par défaut :", e)
        return defaut


def a_change(avant, apres) -> bool:
    """Vrai si plus de 0,4 % de la zone de jeu a changé."""
    a, b = (
        normaliser(i).crop((0, 0, 640, 378))
        for i in (avant, apres)
    )

    ecart = (
        ImageChops.difference(a, b)
        .convert("L")
        .point(lambda v: 255 if v > 30 else 0)
    )

    return ecart.histogram()[255] / (640 * 378) > 0.004


def recentrer(ident: str):
    """Touche Début : recentre la vue sur le personnage. Les CIBLES, fixes à
    l'écran, redeviennent alors des déplacements relatifs à lui."""
    if controle.xdotool("getactivewindow") != ident:
        raise RuntimeError("Fallout n'est plus actif.")
    controle.xdotool("keydown", "Home")
    time.sleep(0.1)
    controle.xdotool("keyup", "Home")
    time.sleep(1)


def viser_eclaire(cible, ident: str, zone: dict) -> bool:
    """Repli quand l'hexagone a disparu (sol noir) ou que la case est refusée.

    La souris est posée au pixel près, sur la cible puis à mi-chemin, là où le
    sol est éclairé. On ne change de mode que si la flèche est réellement vue.
    Laisse dans curseur.png la dernière vue montrant l'hexagone : explorer
    note alors la direction comme bloquée au lieu de signaler une panne.
    """
    def voir():
        chemin = controle.capturer(zone, "curseur")
        with Image.open(chemin) as brut:
            return brut.copy(), normaliser(brut), chemin

    hexagone = None
    for part in (1.0, 0.55):
        point = tuple(round(c + part * (b - c)) for c, b in zip(CENTRE, cible))
        controle.poser(ident, *point)
        recentrer(ident)  # le passage par le coin a fait défiler la vue
        for dx in (2, -2):
            controle.xdotool("mousemove_relative", "--", str(dx), "0")
        time.sleep(0.4)
        brut, image, chemin = voir()
        if fleche_vue(image, *point):
            controle.clic_droit()
            brut, image, chemin = voir()
        vu = controle.curseur(brut)
        if vu is None:
            continue
        hexagone = brut
        proche = max(abs(point[0] - vu[0]), abs(point[1] - vu[1])) <= controle.TOLERANCE_CURSEUR
        if proche and controle.type_curseur(brut) == "accessible":
            if controle.xdotool("getactivewindow") != ident:
                raise RuntimeError("Fallout n'est plus actif.")
            print(f"[CLIC] repli : position={vu}, cible={point}", flush=True)
            boite = cadre(brut)
            return doubleclick.executer(point, ident, zone, boite)

    if hexagone:
        hexagone.save(controle.DOSSIER / "curseur.png")
    return False


def agir(action: str, ident: str, zone: dict) -> bool:
    """Exécute une action.

    Pour les déplacements, le clic est autorisé uniquement si :
    - le curseur a été positionné ;
    - sa position est encore dans la tolérance ;
    - son état est reconnu comme accessible ;
    - la fenêtre Fallout est toujours active.
    """

    def appuyer(touche):
        if controle.xdotool("getactivewindow") != ident:
            raise RuntimeError("Fallout n'est plus actif.")

        controle.xdotool("keydown", touche)
        time.sleep(0.1)
        controle.xdotool("keyup", touche)

    if action == "inventaire":
        appuyer("i")
        return True

    if action == "fermer":
        appuyer("Escape")
        return True

    if action not in CIBLES:
        raise ValueError(f"Action inconnue : {action}")

    cible = CIBLES[action]

    boite = cadre(
        Image.open(controle.capturer(zone, "curseur"))
    )

    controle.xdotool(
        "mousemove",
        *map(str, controle.vers_ecran(*cible, boite, zone)),
    )
    time.sleep(0.4)

    def observer():
        position = controle.curseur(
            Image.open(controle.capturer(zone, "curseur"))
        )

        print(
            f"[CURSEUR] position={position} cible={cible}",
            flush=True,
        )

        return position

    def deplacer(dx, dy):
        avant = observer()

        souris_avant = controle.xdotool("getmouselocation", "--shell")

        controle.xdotool(
            "mousemove_relative", "--", str(dx), str(dy)
        )
        time.sleep(0.4)

        souris_apres = controle.xdotool("getmouselocation", "--shell")

        apres = observer()

        print(
            f"[CALIBRATION] delta=({dx},{dy}) "
            f"curseur={avant}->{apres}\n"
            f"[SOURIS SYSTÈME] avant={souris_avant} "
            f"après={souris_apres}",
            flush=True,
        )

    echelle = controle.GAIN_SOURIS

    ok, vu = controle.placer(
        cible,
        observer,
        deplacer,
        echelle,
        controle.clic_droit,
    )

    print(
        f"[POSITIONNEMENT] ok={ok} position={vu} cible={cible}",
        flush=True,
    )

    image_curseur = Image.open(
        controle.capturer(zone, "curseur")
    ).copy()

    vu = controle.curseur(image_curseur)
    etat = controle.type_curseur(image_curseur)

    print(
        f"[VALIDATION] position={vu} cible={cible} état={etat}",
        flush=True,
    )

    if (
        not ok
        or vu is None
        or etat != "accessible"
        or max(
            abs(cible[0] - vu[0]),
            abs(cible[1] - vu[1]),
        ) > controle.TOLERANCE_CURSEUR
    ):
        print(
            "[REPLI] positionnement incertain : double-clic",
            flush=True,
        )
    else:
        print(
            f"[CLIC] destination validée : position={vu}, cible={cible}",
            flush=True,
        )

    print("[DOUBLECLICK] déplacement", flush=True)
    return doubleclick.executer(cible, ident, zone, boite)

    if controle.xdotool("getactivewindow") != ident:
        raise RuntimeError("Fallout n'est plus actif.")

    print(
        f"[CLIC] destination validée : position={vu}, cible={cible}",
        flush=True,
    )

    print("[DOUBLECLICK] tentative de déplacement", flush=True)
    return doubleclick.executer(cible, ident, zone, boite)


def main():
    p = argparse.ArgumentParser(prog="agent.jouer")
    p.add_argument("--pas", type=int, default=10)
    p.add_argument("--titre", default="FALLOUT")
    a = p.parse_args()

    cfg = tomllib.loads(
        (RACINE / "config.toml").read_text(encoding="utf-8")
    )

    (RACINE / "data").mkdir(exist_ok=True)

    db = sqlite3.connect(RACINE / "data" / "agent.db")

    db.execute(
        "CREATE TABLE IF NOT EXISTS actions("
        "id INTEGER PRIMARY KEY, "
        "date TEXT DEFAULT CURRENT_TIMESTAMP, "
        "mode TEXT, action TEXT, effet INTEGER)"
    )

    ident, _ = controle.trouver_fenetre(a.titre)
    controle.activer(ident)

    historique = []

    for pas in range(1, a.pas + 1):
        if controle.xdotool("getactivewindow") != ident:
            print("Le jeu n'est plus au premier plan : arrêt.")
            break

        _, zone = controle.trouver_fenetre(a.titre)

        avant = Image.open(
            controle.capturer(zone, "avant")
        ).copy()

        m = mode(normaliser(avant))
        if m == "exploration":  # jamais sur un autre écran
            recentrer(ident)
            avant = Image.open(controle.capturer(zone, "avant")).copy()
        actions = permises(m, historique)

        if not actions:
            print(f"Mode {m} non géré : arrêt.")
            break

        action = choisir(
            cfg["url"],
            m,
            historique,
            actions,
        )

        print(
            f"[{pas}/{a.pas}] {m} → {action}",
            flush=True,
        )

        if controle.xdotool("getactivewindow") != ident:
            print("Le jeu n'est plus au premier plan : arrêt.")
            break

        fait = agir(action, ident, zone)

        delai_max = 1.5
        intervalle = 0.15
        debut = time.monotonic()

        apres = avant

        while time.monotonic() - debut < delai_max:
            time.sleep(intervalle)

            apres = Image.open(
                controle.capturer(zone, "apres")
            ).copy()

            if a_change(avant, apres):
                break

        effet = fait and a_change(avant, apres)

        print(
            "  effet visuel observé"
            if effet
            else "  aucun effet visuel confirmé",
            flush=True,
        )

        historique.append((action, effet))

        with db:
            db.execute(
                "INSERT INTO actions(mode,action,effet) "
                "VALUES(?,?,?)",
                (m, action, int(effet)),
            )


if __name__ == "__main__":
    main()
