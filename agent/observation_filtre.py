
"""Filtrage prudent des observations OCR."""
from __future__ import annotations

import re


def normaliser_texte(texte: str) -> str:
    return re.sub(r"\s+", " ", texte).strip()


# Un « You see » complet : nom avec majuscule et point final.
VU_COMPLET = re.compile(
    r"You see(?:(?::| a dead:| the remains of:)? [A-Z].*| nothing out of the ordinary)\."
)


def observation_incomplete(texte: str) -> bool:
    # Les notes du journal commencent par « - ».
    texte = normaliser_texte(texte).removeprefix("- ")

    if not texte:
        return True

    bas = texte.casefold()

    # « You se ~ », « You see eGame » : lecture ratée ou coupée.
    if "egame" in bas:
        return True

    if bas.startswith("you s") and not VU_COMPLET.fullmatch(texte):
        return True

    # Résidus OCR : ponctuation anormale.
    if re.search(r"\.{2,}", texte):
        return True

    if re.search(r"\s\.\s", texte):
        return True

    # Structures grammaticales manifestement inachevées.
    structures_incompletes = (
        r"^you see the remains of\s*:?\s*$",
        r"^you see a dead\s*:?\s*$",
        r"^you were hit for\s*$",
        r"^you see a\s*$",
        r"^you see an\s*$",
    )

    if any(re.match(p, bas) for p in structures_incompletes):
        return True

    # Une ligne se terminant par deux-points attend un contenu.
    if texte.endswith(":"):
        return True

    return False


def filtrer_observations(notes: list[str]) -> list[str]:
    resultat = []
    deja_vues = set()

    for note in notes:
        propre = normaliser_texte(note)

        if observation_incomplete(propre):
            continue

        cle = propre.casefold()

        if cle not in deja_vues:
            deja_vues.add(cle)
            resultat.append(propre)

    return resultat
