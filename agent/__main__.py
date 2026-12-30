import argparse
import tomllib
from pathlib import Path

from .autonome import travailler
from .loop import resoudre
from .memory import Memoire
from .plan import planifier

RACINE = Path(__file__).resolve().parent.parent


def main():
    p = argparse.ArgumentParser(prog="agent")
    p.add_argument("action", choices=["run", "historique", "plan", "auto"])
    p.add_argument("mission", nargs="?")
    p.add_argument("objectif", nargs="?")
    p.add_argument("--minutes", type=int, default=30, help="budget du mode auto")
    p.add_argument("--sans-sandbox", action="store_true",
                   help="exécute le code généré SANS isolation (déconseillé)")
    a = p.parse_args()
    cfg = tomllib.loads((RACINE / "config.toml").read_text(encoding="utf-8"))
    memoire = Memoire(RACINE / "data" / "agent.db")
    if a.action == "historique":
        for ligne in memoire.historique():
            print(*ligne)
        return
    if a.action == "auto":
        if not (a.mission and a.objectif):
            p.error('usage : auto <projet> "objectif"')
        print("Rapport :", travailler(RACINE, a.mission, a.objectif, cfg, memoire,
                                      a.minutes, isoler=not a.sans_sandbox))
        return
    if a.action == "plan":
        if not (a.mission and a.objectif):
            p.error('usage : plan <projet> "objectif"')
        for dossier in planifier(RACINE, a.mission, a.objectif, cfg):
            print("À relire :", dossier.relative_to(RACINE))
        return
    if not a.mission:
        p.error("indiquez une mission, ex. : run exemple_romain")
    ok = resoudre(RACINE, a.mission, cfg, memoire, isoler=not a.sans_sandbox)
    print("Réussi" if ok else "Échec")
    raise SystemExit(0 if ok else 1)


main()
