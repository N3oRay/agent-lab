"""Orchestrateur autonome : le modèle arbitre, les modules spécialisés exécutent."""
from __future__ import annotations

import json
import time
from pathlib import Path

from PIL import Image

from . import combat, decision, objectifs, progression, rencontres
from .perception import mode, normaliser, percevoir

RACINE = Path(__file__).resolve().parent.parent
DESTINATIONS = {
    "haut": "cliquer_haut", "nord": "cliquer_haut",
    "bas": "cliquer_bas", "sud": "cliquer_bas",
    "gauche": "cliquer_gauche", "ouest": "cliquer_gauche",
    "droite": "cliquer_droite", "est": "cliquer_droite",
    "haut gauche": "cliquer_haut_gauche", "nord-ouest": "cliquer_haut_gauche",
    "haut droite": "cliquer_haut_droite", "nord-est": "cliquer_haut_droite",
    "bas gauche": "cliquer_bas_gauche", "sud-ouest": "cliquer_bas_gauche",
    "bas droite": "cliquer_bas_droite", "sud-est": "cliquer_bas_droite",
}


def _contexte(titre: str, ident: str, historique: list[dict]) -> tuple[dict, dict]:
    from . import controle, explorer
    from .orientation import Orientation
    from .perception import percevoir
    if controle.xdotool("getactivewindow") != ident:
        raise RuntimeError("Fallout n'est plus au premier plan.")
    _, zone = controle.trouver_fenetre(titre)
    chemin = controle.capturer(zone, "decision")
    etat = percevoir(str(chemin))
    journal = explorer.JOURNAL
    notes = journal.read_text(encoding="utf-8").splitlines()[-15:] if journal.exists() else []
    contexte = {
        "jeu": etat,
        "orientation": Orientation.charger(explorer.FICHIER).etat(),
        "observations_recentes": notes,
        "historique_actions": historique[-4:],
        "regles": [
            "Tout déplacement doit servir un objectif explicite.",
            "Sans objectif concret, explorer pour en découvrir.",
            "Avant de parler à un personnage, ranger l'arme.",
            "Ne pas répéter une action qui n'a produit aucun effet.",
        ],
    }
    return contexte, zone


def _actions(mode_jeu: str) -> list[str]:
    if mode_jeu == "dialogue":
        return ["talk", "observe"]
    if mode_jeu == "exploration":
        # Pas d'attaque tant qu'un exécuteur de combat dédié n'est pas disponible.
        return ["observe", "move", "talk", "explore"]
    # Les écrans secondaires et le combat ne sont pas pilotés par des clics
    # génériques : l'observation permet au modèle de réévaluer sans risque.
    return ["observe"]


# Ce qui ne justifie pas un examen complet.
DECOR = ("wall", "scrub", "tire", "weather vane", "yourself")


from .observation_filtre import filtrer_observations


def _nouveautes(notes: list[str]) -> list[str]:
    propres = filtrer_observations(notes)

    return [
        n for n in propres
        if not any(mot in n.lower() for mot in DECOR)
    ]


def _selon_observation(actions: list[str], mode_jeu: str, nouveautes: list[str]) -> list[str]:
    """En exploration, l'examen complet n'est proposé que s'il y a du nouveau."""
    if mode_jeu == "exploration" and not nouveautes:
        return [a for a in actions if a != "observe"]
    return actions


def _aller_parler(nom: str) -> decision.Decision:
    return decision.Decision(
        action="talk", objectif=f"parler à {nom}",
        raison="personne visible à qui l'agent n'a pas encore parlé",
        cible=nom, ton="polite", confiance=1.0)


def _sans_bavardage(actions: list[str], mode_jeu: str, cible) -> list[str]:
    """Le modèle recopiait « parler à Seth » : sans personne à aborder, pas de talk."""
    if mode_jeu == "exploration" and not cible:
        return [a for a in actions if a != "talk"]
    return actions


def _executer(choix: decision.Decision, titre: str, ident: str, zone: dict,
              url: str, point: tuple[int, int] | None = None,
              cap: str | None = None) -> dict:
    from . import controle
    from .perception import mode, normaliser
    print(f"[ACTION] {choix.action} | objectif={choix.objectif} | "
          f"raison={choix.raison} | ton={choix.ton} | confiance={choix.confiance:.2f}",
          flush=True)
    if controle.xdotool("getactivewindow") != ident:
        raise RuntimeError("Fallout n'est plus au premier plan.")

    if choix.action == "observe":
        courant = mode(normaliser(Image.open(controle.capturer(zone, "avant_decision"))))
        if courant in ("inventaire", "fouille", "sauvegarde", "carte"):
            from . import sauvegarde
            sauvegarde.appuyer("Escape")
            return {"succes": True, "details": f"Fermeture de l'écran {courant}"}
        if courant == "exploration":
            from . import observer
            notes = observer.examiner(titre=titre)
            return {"succes": True, "details": notes[:12]}
        return {"succes": True, "details": f"Observation du mode {courant}, aucune action risquée."}

    if choix.action == "explore":
        from . import explorer
        bilan = explorer.explorer(pas=1, titre=titre, objectif=1, cap=cap)
        panne = "curseur" in bilan.get("raison", "") or "mesure visuelle" in bilan.get("raison", "")
        return {"succes": not panne, "panne_technique": panne, "details": bilan,
                **({"erreur": bilan.get("raison", "Panne technique")} if panne else {})}

    if choix.action == "move":
        cle = DESTINATIONS.get(choix.destination.strip().lower())
        if cle is None:
            return {"succes": False, "erreur":
                    f"Destination non prise en charge : {choix.destination}. "
                    f"Choisir une direction parmi {', '.join(DESTINATIONS)}."}
        from .jouer import agir
        fait = agir(cle, ident, zone)
        return {"succes": bool(fait), "details": f"Déplacement vers {choix.destination}"}

    if choix.action == "talk":
        if mode(normaliser(Image.open(controle.capturer(zone, "avant_decision")))) == "dialogue":
            from . import dialogue
            nombre = dialogue.converser(url=url, titre=titre, maximum=8)
            return {"succes": nombre > 0, "details": f"{nombre} réponse(s) envoyée(s)"}
        cible = choix.cible.strip()
        if not cible:
            return {"succes": False, "erreur": "Aucune cible de conversation."}
        from . import parler, dialogue
        engagee = parler.parler(cible, titre=titre, d_abord=point)
        if engagee:
            nombre = dialogue.converser(url=url, titre=titre, maximum=8)
            return {"succes": nombre > 0, "details": f"Conversation avec {cible}, {nombre} réponse(s)"}
        return {"succes": False, "erreur": f"Impossible d'engager {cible}"}

    if choix.action == "attack":
        return {"succes": False, "erreur":
                "Aucun exécuteur de combat dédié n'est présent ; attaque non effectuée."}
    return {"succes": False, "erreur": f"Action inconnue : {choix.action}"}


def jouer(maximum: int = 50, titre: str = "FALLOUT",
          url: str = "http://127.0.0.1:8090", pause: float = 1.5) -> None:
    from . import controle
    ident, _ = controle.trouver_fenetre(titre)
    controle.activer(ident)
    historique: list[dict] = []
    from .strategie import Strategie
    strategie = Strategie()
    changement_tente = False

    for numero in range(1, maximum + 1):
        contexte, zone = _contexte(titre, ident, historique)
        mode_jeu = contexte["jeu"]["mode"]
        contexte["strategie"] = strategie.contexte()
        if mode_jeu == "mappemonde":
            from . import zonelimite

            bilan = zonelimite.executer(titre=titre, ident=ident, url=url)
            print("[ZONE LIMITE] " + json.dumps(bilan, ensure_ascii=False), flush=True)
            historique.append({"cycle": numero, "action": "zonelimite", "resultat": bilan})
            if bilan.get("sur_mappemonde"):
                print("[ARRÊT] Sur la mappemonde : choisissez ou entrez dans un lieu.",
                      flush=True)
                break
            continue
        if mode_jeu == "combat":  # des règles, pas le modèle
            print("[COMBAT] Début", flush=True)
            avant = progression.charger()["exp_gagnee"]
            termine = combat.combattre(titre)
            bilan = {"succes": termine,
                     "exp": progression.charger()["exp_gagnee"] - avant}
            historique.append({"cycle": numero, "action": "combat", "resultat": bilan})
            print(f"[COMBAT] {'terminé' if termine else 'interrompu'}, "
                  f"+{bilan['exp']} exp", flush=True)
            if not termine:
                print("[ARRÊT] Reprenez la main pour ce combat.", flush=True)
                break
            continue
        nouveautes, cible, but = [], None, None
        if mode_jeu == "exploration":  # coup d'œil autour avant de décider
            from . import explorer, observationproche
            from .orientation import Orientation
            vus = []
            nouveautes = _nouveautes(observationproche.examiner(titre=titre, vus=vus))
            personnes = rencontres.visibles(vus)
            ici = list(Orientation.charger(explorer.FICHIER).carte.position)
            for p in personnes:
                rencontres.noter(p["nom"], vu_en=ici, direction=p["direction"])
            connus = rencontres.charger()
            cible = rencontres.a_aborder(personnes, connus)
            contexte["observation_proche"] = nouveautes
            contexte["personnes_visibles"] = personnes
            contexte["objets_visibles"] = sorted(
                {v[3] for v in vus if not rencontres.nom_personne(v[3])})
            contexte["personnes_connues"] = connus
            deja = [q["nom"] for q in personnes if connus.get(q["nom"], {}).get("parle")]
            if deja:
                print(f"Déjà abordés : {', '.join(deja)} (data/rencontres.json)")
            but = objectifs.actif(connus)
            contexte["objectif_en_cours"] = but
            contexte["exp_gagnee"] = progression.charger()["exp_gagnee"]
        actions = _selon_observation(_actions(mode_jeu), mode_jeu, nouveautes)
        actions = _sans_bavardage(actions, mode_jeu, cible)
        if cible:  # règle Python : le petit modèle préfère toujours explorer
            choix = _aller_parler(cible["nom"])
        elif but:  # un but connu : inutile de demander au modèle où aller
            choix = decision.Decision(
                action="explore",
                objectif=f"trouver {but['qui']} ({but['direction'] or 'lieu inconnu'})",
                raison="objectif tiré d'un dialogue", confiance=1.0)
        else:
            try:
                choix = decision.decider(contexte, url=url, actions_disponibles=actions)
            except (OSError, ValueError, KeyError, TypeError) as erreur:
                print(f"[ARRÊT] Arbitrage impossible : {erreur}", flush=True)
                break

        choix = strategie.choisir(choix, mode_jeu)
        resultat = _executer(choix, titre, ident, zone, url,
                             cible["point"] if cible else None,
                             but["direction"] if but else None)
        if cible and choix.action == "talk":
            fiche = rencontres.charger().get(cible["nom"], {})
            rencontres.noter(cible["nom"], parle=bool(resultat.get("succes")),
                             essais=fiche.get("essais", 0) + 1)
        details = resultat.get("details")

        if isinstance(details, dict) and details.get("raison") == "combat engagé":
            # Être attaqué n'est pas un échec de l'exploration.
            resultat["strategie"] = {
                "type": "combat",
                "compteur": 0,
            }
        else:
            resultat["strategie"] = strategie.noter(choix, resultat)
        entree = {
            "cycle": numero, "action": choix.action, "objectif": choix.objectif,
            "raison": choix.raison, "ton": choix.ton, "resultat": resultat,
        }
        historique.append(entree)
        print("[RÉSULTAT] " + json.dumps(resultat, ensure_ascii=False), flush=True)

        if not resultat.get("succes") and resultat.get("erreur"):
            print("[AVERTISSEMENT] " + resultat["erreur"], flush=True)
        if resultat["strategie"].get("compteur", 0) >= 8:
            # Déplacement ordinaire d'abord ; s'il n'a pas suffi, franchir la limite.
            if not changement_tente:
                from . import changementzone

                print("[CHANGEMENT ZONE] Déclenchement du déplacement forcé.", flush=True)
                bilan = changementzone.executer(titre=titre, ident=ident)
                print("[CHANGEMENT ZONE] " + json.dumps(bilan, ensure_ascii=False),
                      flush=True)
                changement_tente = True
            else:
                from . import zonelimite

                print("[ZONE LIMITE] Toujours bloqué : franchissement de limite.", flush=True)
                bilan = zonelimite.executer(titre=titre, ident=ident, url=url)
                print("[ZONE LIMITE] " + json.dumps(bilan, ensure_ascii=False), flush=True)
                changement_tente = False
                # Sur la mappemonde, le tour suivant reprend le voyage.

            strategie.reinitialiser_echecs("exploration")
        print(f"[PROGRESSION] {progression.charger()['exp_gagnee']} exp gagnés au total")
        time.sleep(pause)


def main():
    import argparse
    parser = argparse.ArgumentParser(prog="python -m jouer_agent")
    parser.add_argument("--pas", type=int, default=50, help="nombre maximal de décisions")
    parser.add_argument("--titre", default="FALLOUT")
    parser.add_argument("--url", default="http://127.0.0.1:8090")
    parser.add_argument("--pause", type=float, default=1.5)
    args = parser.parse_args()
    jouer(args.pas, args.titre, args.url, args.pause)


if __name__ == "__main__":
    main()
