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
DONE_INVENTAIRE = (518, 320, 533, 335)


def _pixels(image: Image.Image) -> list[tuple]:
    """Pixels d'une image RGB."""
    octets = iter(image.tobytes())
    return list(zip(octets, octets, octets))


def cadre(image: Image.Image) -> tuple[int, int, int, int]:
    """Rectangle du jeu dans la capture, sans les bandes noires."""
    """Retire les bandes noires et ramène à 640x480 (annule l'étirement)."""
    rgb = image.convert("RGB")
    r, g, b = rgb.split()
    lum = Image.eval(r, lambda v: 255 if v >= 8 else 0)
    for canal in (g, b):
        lum.paste(255, mask=Image.eval(canal, lambda v: 255 if v >= 8 else 0))
    # On garde le plus grand bloc continu : le fond d'écran ou la barre des
    # tâches, séparés du jeu par du noir, sont ainsi ignorés.
    l, h = lum.size
    gauche, droite = _plus_long(lum.resize((l, 1), Image.BOX).tobytes(), 100)
    bande = lum.crop((gauche, 0, droite, h))
    haut, bas = _plus_long(bande.resize((1, h), Image.BOX).tobytes(), 40)
    return gauche, haut, droite, bas


def _plus_long(moyennes: bytes, seuil: int) -> tuple[int, int]:
    """Début et fin de la plus longue suite de valeurs au-dessus du seuil."""
    meilleur, debut = (0, 0), None
    for i, v in enumerate(moyennes + b"\0"):
        if v > seuil and debut is None:
            debut = i
        elif v <= seuil and debut is not None:
            if i - debut > meilleur[1] - meilleur[0]:
                meilleur = (debut, i)
            debut = None
    if meilleur == (0, 0):
        raise ValueError("capture entièrement noire")
    return meilleur


def normaliser(image: Image.Image) -> Image.Image:
    """Ramène le jeu à 640x480 (annule l'étirement)."""
    return image.convert("RGB").crop(cadre(image)).resize((640, 480), Image.LANCZOS)


def _ocr(zone: Image.Image, masque, psm: int, extra=()) -> str:
    grand = zone.resize((zone.width * 5, zone.height * 5), Image.BICUBIC)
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
        masque.putdata([255 if min(p) > 110 else 0 for p in _pixels(cellule)])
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
    # Écran Save/Load Game : boutons DONE et CANCEL (restent visibles sous les dialogues).
    if all(_part(image, (x - 7, 351, x + 8, 366), rouge) > 0.05 for x in (399, 503)):
        return "sauvegarde"
    if _part(image, DONE_INVENTAIRE, rouge) > 0.07:
        return "inventaire"
    if _part(image, BOUTON_DONE, rouge) > 0.07:
        return "fouille"
    # Les voyants TURN/CMBT sont plus ternes selon la taille de la fenêtre.
    vert = lambda s: _part(image, COMBAT, lambda r, g, b: g > s and r < 120 and b < 120)
    if vert(170) > 0.01 or vert(110) > 0.02:
        return "combat"
    return "exploration"


def percevoir(chemin: str) -> dict:
    image = normaliser(Image.open(chemin))
    messages = _ocr(image.crop(MESSAGES), lambda r, g, b: g > 120 and r < 150, 6)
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
