import json
import unittest
from unittest.mock import patch

from agent.voyagerzone import decider, executer, valider


class TestVoyagerZone(unittest.TestCase):
    def test_direction_sud(self):
        decision = valider({
            "action": "clique",
            "direction": "sud",
            "raison": "Le dialogue indique que la cible se trouve au sud",
            "confiance": 1.0,
        })
        self.assertEqual(decision.vers_dict(), {
            "action": "clique",
            "direction": "sud",
            "raison": "Le dialogue indique que la cible se trouve au sud",
            "confiance": 1.0,
        })

    def test_quatre_directions_acceptees(self):
        for direction in ("nord", "sud", "est", "ouest"):
            with self.subTest(direction=direction):
                decision = valider({
                    "action": "clique",
                    "direction": direction,
                    "raison": "Indice directionnel",
                    "confiance": 0.8,
                })
                self.assertEqual(decision.direction, direction)

    def test_direction_invalide_refusee(self):
        with self.assertRaises(ValueError):
            valider({
                "action": "clique",
                "direction": "nord-est",
                "raison": "Indice",
                "confiance": 0.8,
            })

    def test_indetermine_sans_direction(self):
        decision = valider({
            "action": "indetermine",
            "direction": "",
            "raison": "Aucun indice cardinal",
            "confiance": 0.2,
        })
        self.assertEqual(decision.vers_dict()["action"], "indetermine")
        self.assertNotIn("direction", decision.vers_dict())

    def test_confiance_hors_limites_refusee(self):
        with self.assertRaises(ValueError):
            valider({
                "action": "clique",
                "direction": "sud",
                "raison": "Indice",
                "confiance": 1.5,
            })

    def test_decider_ne_transmet_que_objectif_et_dialogue(self):
        contexte_recu = {}

        def faux_llm(url, messages, max_tokens, schema):
            contexte_recu.update(json.loads(messages[1]["content"]))
            return json.dumps({
                "action": "clique",
                "direction": "sud",
                "raison": "Le dialogue indique le sud",
                "confiance": 1.0,
            })

        decision = decider({
            "objectif": "trouver Aradesh",
            "dialogue": "Aradesh se trouve au sud",
            "lieux_connus": ["Vault 13", "Shady Sands"],
            "zone_actuelle": "Vault 13",
        }, demander=faux_llm)

        self.assertEqual(contexte_recu, {
            "objectif": "trouver Aradesh",
            "dialogue": "Aradesh se trouve au sud",
        })
        self.assertEqual(decision.direction, "sud")
        self.assertEqual(decision.action, "clique")

    def test_indetermine_ne_declenche_pas_de_clic(self):
        def faux_llm(url, messages, max_tokens, schema):
            return json.dumps({
                "action": "indetermine",
                "direction": "",
                "raison": "Aucun indice",
                "confiance": 0.1,
            })

        with patch("agent.voyagerzone.controle.trouver_fenetre") as trouver:
            resultat = executer(
                {"objectif": "trouver Aradesh", "dialogue": ""},
                demander=faux_llm,
            )
        trouver.assert_not_called()
        self.assertFalse(resultat["clique_effectue"])

    def test_direction_declenche_action_jeu_correspondante(self):
        def faux_llm(url, messages, max_tokens, schema):
            return json.dumps({
                "action": "clique",
                "direction": "sud",
                "raison": "Aradesh est au sud",
                "confiance": 1.0,
            })

        with (
            patch("agent.voyagerzone.controle.trouver_fenetre", return_value=("42", {"left": 0, "top": 0, "width": 640, "height": 480})),
            patch("agent.voyagerzone.controle.activer"),
            patch("agent.voyagerzone.controle.capturer", return_value="capture.png"),
            patch("agent.voyagerzone.Image.open") as ouvrir,
            patch("agent.voyagerzone.mode", return_value="exploration"),
            patch("agent.voyagerzone.normaliser", side_effect=lambda image: image),
            patch("agent.voyagerzone.controle.xdotool", return_value="42"),
            patch("agent.voyagerzone.jouer.agir", return_value=True) as agir,
        ):
            ouvrir.return_value.__enter__.return_value = object()
            resultat = executer(
                {"objectif": "trouver Aradesh", "dialogue": "Aradesh est au sud"},
                demander=faux_llm,
            )

        agir.assert_called_once_with(
            "cliquer_bas", "42",
            {"left": 0, "top": 0, "width": 640, "height": 480},
        )
        self.assertTrue(resultat["clique_effectue"])


if __name__ == "__main__":
    unittest.main()
