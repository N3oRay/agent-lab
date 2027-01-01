"""Estimation de position et mémoire spatiale persistante de l'agent.

L'orientation s'appuie sur le défilement du décor (odométrie visuelle) et
sur Carte pour mémoriser les cases visitées et les directions sans effet.
Elle ne prétend pas connaître une position absolue dans le monde du jeu.
"""
from __future__ import annotations

import argparse
import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Callable

from PIL import Image

from .carte import Carte, decalage

FICHIER = Path(__file__).resolve().parent.parent / "data" / "carte.json"
SEUIL_NETTETE = 8.0
SEUIL_DEPLACEMENT = 12


@dataclass(frozen=True)
class Mesure:
    dx: int
    dy: int
    nettete: float
    fiable: bool
    mouvement: bool
    position: tuple[int, int]
    case: tuple[int, int]
    nouvelle_case: bool
    raison: str


class Orientation:
    """État spatial persistant, alimenté par les captures avant/après."""

    def __init__(self, carte: Carte | None = None):
        self.carte = carte or Carte()

    @classmethod
    def charger(cls, chemin: Path = FICHIER) -> "Orientation":
        # Toujours reprendre la carte existante, y compris entre deux cycles
        # d'agent.explorer(pas=1). C'était une source majeure de perte de mémoire.
        return cls(Carte.charger(chemin))

    def choisir_exploration(
        self,
        cibles: dict[str, tuple[int, int]],
        cap: str | None = None,
        eviter=(),
    ) -> str:
        from . import contournement

        action = contournement.choisir(
            self.carte,
            cibles,
            cap=cap,
            eviter=eviter,
        )

        if action is not None:
            return action

        # Repli sur l'ancien choix si aucun itinéraire n'est disponible.
        return self.carte.choisir(cibles, cap, eviter)

    def actualiser(
        self,
        action: str,
        avant: Image.Image,
        apres: Image.Image,
        clic_effectue: bool,
        mesurer: Callable = decalage,
    ) -> Mesure:
        dx_decor, dy_decor, nettete = mesurer(avant, apres)
        dx, dy = -dx_decor, -dy_decor  # le décor glisse à l'opposé du joueur
        fiable = float(nettete) >= SEUIL_NETTETE

        if not clic_effectue:
            self.carte.noter(action, 0, 0)
            raison = "clic non effectué"
            mouvement = False
            nouvelle = False
        elif not fiable:
            # Ne jamais inventer une position quand le suivi visuel est ambigu.
            raison = f"mesure visuelle incertaine (netteté {nettete:.1f})"
            mouvement = False
            nouvelle = False
        else:
            mouvement = abs(dx) >= SEUIL_DEPLACEMENT or abs(dy) >= SEUIL_DEPLACEMENT
            nouvelle = self.carte.noter(action, dx, dy)
            raison = "déplacement mesuré" if mouvement else "aucun déplacement détecté"

        return Mesure(
            dx=int(dx), dy=int(dy), nettete=float(nettete), fiable=fiable,
            mouvement=mouvement, position=tuple(self.carte.position),
            case=self.carte.case(self.carte.position), nouvelle_case=bool(nouvelle),
            raison=raison,
        )

    def enregistrer(self, chemin: Path = FICHIER) -> None:
        self.carte.enregistrer(chemin)

    def etat(self) -> dict:
        return {
            "position_estimee": list(self.carte.position),
            "case_actuelle": list(self.carte.case(self.carte.position)),
            "cases_visitees": len(self.carte.visites),
            "visites": {f"{x},{y}": n for (x, y), n in self.carte.visites.items()},
            "essais_sans_effet": {
                f"{x},{y}:{action}": n
                for ((x, y), action), n in self.carte.essais.items()
            },
        }


def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m agent.orientation")
    parser.add_argument("commande", choices=("voir", "carte"), nargs="?", default="voir")
    parser.add_argument("--fichier", type=Path, default=FICHIER)
    args = parser.parse_args()
    orientation = Orientation.charger(args.fichier)
    if args.commande == "carte":
        print(orientation.carte.dessin())
    print(json.dumps(orientation.etat(), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
