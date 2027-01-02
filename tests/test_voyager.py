import json
import unittest

from agent.voyager import Voyage, decider, valider


class TestVoyagerV2(unittest.TestCase):
    def test_direction_sud_pour_retrouver_aradesh(self):
        voyage = valider({
            "objectif": "trouver Aradesh",
            "type": "direction",
            "direction": "sud",
            "cible": "Aradesh",
            "raison": "Le dialogue indique le sud",
            "confiance": 1.0,
        })
        self.assertEqual(voyage.cap, "sud")
        self.assertEqual(voyage.cible, "Aradesh")
        self.assertEqual(
            voyage.vers_dict(),
            {
                "objectif": "trouver Aradesh",
                "type": "direction",
                "raison": "Le dialogue indique le sud",
                "confiance": 1.0,
                "direction": "sud",
                "cible": "Aradesh",
            },
        )
        self.assertNotIn("destination", voyage.vers_dict())

    def test_lieu_connu(self):
        voyage = valider({
            "objectif": "rejoindre Shady Sands",
            "type": "lieu",
            "destination": "Shady Sands",
            "raison": "Le lieu est explicitement nommé",
            "confiance": 0.9,
        })
        self.assertIsNone(voyage.cap)
        self.assertEqual(voyage.vers_dict()["destination"], "Shady Sands")
        self.assertNotIn("direction", voyage.vers_dict())

    def test_objectif_ambigu(self):
        voyage = valider({
            "objectif": "trouver une personne",
            "type": "indetermine",
            "raison": "Aucun indice de direction ou de lieu",
            "confiance": 0.2,
        })
        self.assertIsNone(voyage.cap)
        self.assertEqual(voyage.vers_dict()["type"], "indetermine")

    def test_direction_invalide(self):
        with self.assertRaises(ValueError):
            valider({
                "objectif": "trouver Aradesh",
                "type": "direction",
                "direction": "nord-est",
                "raison": "Indice",
                "confiance": 0.8,
            })

    def test_lieu_sans_destination_refuse(self):
        with self.assertRaises(ValueError):
            valider({
                "objectif": "rejoindre un lieu",
                "type": "lieu",
                "raison": "Indice",
                "confiance": 0.8,
            })

    def test_confiance_hors_limites_refusee(self):
        with self.assertRaises(ValueError):
            valider({
                "objectif": "aller au sud",
                "type": "direction",
                "direction": "sud",
                "raison": "Dialogue",
                "confiance": 1.5,
            })

    def test_decider_ne_transmet_que_objectif_et_dialogue(self):
        contexte_recu = {}

        def faux_llm(url, messages, max_tokens, schema):
            contexte_recu.update(json.loads(messages[1]["content"]))
            return json.dumps({
                "objectif": "trouver Aradesh",
                "type": "direction",
                "direction": "sud",
                "cible": "Aradesh",
                "raison": "Le dialogue indique le sud",
                "confiance": 1.0,
            })

        voyage = decider({
            "objectif": "trouver Aradesh",
            "dialogue": "Aradesh se trouve au sud",
            "lieux_connus": ["Vault 13", "Shady Sands"],
            "zone_actuelle": "Vault 13",
        }, demander=faux_llm)

        self.assertEqual(contexte_recu, {
            "objectif": "trouver Aradesh",
            "dialogue": "Aradesh se trouve au sud",
        })
        self.assertEqual(voyage.direction, "sud")


if __name__ == "__main__":
    unittest.main()
