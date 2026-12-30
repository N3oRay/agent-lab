
"""Adaptateur entre le moteur autonome et Fallout 1.

Réutilise les fonctions existantes de controle.py, perception.py et jouer.py.
Les actions de déplacement sont limitées à l'exploration.
"""
import time

from PIL import Image

from agent import controle
from agent.jouer import CIBLES, agir, a_change
from agent.perception import percevoir


DIRECTIONS = {
    "north": "cliquer_haut",
    "south": "cliquer_bas",
    "west": "cliquer_gauche",
    "east": "cliquer_droite",
    "north_west": "cliquer_haut_gauche",
    "north_east": "cliquer_haut_droite",
    "south_west": "cliquer_bas_gauche",
    "south_east": "cliquer_bas_droite",
}


class FalloutAdapter:
    def __init__(self, titre="FALLOUT", pause=3.0):
        self.titre = titre
        self.pause = pause
        self._ident = None

    def _assert_active(self, ident):
        if controle.xdotool("getactivewindow") != ident:
            raise RuntimeError(
                "Fallout n'est plus au premier plan. Action interrompue."
            )

    def _window(self):
        try:
            # Première connexion : activation explicite de la fenêtre.
            if self._ident is None:
                ident, _ = controle.trouver_fenetre(self.titre)
                controle.activer(ident)
                self._ident = ident
            else:
                ident = self._ident
                self._assert_active(ident)

            trouve, zone = controle.trouver_fenetre(self.titre)

            if trouve != ident:
                raise RuntimeError("La fenêtre Fallout a changé.")

            self._assert_active(ident)
            return ident, zone

        except SystemExit as exc:
            raise RuntimeError(str(exc)) from exc

    def _capture(self, zone, nom):
        chemin = controle.capturer(zone, nom)
        return chemin, percevoir(str(chemin))

    def observe(self):
        """Retourne l'état perceptible du jeu."""
        ident, zone = self._window()
        chemin, observation = self._capture(zone, "agent_observation")
        self._assert_active(ident)

        observation["capture"] = str(chemin)
        return observation

    def _perform(self, action):
        ident, zone = self._window()

        avant_path, avant = self._capture(zone, "agent_avant")
        mode = avant["mode"]

        if action in CIBLES and mode != "exploration":
            raise RuntimeError(
                f"Déplacement interdit dans le mode : {mode}"
            )

        if action == "inventaire" and mode != "exploration":
            raise RuntimeError(
                f"Ouverture de l'inventaire impossible dans le mode : {mode}"
            )

        if action == "fermer" and mode not in (
            "inventaire", "fouille", "sauvegarde", "carte"
        ):
            raise RuntimeError(
                f"Aucun écran secondaire à fermer : {mode}"
            )

        self._assert_active(ident)

        effectue = agir(action, ident, zone)

        if not effectue:
            raise RuntimeError(
                "Action non exécutée : position du curseur non validée."
            )

        time.sleep(self.pause)
        self._assert_active(ident)

        trouve, zone_apres = controle.trouver_fenetre(self.titre)
        if trouve != ident:
            raise RuntimeError("La fenêtre Fallout a changé.")

        apres_path, apres = self._capture(
            zone_apres, "agent_apres"
        )

        effet = a_change(
            Image.open(avant_path),
            Image.open(apres_path),
        )

        return {
            "action": action,
            "effect_observed": bool(effet),
            "before": avant,
            "after": apres,
        }

    def click_direction(self, direction):
        if direction not in DIRECTIONS:
            raise ValueError(f"Direction inconnue : {direction}")

        return self._perform(DIRECTIONS[direction])

    def open_inventory(self):
        return self._perform("inventaire")

    def close_screen(self):
        return self._perform("fermer")


def register_fallout_tools(registry, titre="FALLOUT", pause=3.0):
    """Enregistre les outils Fallout dans le ToolRegistry."""
    adapter = FalloutAdapter(titre=titre, pause=pause)

    registry.register("fallout_observe", adapter.observe)

    for direction in DIRECTIONS:
        registry.register(
            f"fallout_click_{direction}",
            lambda direction=direction: adapter.click_direction(direction),
        )

    registry.register(
        "fallout_open_inventory",
        adapter.open_inventory,
    )

    registry.register(
        "fallout_close_screen",
        adapter.close_screen,
    )

    return adapter

