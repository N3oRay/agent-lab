"""L'agent écrit sa stratégie, l'essaie en jeu et garde la meilleure."""
import argparse
import shutil
import time
import tomllib
from pathlib import Path

from PIL import Image

from . import controle, sandbox, sauvegarde
from .jouer import CIBLES, a_change, agir, permises, recentrer
from .loop import resoudre
from .memory import Memoire
from .perception import mode, normaliser

RACINE = Path(__file__).resolve().parent.parent

# Outil de départ, volontairement simple : l'agent doit faire mieux.
DEPART = '''def choisir(actions, historique):
    faites = [h[0] for h in historique]
    return min(actions, key=faites.count)
'''
# Contrat écrit par nous : il vérifie la forme, le jeu juge la qualité.
CONTRAT = '''from solution import choisir

A = ["cliquer_haut", "cliquer_bas", "inventaire"]

def test_debut():
    assert choisir(A, []) in A

def test_long_historique():
    h = [["cliquer_haut", False, False], ["cliquer_bas", True, True]] * 20
    assert choisir(A, h) in A

def test_choix_unique():
    assert choisir(["fermer"], [["inventaire", True, False]]) == "fermer"
'''


def enonce(code: str, score: int, journal: list) -> str:
    traces = "\n".join(f"{a} effet={e} nouveau={n}" for a, e, n in journal[-20:])
    return (
        "Écris `choisir(actions: list[str], historique: list) -> str`, la stratégie "
        "d'exploration d'un jeu. Elle renvoie une valeur de `actions`. `historique` "
        "contient des listes [action, effet, nouveau], la plus récente en dernier. "
        f"But : maximiser les lieux nouveaux. Actions de déplacement : {', '.join(CIBLES)}. "
        "Sans import.\n"
        f"Stratégie actuelle (score {score}) :\n{code}\nDernier essai :\n{traces}\n"
        "Corrige sa faiblesse principale."
    )


def nouveau_lieu(image, vus: list) -> bool:
    if all(a_change(ancien, image) for ancien in vus):
        vus.append(image)
        return True
    return False


def essai(dossier: Path, pas: int, titre: str, recharger: bool,
          emplacement: int | None = None) -> list:
    """Joue avec la stratégie de `dossier` et renvoie le journal."""
    ident, _ = controle.trouver_fenetre(titre)
    controle.activer(ident)

    def verifier():
        if controle.xdotool("getactivewindow") != ident:
            raise SystemExit("Le jeu n'est plus au premier plan : arrêt.")

    def voir():
        _, zone = controle.trouver_fenetre(titre)
        return zone, Image.open(controle.capturer(zone, "avant")).copy()

    if recharger:  # même point de départ pour chaque stratégie
        verifier()
        sauvegarde.lancer("charger", emplacement, titre)

    journal, vus = [], [voir()[1]]
    for i in range(1, pas + 1):
        verifier()
        zone, avant = voir()
        m = mode(normaliser(avant))
        if m == "exploration":
            recentrer(ident)
            zone, avant = voir()
        actions = permises(m, [(a, e) for a, e, _ in journal])
        if not actions:
            print(f"Mode {m} non géré : fin de l'essai.")
            break
        action = sandbox.appeler(dossier, actions, journal)
        if action not in actions:
            print("  outil en erreur : action par défaut")
            action = actions[0]
        verifier()
        fait = agir(action, ident, zone)
        time.sleep(3)
        _, apres = voir()
        effet = fait and a_change(avant, apres)
        neuf = bool(effet and action in CIBLES
                    and mode(normaliser(apres)) == "exploration"
                    and nouveau_lieu(apres, vus))
        print(f"  [{i}/{pas}] {action} : {'lieu nouveau' if neuf else 'rien de neuf'}")
        journal.append([action, bool(effet), neuf])
    return journal


def evoluer(racine: Path, cfg: dict, generations: int, jouer, memoire,
            resoudre=resoudre) -> int:
    outils = racine / "outils"
    meilleur = outils / "strategie"
    meilleur.mkdir(parents=True, exist_ok=True)
    fichier = meilleur / "solution.py"
    if not fichier.exists():
        fichier.write_text(DEPART, encoding="utf-8")

    print("Essai de la stratégie actuelle")
    journal = jouer(meilleur)
    score = sum(h[2] for h in journal)
    for g in range(1, generations + 1):
        print(f"Génération {g} : score à battre {score}")
        source, biblio = outils / "demande", outils / "candidats"
        for d in (source, biblio):
            shutil.rmtree(d, ignore_errors=True)
            d.mkdir(parents=True)
        code = fichier.read_text(encoding="utf-8")
        (source / "mission.md").write_text(enonce(code, score, journal), encoding="utf-8")
        (source / "test_solution.py").write_text(CONTRAT, encoding="utf-8")
        if not resoudre(racine, "strategie", cfg, memoire, source=source, bibliotheque=biblio):
            print("Aucun code valide.")
            continue
        candidat = outils / f"generation_{int(time.time())}_{g}"
        candidat.mkdir()
        shutil.copy(biblio / "strategie.py", candidat / "solution.py")
        essai_candidat = jouer(candidat)
        nouveau = sum(h[2] for h in essai_candidat)
        if nouveau > score:
            print(f"Adoptée : {nouveau} > {score}")
            shutil.copy(candidat / "solution.py", fichier)
            score, journal = nouveau, essai_candidat
        else:
            print(f"Rejetée : {nouveau} <= {score}")
    return score


def main():
    p = argparse.ArgumentParser(prog="agent.evoluer")
    p.add_argument("--generations", type=int, default=3)
    p.add_argument("--pas", type=int, default=10)
    p.add_argument("--titre", default="FALLOUT")
    p.add_argument("--emplacement", type=int, choices=range(1, 11),
                   help="emplacement à charger avant chaque essai")
    p.add_argument("--sans-recharge", action="store_true", help="ne pas appuyer sur F7")
    a = p.parse_args()
    cfg = tomllib.loads((RACINE / "config.toml").read_text(encoding="utf-8"))
    score = evoluer(RACINE, cfg, a.generations,
                    lambda d: essai(d, a.pas, a.titre, not a.sans_recharge, a.emplacement),
                    Memoire(RACINE / "data" / "agent.db"))
    print("Meilleur score :", score, "| outil : outils/strategie/solution.py")


if __name__ == "__main__":
    main()
