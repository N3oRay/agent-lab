import unittest

from agent.voyager import Voyage, valider


class TestVoyager(unittest.TestCase):
    def test_direction_sud_pour_retrouver_aradesh(self):
        voyage = valider({
            "objectif": "trouver Aradesh",
            "type": "direction",
            "direction": "sud",
            "destination": "",
            "cible": "Aradesh",
            "raison": "direction indiquée par un dialogue",
            "confiance": 1.0,
        })
        self.assertEqual(voyage.cap, "sud")
        self.assertEqual(voyage.cible, "Aradesh")
        self.assertEqual(voyage.destination, "")

    def test_destination_connue(self):
        voyage = valider({
            "objectif": "rejoindre Shady Sands",
            "type": "lieu",
            "direction": "",
            "destination": "Shady Sands",
            "cible": "",
            "raison": "lieu présent dans les destinations connues",
            "confiance": 0.9,
        })
        self.assertIsNone(voyage.cap)
        self.assertEqual(voyage.destination, "Shady Sands")

    def test_objectif_ambigu(self):
        voyage = valider({
            "objectif": "trouver une personne",
            "type": "indetermine",
            "direction": "",
            "destination": "",
            "cible": "",
            "raison": "aucun indice de direction ou de lieu",
            "confiance": 0.2,
        })
        self.assertIsNone(voyage.cap)

    def test_direction_invalide(self):
        with self.assertRaises(ValueError):
            valider({
                "objectif": "trouver Aradesh", "type": "direction",
                "direction": "nord-est", "destination": "", "cible": "Aradesh",
                "raison": "indice", "confiance": 0.8,
            })

    def test_lieu_sans_destination_refuse(self):
        with self.assertRaises(ValueError):
            valider({
                "objectif": "rejoindre un lieu", "type": "lieu",
                "direction": "", "destination": "", "cible": "",
                "raison": "indice", "confiance": 0.8,
            })

    def test_confiance_hors_limites_refusee(self):
        with self.assertRaises(ValueError):
            valider({
                "objectif": "aller au sud", "type": "direction",
                "direction": "sud", "destination": "", "cible": "",
                "raison": "dialogue", "confiance": 1.5,
            })


if __name__ == "__main__":
    unittest.main()
