
"""Adaptateur entre le moteur autonome et Fallout 1.

Réutilise les fonctions existantes de controle.py, perception.py et jouer.py.
Les actions de déplacement sont limitées à l'exploration.
"""
import logging
import time

from PIL import Image

from agent import controle
from agent.jouer import CIBLES, agir, a_change, recentrer
from agent.perception import (
    percevoir,
    detecter_ancrage_joueur,
    detecter_presence_joueur,
    comparer_positions_joueur,
)


logger = logging.getLogger("agent.fallout.adapter")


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
        debut = time.monotonic()
        chemin = controle.capturer(zone, nom)
        observation = percevoir(str(chemin))
        logger.info(
            "Capture/perception %s terminée en %.2fs (mode=%s)",
            nom,
            time.monotonic() - debut,
            observation.get("mode"),
        )
        return chemin, observation

    def observe(self):
        """Retourne l'état perceptible du jeu."""
        debut = time.monotonic()
        ident, zone = self._window()
        chemin, observation = self._capture(zone, "agent_observation")
        self._assert_active(ident)

        observation["capture"] = str(chemin)
        logger.info("Observation terminée en %.2fs", time.monotonic() - debut)
        return observation

    def _perform(self, action):
        debut = time.monotonic()
        logger.info("Début action Fallout : %s", action)
        ident, zone = self._window()

        avant_path, avant = self._capture(zone, "agent_avant")
        mode = avant["mode"]

        # Un écran resté ouvert (inventaire, carte…) est d'abord refermé.
        if action in CIBLES and mode in (
            "inventaire", "fouille", "sauvegarde", "carte"
        ):
            agir("fermer", ident, zone)
            time.sleep(1)
            avant_path, avant = self._capture(zone, "agent_avant")
            mode = avant["mode"]

        if action in CIBLES and mode == "exploration":
            recentrer(ident)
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
            # Une croix sur la case visée n'est pas une panne du curseur.
            with Image.open(controle.DOSSIER / "curseur.png") as vue:
                if controle.type_curseur(vue) == "inaccessible":
                    raise RuntimeError("Destination inaccessible.")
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

        with Image.open(avant_path) as image_avant, Image.open(apres_path) as image_apres:
            ecran_modifie = a_change(image_avant, image_apres)

            ancrage_avant = detecter_ancrage_joueur(image_avant)
            ancrage_apres = detecter_ancrage_joueur(image_apres)

            presence_avant = (
                detecter_presence_joueur(image_avant, ancrage_avant["position"])
                if ancrage_avant["position"] is not None
                else {"detected": False, "reason": "cursor_unavailable"}
            )

            presence_apres = (
                detecter_presence_joueur(image_apres, ancrage_apres["position"])
                if ancrage_apres["position"] is not None
                else {"detected": False, "reason": "cursor_unavailable"}
            )

            comparaison = comparer_positions_joueur(
                ancrage_avant["position"],
                ancrage_apres["position"],
            )

            logger.info(
                "[PERCEPTION] comparaison positions=%s",
                comparaison,
            )

        avant["cursor_anchor"] = ancrage_avant
        avant["player_presence_candidate"] = presence_avant

        apres["cursor_anchor"] = ancrage_apres
        apres["player_presence_candidate"] = presence_apres

        logger.info(
            "[PERCEPTION] avant curseur=%s présence=%s",
            ancrage_avant,
            presence_avant,
        )
        logger.info(
            "[PERCEPTION] après curseur=%s présence=%s",
            ancrage_apres,
            presence_apres,
        )

        duree = time.monotonic() - debut
        logger.info(
            "Action %s terminée en %.2fs ; écran_modifié=%s",
            action,
            duree,
            bool(ecran_modifie),
        )

        return {
            "action": action,
            "action_executed": True,
            "screen_changed": bool(ecran_modifie),
            # Compatibilité : ce champ décrit un changement visuel, pas un déplacement.
            "effect_observed": None,
            "movement_candidate": comparaison,
            # Aucun détecteur de position du joueur n'est encore disponible.
            "movement_confirmed": "unknown",
            "before": avant,
            "after": apres,
            "duration_seconds": round(duree, 3),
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
