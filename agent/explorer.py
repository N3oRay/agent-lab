"""Explore en suivant la position du personnage sur une carte."""
import argparse
import re
import time
from pathlib import Path

from PIL import Image

from . import carte_jeu, controle, sauvegarde
from .carte import decalage
from .orientation import Orientation
from .infos import point_rouge
from .jouer import CIBLES, a_change, agir
from .perception import mode, normaliser, percevoir

FICHIER = Path(__file__).resolve().parent.parent / "data" / "carte.json"
JOURNAL = FICHIER.with_name("journal.md")
A_FERMER = ("inventaire", "fouille", "sauvegarde", "carte")


def phrases(texte: str) -> list[str]:
    """Messages du jeu commençant par « You », dans l'ordre d'affichage."""
    lignes = []
    for brute in filter(None, map(str.strip, texte.splitlines())):
        # Phrase coupée : la ligne précédente n'est pas terminée.
        if lignes and not lignes[-1].endswith((".", "!", "?")) and "You " not in brute:
            lignes[-1] += " " + brute
        else:
            lignes.append(brute)
    return [p.strip() for p in re.findall(r"You [A-Za-z].*", "\n".join(lignes))]


def noter_messages(texte: str, fichier: Path = JOURNAL) -> list[str]:
    """Ajoute au journal les phrases du jeu (« You see: … ») encore inconnues."""
    connues = set(fichier.read_text(encoding="utf-8").splitlines()) if fichier.exists() else set()
    neuves = []
    for phrase in phrases(texte):
        ligne = f"- {phrase}"
        if ligne not in connues:
            connues.add(ligne)
            neuves.append(ligne)
    if neuves:
        fichier.parent.mkdir(parents=True, exist_ok=True)
        with fichier.open("a", encoding="utf-8") as f:
            f.write("\n".join(neuves) + "\n")
    return neuves


def explorer(pas: int = 20, titre: str = "FALLOUT", emplacement: int | None = None,
             objectif: int | None = None, cap: str | None = None) -> dict:
    """Explore vers l'inconnu ; s'arrête à `objectif` cases nouvelles ou après `pas`."""
    if emplacement:
        sauvegarde.lancer("charger", emplacement, titre)
    orientation = Orientation.charger(FICHIER)
    carte = orientation.carte
    if emplacement:
        # Le chargement d’une sauvegarde du jeu nécessite un nouvel ancrage local.
        carte.position = (0, 0)
    ident, _ = controle.trouver_fenetre(titre)
    controle.activer(ident)

    def verifier():
        if controle.xdotool("getactivewindow") != ident:
            raise SystemExit("Le jeu n'est plus au premier plan : arrêt.")

    def voir():
        _, zone = controle.trouver_fenetre(titre)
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
        image = voir()[1]
        if mode(image) != "carte":
            return None, None
        verifier()
        sauvegarde.appuyer("Tab")
        time.sleep(1)
        return point_rouge(image), carte_jeu.murs(image)

    nouvelles, pannes, faits = 0, 0, 0
    raison = "limite de pas atteinte"
    for i in range(1, pas + 1):
        zone, avant = centrer()
        if mode(avant) == "combat":
            raison = "combat engagé"  # traité par agent.combat
            break
        if mode(avant) in A_FERMER:  # écran resté ouvert : on le referme
            verifier()
            agir("fermer", ident, zone)
            zone, avant = centrer()
        if mode(avant) != "exploration":
            raison = f"mode {mode(avant)} non géré"
            break
        point, masque = minicarte()  # la carte du jeu d'abord
        matrice = carte_jeu.transformation(carte_jeu.charger())
        murees = set()
        if point and matrice is not None:
            murees = carte_jeu.directions_murees(masque, point, CIBLES, matrice)
        print(f"    carte : point {point}, directions murées : "
              f"{', '.join(sorted(murees)) or ('aucune' if matrice is not None else 'étalonnage en cours')}")
        action = orientation.choisir_exploration(CIBLES, cap, murees)
        verifier()
        clic = agir(action, ident, zone)
        # Un curseur introuvable est une panne, pas un obstacle.
        if not clic:
            chemin = controle.capturer(zone, "curseur_echec")

            with Image.open(chemin) as image:
                position = controle.curseur(image)
                etat = controle.type_curseur(image)

            bien_place = (
                position is not None
                and max(
                    abs(CIBLES[action][0] - position[0]),
                    abs(CIBLES[action][1] - position[1]),
                ) <= controle.TOLERANCE_CURSEUR
            )

            # On ne conclut à une destination inaccessible
            # que si le curseur est réellement sur la cible.
            if bien_place and etat == "inaccessible":
                print(
                    f"[DESTINATION INACCESSIBLE] "
                    f"position={position}, cible={CIBLES[action]}",
                    flush=True,
                )
                raison = "destination non accessible"
                break

            # Curseur absent ou positionnement non validé :
            # on considère cela comme une panne récupérable.
            pannes += 1
            print(
                f"[PANNE POSITIONNEMENT] {pannes}/3 "
                f"position={position}, état={etat}, "
                f"cible={CIBLES[action]}",
                flush=True,
            )

            if pannes >= 3:
                raison = "curseur non positionné après trois tentatives"
                break

            continue
        # Une action réussie remet à zéro les pannes consécutives.
        pannes = 0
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
            continue  # traité au début du pas suivant
        mesure = orientation.actualiser(action, avant, apres, clic, mesurer=decalage)
        if not mesure.fiable:
            raison = mesure.raison
            break
        neuve = mesure.nouvelle_case
        print(f"[{i}/{pas}] {action} : déplacement ({mesure.dx},{mesure.dy}), "
              f"netteté {mesure.nettete:.0f}, position={mesure.position}"
              f"{', case nouvelle' if neuve else ''}")
        orientation.enregistrer(FICHIER)
        if point and (abs(mesure.dx) >= 12 or abs(mesure.dy) >= 12):
            nouveau, _ = minicarte()
            if nouveau:  # le décor glisse à l'opposé de la marche
                carte_jeu.apprendre((-mesure.dx, -mesure.dy),
                                    (nouveau[0] - point[0], nouveau[1] - point[1]))
        faits, nouvelles = i, nouvelles + neuve
        for ligne in noter_messages(percevoir(str(controle.DOSSIER / "explorer.png"))["messages"]):
            print(f"    noté : {ligne[2:]}")
        if objectif and nouvelles >= objectif:
            raison = "objectif atteint"
            break

    if faits == 0 and pannes > 0 and raison == "limite de pas atteinte":
        raison = "curseur non positionné"
    print(f"{len(carte.visites)} cases visitées (@ = position)\n{carte.dessin()}")
    return {"atteint": raison == "objectif atteint", "raison": raison,
            "cases_nouvelles": nouvelles, "pas": faits}


def main():
    p = argparse.ArgumentParser(prog="agent.explorer")
    p.add_argument("--pas", type=int, default=20)
    p.add_argument("--objectif", type=int, help="nombre de cases nouvelles à découvrir")
    p.add_argument("--emplacement", type=int, choices=range(1, 11),
                   help="recharge cette sauvegarde et complète la carte existante")
    p.add_argument("--titre", default="FALLOUT")
    a = p.parse_args()
    bilan = explorer(a.pas, a.titre, a.emplacement, a.objectif)
    print("Bilan :", bilan)


if __name__ == "__main__":
    main()
