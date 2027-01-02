"""Explore en suivant la position du personnage sur une carte."""
import argparse
import re
import time
from pathlib import Path

from PIL import Image

from . import carte_jeu, controle, sauvegarde, evaluer
from .observation_filtre import observation_incomplete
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
    return [
        p.strip()
        for p in re.findall(r"You [A-Za-z].*", "\n".join(lignes))
    ]


def noter_messages(texte: str, fichier: Path = JOURNAL) -> list[str]:
    """Ajoute au journal les phrases du jeu (« You see: … ») encore inconnues."""
    connues = (
        set(fichier.read_text(encoding="utf-8").splitlines())
        if fichier.exists()
        else set()
    )
    neuves = []

    for phrase in phrases(texte):
        if observation_incomplete(phrase):
            continue

        ligne = f"- {phrase}"
        if ligne not in connues:
            connues.add(ligne)
            neuves.append(ligne)

    if neuves:
        fichier.parent.mkdir(parents=True, exist_ok=True)
        with fichier.open("a", encoding="utf-8") as f:
            f.write("\n".join(neuves) + "\n")

    return neuves

def decouverte_interessante(lignes: list[str]) -> bool:
    """Détecte une nouvelle mention de personnage ou d'objet."""
    mots = (
        "see:", "found", "picked up", "took",
        "npc", "person", "man", "woman",
        "door", "weapon", "armor", "key",
        "item", "container",
    )
    return any(
        mot in ligne.lower()
        for ligne in lignes
        for mot in mots
    )

def explorer(
    pas: int = 20,
    titre: str = "FALLOUT",
    emplacement: int | None = None,
    objectif: int | None = None,
    cap: str | None = None,
) -> dict:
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
        return zone, normaliser(
            Image.open(controle.capturer(zone, "explorer"))
        )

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
    decouverte = False
    raison = "limite de pas atteinte"

    SEUIL_EVALUATION = 12
    NOUVELLES_CASES_AVANT_REEVALUATION = 5

    derniere_evaluation = 0

    for i in range(1, pas + 1):
        zone, avant = centrer()

        if mode(avant) == "combat":
            raison = "combat engagé"  # traité par agent.combat
            break

        if mode(avant) in A_FERMER:
            # Écran resté ouvert : on le referme.
            verifier()
            agir("fermer", ident, zone)
            zone, avant = centrer()

        if mode(avant) != "exploration":
            raison = f"mode {mode(avant)} non géré"
            break

        point, masque = minicarte()

        matrice = carte_jeu.transformation(carte_jeu.charger())
        murees = set()

        if point and matrice is not None:
            murees = carte_jeu.directions_murees(
                masque, point, CIBLES, matrice
            )

        print(
            f"    carte : point {point}, directions murées : "
            f"{', '.join(sorted(murees)) or ('aucune' if matrice is not None else 'étalonnage en cours')}"
        )

        action = orientation.choisir_exploration(CIBLES, cap, murees)

        verifier()
        clic = agir(action, ident, zone)

        # Un curseur introuvable est une panne, pas un obstacle.
        if not clic:
            chemin = controle.capturer(zone, "curseur_echec")

            with Image.open(chemin) as image:
                etat = controle.type_curseur(image)

            if etat == "unknown":
                pannes += 1
                print("[PANNE CURSEUR] aucune liaison bloquée", flush=True)

                if pannes >= 3:
                    raison = "curseur introuvable après récupération"
                    break

                continue

            if etat == "inaccessible":
                position = carte.case(carte.position)
                carte.essais[position, action] = (
                    carte.essais.get((position, action), 0) + 1
                )
                orientation.enregistrer(FICHIER)

                print(
                    f"[OBSTACLE] liaison bloquée : {position} -> {action}",
                    flush=True,
                )
                continue

            raison = "clic refusé sans obstacle confirmé"
            break

        # Une action réussie remet à zéro les pannes consécutives.
        pannes = 0

        # Attendre la fin de la marche sans imposer 8 secondes.
        precedente = voir()[1]
        stables = 0
        debut = time.monotonic()

        while time.monotonic() - debut < 2.5:
            time.sleep(0.2)
            image = voir()[1]

            if a_change(precedente, image):
                stables = 0
            else:
                stables += 1

            precedente = image

            if stables >= 2:
                break

        # La fin de la marche : deux images identiques de suite.
        _, apres = centrer()

        if mode(apres) != "exploration":
            continue  # traité au début du pas suivant

        mesure = orientation.actualiser(
            action, avant, apres, clic, mesurer=decalage
        )

        if not mesure.fiable:
            raison = mesure.raison
            break

        neuve = mesure.nouvelle_case

        print(
            f"[{i}/{pas}] {action} : déplacement "
            f"({mesure.dx},{mesure.dy}), "
            f"netteté {mesure.nettete:.0f}, "
            f"position={mesure.position}"
            f"{', case nouvelle' if neuve else ''}"
        )

        orientation.enregistrer(FICHIER)

        if point and (abs(mesure.dx) >= 12 or abs(mesure.dy) >= 12):
            nouveau, _ = minicarte()

            if nouveau:
                carte_jeu.apprendre(
                    (-mesure.dx, -mesure.dy),
                    (nouveau[0] - point[0], nouveau[1] - point[1]),
                )

        faits, nouvelles = i, nouvelles + neuve

        messages = percevoir(
            str(controle.DOSSIER / "explorer.png")
        )["messages"]

        lignes_neuves = noter_messages(messages)

        for ligne in lignes_neuves:
            print(f"    noté : {ligne[2:]}")
        # On note si il a y une nouvelle decouverte pour verifier si il est necessaire de recherche encore
        if decouverte_interessante(lignes_neuves):
            decouverte = True

        # Évaluer périodiquement la suffisance de l'exploration.
        cases_visitees = len(carte.visites)

        if (
            cases_visitees >= SEUIL_EVALUATION
            and cases_visitees - derniere_evaluation
            >= (
                NOUVELLES_CASES_AVANT_REEVALUATION
                if derniere_evaluation
                else 0
            )
        ):
            contexte = {
                "zone": titre,
                "cases_visitees": cases_visitees,
                "cases_nouvelles_session": nouvelles,
                "carte": carte.dessin(),
                "messages_observes": messages,
            }

            print(
                f"[ÉVALUATION] {cases_visitees} cases visitées. "
                "Consultation du LLM...",
                flush=True,
            )

            try:
                resultat = evaluer.evaluer(contexte)
                derniere_evaluation = cases_visitees

                print(
                    f"[ÉVALUATION] continuer={resultat.continuer} "
                    f"| confiance={resultat.confiance:.2f} "
                    f"| {resultat.raison}",
                    flush=True,
                )

                if not resultat.continuer:
                    raison = "exploration jugée suffisante"
                    break

            except (ValueError, OSError, RuntimeError) as exc:
                print(
                    f"[ÉVALUATION] Échec : {exc}. "
                    "On continue par sécurité.",
                    flush=True,
                )
                derniere_evaluation = cases_visitees

        if objectif and nouvelles >= objectif:
            raison = "objectif atteint"
            break

    if faits == 0 and pannes > 0 and raison == "limite de pas atteinte":
        raison = "curseur non positionné"

    print(
        f"{len(carte.visites)} cases visitées (@ = position)\n"
        f"{carte.dessin()}"
    )

    return {
        "atteint": raison == "objectif atteint",
        "raison": raison,
        "cases_nouvelles": nouvelles,
        "pas": faits,
        "decouverte_interessante": decouverte,
    }


def main():
    p = argparse.ArgumentParser(prog="agent.explorer")
    p.add_argument("--pas", type=int, default=20)
    p.add_argument(
        "--objectif",
        type=int,
        help="nombre de cases nouvelles à découvrir",
    )
    p.add_argument(
        "--emplacement",
        type=int,
        choices=range(1, 11),
        help="recharge cette sauvegarde et complète la carte existante",
    )
    p.add_argument("--titre", default="FALLOUT")

    a = p.parse_args()

    bilan = explorer(
        a.pas,
        a.titre,
        a.emplacement,
        a.objectif,
    )

    print("Bilan :", bilan)


if __name__ == "__main__":
    main()
