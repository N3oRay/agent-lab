from agent import rencontres


def test_distingue_les_personnes_des_objets():
    assert rencontres.nom_personne("You see Katrina. She has a very pretty smile.") == "Katrina"
    assert rencontres.nom_personne("You see: Weather Vane.") is None


def test_aborde_une_personne_jamais_rencontree(tmp_path):
    vus = [("centre", 240, 165, "You see Katrina. She has a very pretty smile."),
           ("centre", 385, 136, "You see Seth, leader of the guards."),
           ("centre", 398, 86, "You see: Weather Vane.")]
    personnes = rencontres.visibles(vus)
    assert [(p["nom"], p["direction"]) for p in personnes] == [
        ("Katrina", "ouest"), ("Seth", "nord-est")]

    fichier = tmp_path / "r.json"
    rencontres.noter("Katrina", fichier, parle=True)
    assert rencontres.a_aborder(personnes, rencontres.charger(fichier))["nom"] == "Seth"
    rencontres.noter("Seth", fichier, essais=2)
    assert rencontres.a_aborder(personnes, rencontres.charger(fichier)) is None
