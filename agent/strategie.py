"""Gestion déterministe des objectifs et des blocages de l'agent Fallout.

Les règles Python comptabilisent les échecs de progression. Trois échecs
consécutifs suspendent l'objectif ; l'agent passe alors à une exploration
alternative, pilotée par la carte pour éviter les directions déjà essayées.
Les pannes techniques sont suivies séparément et ne consomment pas ce quota.
"""
from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

FICHIER = Path(__file__).resolve().parent.parent / "data" / "strategie.json"
SEUIL_ECHECS = 3


def _cle(texte: str, action: str) -> str:
    if action == "explore":
        return "exploration"
    valeur = unicodedata.normalize("NFKD", texte.lower())
    valeur = "".join(c for c in valeur if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", " ", valeur)).strip() or action


@dataclass
class EtatStrategie:
    objectif_actif: str = ""
    echecs: dict[str, int] = field(default_factory=dict)
    objectifs_suspendus: dict[str, int] = field(default_factory=dict)
    pannes_techniques: dict[str, int] = field(default_factory=dict)
    dernier_changement: str = ""


class Strategie:
    def __init__(self, chemin: Path = FICHIER, seuil: int = SEUIL_ECHECS):
        if seuil < 1:
            raise ValueError("Le seuil doit être supérieur ou égal à 1")
        self.chemin = Path(chemin)
        self.seuil = seuil
        self.etat = EtatStrategie()
        self.charger()

    def charger(self) -> None:
        if not self.chemin.exists():
            return
        try:
            data = json.loads(self.chemin.read_text(encoding="utf-8"))
            self.etat = EtatStrategie(**{
                k: data[k] for k in EtatStrategie.__dataclass_fields__ if k in data
            })
        except (OSError, ValueError, TypeError):
            # Un état corrompu ne doit jamais empêcher le lancement du jeu.
            self.etat = EtatStrategie()

    def reinitialiser_echecs(self, objectif: str = "exploration") -> None:
        """Réinitialise les échecs après une tentative de changement de zone."""
        cle = "exploration" if objectif in ("explore", "exploration") else objectif

        self.etat.echecs[cle] = 0
        self.etat.objectifs_suspendus.pop(cle, None)

        self.enregistrer()

        print(
            f"[STRATÉGIE] Compteur réinitialisé pour {cle}.",
            flush=True,
        )

    def enregistrer(self) -> None:
        self.chemin.parent.mkdir(parents=True, exist_ok=True)
        temporaire = self.chemin.with_suffix(self.chemin.suffix + ".tmp")
        temporaire.write_text(json.dumps(asdict(self.etat), ensure_ascii=False, indent=2), encoding="utf-8")
        temporaire.replace(self.chemin)

    def contexte(self) -> dict[str, Any]:
        bloque = self.etat.objectif_actif in self.etat.objectifs_suspendus
        return {
            "seuil_echecs": self.seuil,
            "objectif_actif": self.etat.objectif_actif,
            "echecs_consecutifs": self.etat.echecs.get(self.etat.objectif_actif, 0),
            "objectifs_suspendus": dict(self.etat.objectifs_suspendus),
            "pannes_techniques": dict(self.etat.pannes_techniques),
            "objectif_actif_suspendu": bloque,
            "regle": ("Objectif suspendu après trois échecs : explorer une autre zone ; "
                      "la carte choisit une direction moins visitée." if bloque else
                      "Poursuivre l'objectif ; au troisième échec de progression, le suspendre."),
        }

    def choisir(self, choix, mode_jeu: str):
        """Applique le repli Python avant exécution si l'objectif est suspendu."""
        cle = _cle(choix.objectif, choix.action)
        if cle in self.etat.objectifs_suspendus and mode_jeu == "exploration":
            from .decision import Decision
            return Decision(
                action="explore",
                objectif="explorer une autre zone pour découvrir une alternative",
                raison=(f"Objectif précédent suspendu après {self.seuil} échecs ; "
                        "repli déterministe vers une zone moins visitée."),
                confiance=1.0,
            )
        self.etat.objectif_actif = cle
        return choix

    def noter(self, choix, resultat: dict) -> dict:
        """Enregistre succès, échec de progression ou panne technique séparément."""
        cle = _cle(choix.objectif, choix.action)
        self.etat.objectif_actif = cle
        panne = not bool(resultat.get("succes")) or bool(resultat.get("panne_technique"))
        details = resultat.get("details")
        bilan = details if isinstance(details, dict) else {}

        if panne:
            self.etat.pannes_techniques[cle] = self.etat.pannes_techniques.get(cle, 0) + 1
            # Une panne technique ne compte pas comme échec de l'objectif.
            return {"type": "panne_technique", "compteur": self.etat.pannes_techniques[cle]}

        self.etat.pannes_techniques[cle] = 0
        if choix.action == "explore":
            progression = bool(bilan.get("decouverte_interessante", False))
            atteint = bool(bilan.get("atteint"))
        elif choix.action == "move":
            # Un clic accepté ne prouve pas que le personnage a atteint sa destination.
            progression = bool(resultat.get("progression_confirmee", False))
            atteint = bool(resultat.get("objectif_atteint", False))
        else:
            progression = True
            atteint = bool(resultat.get("objectif_atteint", False))

        if atteint or progression:
            self.etat.echecs[cle] = 0
            self.etat.objectifs_suspendus.pop(cle, None)
            statut = "objectif_atteint" if atteint else "progression"
        else:
            n = self.etat.echecs.get(cle, 0) + 1
            self.etat.echecs[cle] = n
            statut = "echec_progression"
            if n >= self.seuil:
                self.etat.objectifs_suspendus[cle] = n
                self.etat.dernier_changement = f"{cle} suspendu après {n} échecs"
                statut = "objectif_suspendu"

        self.enregistrer()
        return {"type": statut, "compteur": self.etat.echecs.get(cle, 0),
                "objectif_suspendu": cle in self.etat.objectifs_suspendus}
