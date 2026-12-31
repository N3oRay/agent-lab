"""V3 : observation proche avec détection multi-indices de la silhouette du joueur.

Le personnage est supposé être recentré par la touche Home (repère 640x480).
Aucun clic gauche : les points sont seulement survolés pour lire « You see: … ».
"""
import argparse
import math
import time

import numpy as np
from PIL import Image

from . import controle, sauvegarde
from .explorer import JOURNAL, noter_messages
from .perception import mode, normaliser, percevoir


# Repère du personnage après Home, dans l'image normalisée 640x480.
PERSONNAGE_SECOURS = (336, 273)  # estimation depuis la capture agent_apres.png

# Zone volontairement limitée à la proximité du personnage.
RAYON = 145
CASE = 10
NOMBRE_MAX = 5
MARGE = 32

# Délais courts : l'observation ne change jamais de vue et ne recadre pas
# entre les survols.
DELAI_HOME = 0.25
DELAI_STABILISATION = 0.20
DELAI_SOURIS = 0.05
DELAI_LECTURE = 0.45

# La silhouette du personnage et son hexagone ne sont pas des cibles.
EXCLUSION_X = 30
EXCLUSION_Y_MIN = -60
EXCLUSION_Y_MAX = 25



# Détection expérimentale du joueur par combinaison peau/cheveux/vêtement/ombre.
# La fenêtre de recherche reste proche de l'ancrage estimé sur la capture fournie.
ZONE_RECHERCHE = (260, 195, 415, 350)  # gauche, haut, droite, bas
TAILLE_SILHOUETTE = (36, 52)           # largeur, hauteur approximatives


def detecter_personnage(image: Image.Image) -> dict:
    """Estime le point au sol du joueur sans utiliser le repère rouge.

    Le score combine quatre familles de pixels et leur disposition spatiale.
    C'est un détecteur heuristique à calibrer : il renvoie une confiance et
    peut échouer plutôt que prétendre avoir trouvé le joueur.
    """
    image = normaliser(image).convert("HSV")
    a = np.asarray(image, dtype=np.uint8)
    h, s, v = a[..., 0], a[..., 1], a[..., 2]

    # Palette approximative de la capture : peau chaude, cheveux sombres,
    # vêtement bleu/saturé et ombre sombre peu saturée.
    peau = (((h <= 28) | (h >= 245)) & (s >= 25) & (s <= 175)
            & (v >= 85) & (v <= 245))
    cheveux = (v <= 82) & (s <= 115)
    vetement = (h >= 135) & (h <= 195) & (s >= 65) & (v >= 45)
    ombre = (v <= 62) & (s <= 85)

    gauche, haut, droite, bas = ZONE_RECHERCHE
    largeur, hauteur = TAILLE_SILHOUETTE
    meilleurs = None

    # Recherche autour de la position attendue, sans imposer de point rouge.
    for y0 in range(haut, bas - hauteur - 5, 3):
        for x0 in range(gauche, droite - largeur, 3):
            x1, y1 = x0 + largeur, y0 + hauteur
            p = peau[y0:y1, x0:x1]
            c = cheveux[y0:y0 + 17, x0:x1]
            t = vetement[y0 + 13:y0 + 45, x0:x1]
            o = ombre[y0 + 43:min(y0 + hauteur + 7, 378),
                      max(0, x0 - 5):min(640, x1 + 5)]

            # Densités plafonnées : quelques pixels suffisent pour un indice,
            # mais aucun indice isolé ne peut faire gagner la détection.
            n_peau = min(float(p.mean()) / 0.10, 1.0)
            n_cheveux = min(float(c.mean()) / 0.16, 1.0)
            n_vetement = min(float(t.mean()) / 0.22, 1.0)
            n_ombre = min(float(o.mean()) / 0.18, 1.0) if o.size else 0.0

            # Disposition attendue : cheveux en haut, vêtement au centre,
            # ombre sous le corps. Peau = indice additionnel, pas obligatoire.
            score = (0.18 * n_peau + 0.22 * n_cheveux
                     + 0.38 * n_vetement + 0.22 * n_ombre)

            # Pénalise les fenêtres sans vêtement reconnaissable.
            if n_vetement < 0.15:
                score *= 0.55

            if meilleurs is None or score > meilleurs[0]:
                meilleurs = (score, x0, y0, n_peau, n_cheveux, n_vetement, n_ombre)

    if meilleurs is None:
        return {"position": None, "confidence": 0.0, "reason": "zone_vide"}

    score, x0, y0, n_peau, n_cheveux, n_vetement, n_ombre = meilleurs
    # Le point d'ancrage est sous la silhouette, pas au centre du corps.
    ancrage = (x0 + largeur // 2, min(377, y0 + hauteur + 3))
    confiance = round(float(score), 2)

    # Seuil volontairement prudent : fallback si la combinaison est faible.
    if confiance < 0.42 or n_vetement < 0.15:
        return {
            "position": None, "candidate": ancrage,
            "confidence": confiance, "reason": "confiance_insuffisante",
            "indices": {
                "peau": round(n_peau, 2), "cheveux": round(n_cheveux, 2),
                "vetement": round(n_vetement, 2), "ombre": round(n_ombre, 2),
            },
        }

    return {
        "position": ancrage, "confidence": confiance, "reason": "multi_indices",
        "indices": {
            "peau": round(n_peau, 2), "cheveux": round(n_cheveux, 2),
            "vetement": round(n_vetement, 2), "ombre": round(n_ombre, 2),
        },
    }


def candidats(
    image: Image.Image,
    nombre: int = NOMBRE_MAX,
    rayon: int = RAYON,
    rare: float = 0.02,
    seuil: float = 0.08,
    ancrage: tuple[int, int] | None = None,
) -> list[tuple[int, int]]:
    """Classe les points visuellement atypiques proches du personnage.

    Le score combine la proportion de pixels de couleur rare dans une case
    et la proximité au personnage. Une suppression des voisins évite de
    survoler plusieurs fois le même objet.
    """
    image = normaliser(image)
    a = np.asarray(image.convert("RGB"))[:378, :640] >> 4
    r, v, b = a[..., 0].astype(int), a[..., 1].astype(int), a[..., 2].astype(int)
    code = r * 256 + v * 16 + b

    parts = (
        np.bincount(code.ravel(), minlength=4096) / code.size
    ).reshape(16, 16, 16)

    # Cumul des teintes voisines pour ne pas considérer chaque nuance
    # d'une même couleur comme un objet distinct.
    voisines = sum(
        np.roll(parts, (i, j, k), (0, 1, 2))
        for i in (-1, 0, 1)
        for j in (-1, 0, 1)
        for k in (-1, 0, 1)
    )
    insolite = voisines.ravel()[code]

    hauteur_cases = 378 // CASE
    largeur_cases = 640 // CASE
    cases = insolite[:hauteur_cases * CASE].reshape(
        hauteur_cases, CASE, largeur_cases, CASE
    ).mean(axis=(1, 3))

    px, py = ancrage or PERSONNAGE_SECOURS
    notes = []

    for j, i in zip(*np.nonzero(cases >= seuil)):
        x = int(i) * CASE + CASE // 2
        y = int(j) * CASE + CASE // 2

        dx, dy = x - px, y - py
        distance = math.hypot(dx, dy)

        if distance > rayon:
            continue
        if not (MARGE <= x < 640 - MARGE and MARGE <= y < 378 - MARGE):
            continue

        # Évite le sprite et le repère au sol du joueur.
        if abs(dx) < EXCLUSION_X and EXCLUSION_Y_MIN < dy < EXCLUSION_Y_MAX:
            continue

        # La rareté reste le signal principal ; la proximité départage
        # les candidats de rareté comparable.
        score_proximite = 1.0 - distance / rayon
        score = float(cases[j, i]) * (0.75 + 0.5 * score_proximite)
        notes.append((score, x, y))

    # Sélection distribuée : un candidat par secteur angulaire au premier
    # passage, pour éviter de concentrer les survols sur une seule texture.
    points: list[tuple[int, int]] = []
    secteurs_utilises: set[int] = set()
    notes_triees = sorted(notes, reverse=True)

    for _, x, y in notes_triees:
        angle = math.atan2(y - py, x - px) % (2 * math.pi)
        secteur = int(angle / (2 * math.pi / 8))
        if secteur in secteurs_utilises:
            continue
        if all(math.hypot(x - a, y - b) >= 42 for a, b in points):
            points.append((x, y))
            secteurs_utilises.add(secteur)
        if len(points) >= max(0, nombre):
            break

    # Complète si moins de secteurs contiennent des candidats valides.
    if len(points) < max(0, nombre):
        for _, x, y in notes_triees:
            if (x, y) in points:
                continue
            if all(math.hypot(x - a, y - b) >= 42 for a, b in points):
                points.append((x, y))
            if len(points) >= max(0, nombre):
                break

    return points


def examiner(
    titre: str = "FALLOUT",
    nombre: int = NOMBRE_MAX,
    rayon: int = RAYON,
) -> list[str]:
    """Survole quelques candidats dans la seule vue centrale."""
    if nombre < 0:
        raise ValueError("nombre doit être positif ou nul")
    if rayon <= 0:
        raise ValueError("rayon doit être strictement positif")

    ident, _ = controle.trouver_fenetre(titre)
    controle.activer(ident)

    def verifier():
        if controle.xdotool("getactivewindow") != ident:
            raise SystemExit("Le jeu n'est plus au premier plan : arrêt.")

    def capture():
        verifier()
        _, zone = controle.trouver_fenetre(titre)
        return controle.capturer(zone, "observationproche")

    def observer():
        return controle.curseur(Image.open(capture()))

    def deplacer(dx, dy):
        verifier()
        controle.xdotool("mousemove_relative", "--", str(dx), str(dy))
        time.sleep(DELAI_SOURIS)

    notes: list[str] = []
    try:
        verifier()
        sauvegarde.appuyer("Home")
        time.sleep(DELAI_HOME)
        time.sleep(DELAI_STABILISATION)

        image = normaliser(Image.open(capture()))
        etat = mode(image)
        if etat != "exploration":
            print(f"Mode {etat} : observation proche ignorée.")
            return notes

        detection = detecter_personnage(image)
        ancrage = detection.get("position")
        if ancrage is None:
            ancrage = PERSONNAGE_SECOURS
            source_ancrage = "secours (détection incertaine)"
        else:
            source_ancrage = "silhouette multi-indices"
        print(
            "Détection joueur : "
            f"confiance={detection.get('confidence', 0):.2f} ; "
            f"indices={detection.get('indices', 'indisponibles')}"
        )

        points = candidats(image, nombre=nombre, rayon=rayon, ancrage=ancrage)
        print(
            f"Vue : centre ; ancrage {ancrage} ({source_ancrage}) ; "
            f"{len(points)} candidat(s) dans un rayon de {rayon}px"
        )

        for n, (x, y) in enumerate(points, 1):
            verifier()
            ok, vu = controle.placer(
                (x, y),
                observer,
                deplacer,
                controle.GAIN_SOURIS,
                controle.clic_droit,
            )
            if not ok:
                print(f"{n}. ({x},{y}) non atteint (curseur vu en {vu})")
                continue

            verifier()
            controle.clic_droit()
            try:
                time.sleep(DELAI_LECTURE)
                fichier = capture()
                neuves = noter_messages(percevoir(str(fichier))["messages"])
            finally:
                # Le clic droit referme l'indication de survol.
                if controle.xdotool("getactivewindow") == ident:
                    controle.clic_droit()

            notes.extend(neuves)
            lu = ", ".join(l[2:] for l in neuves) or "rien de nouveau"
            print(f"{n}. ({x},{y}) {lu}")

    finally:
        if controle.xdotool("getactivewindow") == ident:
            sauvegarde.appuyer("Home")

    return notes


def main():
    parser = argparse.ArgumentParser(prog="agent.observationproche")
    parser.add_argument("--nombre", type=int, default=NOMBRE_MAX)
    parser.add_argument("--rayon", type=int, default=RAYON)
    parser.add_argument("--titre", default="FALLOUT")
    args = parser.parse_args()

    notes = examiner(args.titre, args.nombre, args.rayon)
    print(f"{len(notes)} nouvelle(s) note(s) ; journal : {JOURNAL}")


if __name__ == "__main__":
    main()
