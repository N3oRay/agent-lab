"""Mission d'exploration : la carte choisit la direction, Python juge la réussite."""
from agent.explorer import JOURNAL, explorer


def main():
    bilan = explorer(pas=30, objectif=10)
    print("Mission", "réussie" if bilan["atteint"] else "interrompue", ":", bilan["raison"])
    print(f"{bilan['cases_nouvelles']} cases nouvelles en {bilan['pas']} pas ; notes : {JOURNAL}")


if __name__ == "__main__":
    main()
