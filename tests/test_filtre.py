from agent.observation_filtre import filtrer_observations


def test_ecarte_les_lectures_ratees_et_garde_les_phrases_completes():
    bonnes = ["- You see: Wall.", "- You see Razlo.", "- You see a dead: Cave Rat.",
              "- You see the remains of: Cave Rat.",
              "- You see nothing out of the ordinary."]
    ratees = ["- You see", "- You se ~", "- You se Rat.", "- You see Cave Rai",
              "- You see eGame Si", "- You se ~ eGame S", "- You see Rat. . ."]
    assert filtrer_observations(bonnes + ratees) == bonnes
