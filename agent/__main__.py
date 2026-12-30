import argparse
import tomllib
from pathlib import Path

from .loop import resoudre
from .memory import Memoire

RACINE = Path(__file__).resolve().parent.parent


def main():
    p = argparse.ArgumentParser(prog="agent")
    p.add_argument("action", choices=["run", "historique"])
    p.add_argument("mission", nargs="?")
    p.add_argument("--sans-sandbox", action="store_true",
                   help="exécute le code généré SANS isolation (déconseillé)")
    a = p.parse_args()
    cfg = tomllib.loads((RACINE / "config.toml").read_text(encoding="utf-8"))
    memoire = Memoire(RACINE / "data" / "agent.db")
    if a.action == "historique":
        for ligne in memoire.historique():
            print(*ligne)
        return
    if not a.mission:
        p.error("indiquez une mission, ex. : run exemple_romain")
    ok = resoudre(RACINE, a.mission, cfg, memoire, isoler=not a.sans_sandbox)
    print("Réussi" if ok else "Échec")
    raise SystemExit(0 if ok else 1)


main()
