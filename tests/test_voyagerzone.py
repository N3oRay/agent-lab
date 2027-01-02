import json
import unittest

from agent.voyagerzone import decider, valider


class TestVoyagerZone(unittest.TestCase):
    def test_direction_sud(self):
        decision = valider({
            "action": "direction",
            "direction": "sud",
            "raison": "Le dialogue indique que la cible se trouve au sud",
            "confiance": 1.0,
        })
        self.assertEqual(decision.vers_dict(), {
            "action": "direction",
            "direction": "sud",
            "raison": "Le dialogue indique que la cible se trouve au sud",
            "confiance": 1.0,
        })

    def test_quatre_directions_acceptees(self):
        for direction in ("nord", "sud", "est", "ouest"):
            with self.subTest(direction=direction):
                decision = valider({
                    "action": "direction",
                    "direction": direction,
                    "raison": "Indice directionnel",
                    "confiance": 0.8,
                })
                self.assertEqual(decision.direction, direction)

    def test_direction_invalide_refusee(self):
        with self.assertRaises(ValueError):
            valider({
                "action": "direction",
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
                "action": "direction",
                "direction": "sud",
                "raison": "Indice",
                "confiance": 1.5,
            })

    def test_decider_ne_transmet_que_objectif_et_dialogue(self):
        contexte_recu = {}

        def faux_llm(url, messages, max_tokens, schema):
            contexte_recu.update(json.loads(messages[1]["content"]))
            return json.dumps({
                "action": "direction",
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


if __name__ == "__main__":
    unittest.main()
