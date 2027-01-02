"""Lit une capture de Fallout 1 : mode, PV, classe d'armure, messages."""
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageOps

GABARITS = Path(__file__).resolve().parent.parent / "data" / "chiffres.json"

# Zones exprimées dans un écran ramené à 640x480.
PV = (471, 420, 508, 437)
CA = (471, 455, 508, 472)
MESSAGES = (24, 392, 200, 476)
COMBAT = (580, 413, 638, 478)
BOUTON_DONE = (369, 328, 384, 343)  # écran de fouille
DONE_INVENTAIRE = (518, 330, 533, 345)


def _pixels(image: Image.Image) -> list[tuple]:
    """Pixels d'une image RGB."""
    octets = iter(image.tobytes())
    return list(zip(octets, octets, octets))


def cadre(image: Image.Image) -> tuple[int, int, int, int]:
    """Rectangle du jeu dans la capture de sa fenêtre, sans les bandes noires."""
    rgb = image.convert("RGB")
    r, g, b = rgb.split()
    lum = Image.eval(r, lambda v: 255 if v >= 8 else 0)
    for canal in (g, b):
        lum.paste(255, mask=Image.eval(canal, lambda v: 255 if v >= 8 else 0))
    # Du premier au dernier pixel éclairé : une grotte sombre au milieu de
    # l'image ne doit pas rétrécir le cadre.
    l, h = lum.size
    gauche, droite = _etendue(lum.resize((l, 1), Image.BOX).tobytes(), 20)
    bande = lum.crop((gauche, 0, droite, h))
    haut, bas = _etendue(bande.resize((1, h), Image.BOX).tobytes(), 20)
    return gauche, haut, droite, bas


def _etendue(moyennes: bytes, seuil: int) -> tuple[int, int]:
    """Premier et dernier (exclu) indice au-dessus du seuil."""
    clairs = [i for i, v in enumerate(moyennes) if v > seuil]
    if not clairs:
        raise ValueError("capture entièrement noire")
    return clairs[0], clairs[-1] + 1


def normaliser(image: Image.Image) -> Image.Image:
    """Ramène le jeu à 640x480 (annule l'étirement)."""
    return image.convert("RGB").crop(cadre(image)).resize((640, 480), Image.LANCZOS)


def _ocr(zone: Image.Image, masque, psm: int, extra=(), echelle: int = 5) -> str:
    grand = zone.resize((zone.width * echelle, zone.height * echelle), Image.BICUBIC)
    noir_blanc = Image.new("L", grand.size)
    noir_blanc.putdata([0 if masque(*p) else 255 for p in _pixels(grand)])
    with tempfile.NamedTemporaryFile(suffix=".png") as f:
        ImageOps.expand(noir_blanc, 20, 255).save(f.name)
        r = subprocess.run(["tesseract", f.name, "stdout", "--psm", str(psm), *extra],
                           capture_output=True, text=True, check=True)
    return r.stdout.strip()


def _glyphes(image, zone) -> list[str]:
    """Découpe les 3 chiffres (cellules de 9 pixels) en grilles binaires 8x12."""
    bloc = image.crop(zone)
    glyphes = []
    for i in range(3):
        cellule = bloc.crop((9 + 9 * i, 0, 18 + 9 * i, bloc.height))
        masque = Image.new("L", cellule.size)
        # Blancs, puis jaunes ou rouges quand les PV baissent.
        masque.putdata([255 if max(p) > 110 else 0 for p in _pixels(cellule)])
        boite = masque.getbbox()
        if not boite:
            return []
        petit = masque.crop(boite).resize((8, 12), Image.BILINEAR)
        glyphes.append("".join("1" if v > 127 else "0" for v in petit.tobytes()))
    return glyphes


def _gabarits() -> dict:
    return json.loads(GABARITS.read_text()) if GABARITS.exists() else {}


def _nombre(image, zone) -> int | None:
    connus = _gabarits()
    resultat = ""
    for g in _glyphes(image, zone):
        ecarts = sorted((sum(a != b for a, b in zip(g, m)), c)
                        for c, modeles in connus.items() for m in modeles)
        if not ecarts or ecarts[0][0] > 12:  # chiffre inconnu ou douteux
            return None
        resultat += ecarts[0][1]
    return int(resultat) if resultat else None


def apprendre(chemin: str, pv: str, ca: str):
    """Mémorise les chiffres d'une capture dont on connaît les valeurs."""
    image = normaliser(Image.open(chemin))
    connus = _gabarits()
    for zone, valeur in ((PV, pv), (CA, ca)):
        glyphes = _glyphes(image, zone)
        if len(glyphes) != 3 or not re.fullmatch(r"\d{3}", valeur):
            raise ValueError("3 chiffres attendus, visibles sur la capture")
        for chiffre, g in zip(valeur, glyphes):
            if g not in connus.setdefault(chiffre, []):
                connus[chiffre].append(g)
    GABARITS.parent.mkdir(exist_ok=True)
    GABARITS.write_text(json.dumps(connus))


def _part(image, zone, critere) -> float:
    pixels = _pixels(image.crop(zone))
    return sum(critere(*p) for p in pixels) / len(pixels)


def mode(image) -> str:
    rouge = lambda r, g, b: r > 90 and g < 50 and b < 50
    # Mappemonde : colonne de boutons rouges devant la liste des lieux.
    boutons = sum(
        _part(image, (510, y - 5, 521, y + 6),
              lambda r, g, b: r > 90 and g < r * 0.45 and b < r * 0.45) > 0.12
        for y in (round(68 + 27.6 * i) for i in range(12)))
    if boutons >= 8:
        return "mappemonde"
    # Dialogue : boutons rouges BARTER et TELL ME ABOUT.
    if all(_part(image, (593, y - 6, 606, y + 7), rouge) > 0.2 for y in (337, 413)):
        return "dialogue"
    # Écran Save/Load Game : boutons DONE et CANCEL (restent visibles sous les dialogues).
    if all(_part(image, (x - 7, 351, x + 8, 366), rouge) > 0.05 for x in (399, 503)):
        return "sauvegarde"
    # Carte (Tab) : boutons SCANNER et CANCEL en bas.
    if all(_part(image, (x - 7, 455, x + 8, 470), rouge) > 0.05 for x in (193, 360)):
        return "carte"
    if _part(image, DONE_INVENTAIRE, rouge) > 0.07:
        return "inventaire"
    if _part(image, BOUTON_DONE, rouge) > 0.07:
        return "fouille"
    # Les voyants TURN/CMBT sont plus ternes selon la taille de la fenêtre.
    vert = lambda s: _part(image, COMBAT, lambda r, g, b: g > s and r < 120 and b < 120)
    # Pendant le tour de l'ennemi, les voyants sont rouges.
    rouge_combat = _part(image, COMBAT, lambda r, g, b: r > 170 and g < 90 and b < 90)
    if vert(170) > 0.01 or vert(110) > 0.02 or rouge_combat > 0.008:
        return "combat"
    return "exploration"


def zone_candidate_joueur(
    image: Image.Image,
    curseur: tuple[int, int],
    largeur: int = 64,
    hauteur: int = 75,
) -> Image.Image | None:
    """Extrait la zone située au-dessus du curseur."""
    image = normaliser(image)

    if curseur is None:
        return None

    x, y = curseur
    gauche = max(0, x - largeur // 2)
    droite = min(640, x + largeur // 2)
    haut = max(0, y - hauteur)
    bas = max(0, y - 2)

    if droite <= gauche or bas <= haut:
        return None

    return image.crop((gauche, haut, droite, bas))

def detecter_presence_joueur(
    image: Image.Image,
    curseur: tuple[int, int],
) -> dict:
    """
    Recherche une silhouette au-dessus du curseur accessible.

    Détecteur expérimental : ne confirme pas encore l'identité
    du personnage, seulement une présence compatible.
    """
    zone = zone_candidate_joueur(image, curseur)

    if zone is None:
        return {
            "detected": False,
            "confidence": 0.0,
            "reason": "zone_invalide",
        }

    gris = zone.convert("L")
    largeur, hauteur = gris.size

    # Analyse de la densité de transitions de luminosité.
    transitions = 0
    total = 0

    for y in range(1, hauteur):
        for x in range(1, largeur):
            courant = gris.getpixel((x, y))
            gauche = gris.getpixel((x - 1, y))
            haut = gris.getpixel((x, y - 1))

            if abs(courant - gauche) > 35:
                transitions += 1

            if abs(courant - haut) > 35:
                transitions += 1

            total += 2

    densite = transitions / total if total else 0.0

    # Le décor seul ne suffit pas : on exige une densité
    # de contours minimale, à calibrer sur les captures.
    detecte = densite > 0.02

    return {
        "detected": detecte,
        "score": round(min(densite / 0.05, 1.0), 2),
        "edge_density": round(densite, 3),
        "reason": "silhouette_candidate" if detecte else "no_candidate",
    }

def comparer_positions_joueur(
    position_avant: tuple[int, int] | None,
    position_apres: tuple[int, int] | None,
    seuil: float = 12.0,
) -> dict:
    """
    Compare deux positions estimées du personnage.
    Ne confirme un déplacement que si les deux positions existent
    et que leur distance dépasse le seuil.
    """
    if position_avant is None or position_apres is None:
        return {
            "movement_confirmed": False,
            "reason": "position_missing",
            "distance": None,
        }

    dx = position_apres[0] - position_avant[0]
    dy = position_apres[1] - position_avant[1]
    distance = (dx ** 2 + dy ** 2) ** 0.5

    return {
        "movement_confirmed": distance > seuil,
        "reason": "position_changed" if distance > seuil else "position_stable",
        "distance": round(distance, 2),
        "delta": (dx, dy),
    }

def detecter_ancrage_joueur(image: Image.Image) -> dict:
    """
    Détecte le curseur rouge accessible servant de repère
    à la position au sol du joueur.

    Cette fonction fournit une position candidate :
    elle ne confirme pas à elle seule que le personnage
    est bien associé au curseur.
    """
    image = normaliser(image)

    rouge = image.convert("RGB")
    pixels = rouge.load()
    largeur, hauteur = rouge.size

    points = []

    for y in range(378):
        for x in range(640):
            r, g, b = pixels[x, y]

            if r > 140 and g < 50 and b < 50:
                points.append((x, y))

    if not points:
        return {
            "position": None,
            "cursor_type": "unknown",
            "confidence": 0.0,
        }

    gauche = min(x for x, _ in points)
    droite = max(x for x, _ in points)
    haut = min(y for _, y in points)
    bas = max(y for _, y in points)

    largeur_bbox = droite - gauche + 1
    hauteur_bbox = bas - haut + 1

    if not (8 <= largeur_bbox <= 45 and 5 <= hauteur_bbox <= 30):
        return {
            "position": None,
            "cursor_type": "unknown",
            "confidence": 0.0,
        }

    # Recherche d'une croix sombre dans l'hexagone.
    # Même logique de détection que controle.type_curseur().
    droite_exclue = droite + 1
    bas_exclu = bas + 1

    def pixel_sombre(x, y):
        r, g, b = pixels[x, y]
        return max(r, g, b) < 85

    def diagonale_presente(inverse=False):
        points_sombres = 0

        for t in (0.25, 0.35, 0.45, 0.55, 0.65, 0.75):
            x = round(gauche + largeur_bbox * t)

            if inverse:
                y = round(bas_exclu - hauteur_bbox * t)
            else:
                y = round(haut + hauteur_bbox * t)

            trouve = any(
                pixel_sombre(px, py)
                for px in range(
                    max(gauche, x - 1),
                    min(droite_exclue, x + 2),
                )
                for py in range(
                    max(haut, y - 1),
                    min(bas_exclu, y + 2),
                )
            )

            if trouve:
                points_sombres += 1

        return points_sombres

    centre_x = (gauche + droite) // 2
    centre_y = (haut + bas) // 2

    centre_sombre = any(
        pixel_sombre(x, y)
        for x in range(centre_x - 1, centre_x + 2)
        for y in range(centre_y - 1, centre_y + 2)
    )

    diagonale_1 = diagonale_presente()
    diagonale_2 = diagonale_presente(inverse=True)

    inaccessible = (
        diagonale_1 >= 4
        and diagonale_2 >= 4
        and centre_sombre
    )

    return {
        "position": (
            (gauche + droite) // 2,
            (haut + bas) // 2,
        ),
        "cursor_type": (
            "inaccessible" if inaccessible else "accessible"
        ),
        "confidence": 0.7,
    }

def percevoir(chemin: str) -> dict:
    brut = Image.open(chemin).convert("RGB")
    image = normaliser(brut)
    # Le texte est lu à la résolution d'origine : réduit à 640x480, « Wall »
    # devenait « Boil ».
    jeu = brut.crop(cadre(brut))
    fx, fy = jeu.width / 640, jeu.height / 480
    g, h, d, b = MESSAGES
    texte = jeu.crop((round(g * fx), round(h * fy), round(d * fx), round(b * fy)))
    messages = _ocr(texte, lambda r, g, b: g > 150 and r < 150, 6, echelle=2)
    return {"mode": mode(image), "pv": _nombre(image, PV), "ca": _nombre(image, CA),
            "messages": messages}


if __name__ == "__main__":
    args = sys.argv[1:]
    if args[:1] == ["apprendre"] and len(args) == 4:
        apprendre(*args[1:])
        print("Chiffres connus :", "".join(sorted(_gabarits())))
    else:
        for chemin in args:
            print(chemin, json.dumps(percevoir(chemin), ensure_ascii=False))
