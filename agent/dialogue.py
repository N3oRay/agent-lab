"""Conversation : lit la réplique et les réponses, en choisit une, la note."""
import argparse
import json
import re
import time

from PIL import Image

from . import controle, llm, objectifs
from .explorer import JOURNAL
from .perception import _ocr, _pixels, cadre, mode, normaliser

# Zones en coordonnées 640x480.
REPLIQUE = (138, 228, 516, 285)
REPONSES = (133, 334, 530, 455)
PUCE = 12  # largeur de la colonne des puces, à gauche des réponses
CONSIGNE = (
    "You play Fallout 1. Label the tone of each reply toward the character: "
    "polite (calm, cooperative, asks why), neutral, or hostile (threat, defiance, "
    "insult, refusal). Example: 'Why is that?' is polite; 'Make me.' is hostile. "
    "Then choose the best reply to stay safe and learn something. Answer in JSON."
)
TONS = ("polite", "neutral", "hostile")


def _vert(r, g, b):
    # Vert, ou jaune pour la réponse que la souris survole.
    return g > 170 and b < 150


def _zone(jeu, boite):
    """Découpe à la résolution d'origine, où la police reste lisible."""
    fx, fy = jeu.width / 640, jeu.height / 480
    g, h, d, b = boite
    return jeu.crop((round(g * fx), round(h * fy), round(d * fx), round(b * fy)))


def _texte(image) -> str:
    texte = " ".join(_ocr(image, _vert, 6, echelle=4).split())
    return texte.replace("|", "I")  # le I majuscule de la police du jeu


def _debuts(zone, colonne: int, masque) -> list[int]:
    """Première ligne de chaque puce dans la colonne de gauche."""
    lignes = [
        any(masque(*p) for p in _pixels(zone.crop((0, y, colonne, y + 1))))
        for y in range(zone.height)
    ]
    return [y for y, v in enumerate(lignes) if v and (y == 0 or not lignes[y - 1])]


def puces(chemin) -> list[tuple[int, bool]]:
    """Pour chaque réponse : hauteur de sa puce (640x480) et si elle est survolée (jaune)."""
    brut = Image.open(chemin).convert("RGB")
    jeu = brut.crop(cadre(brut))
    zone = _zone(jeu, REPONSES)
    colonne = round(PUCE * jeu.width / 640)
    jaune = lambda r, g, b: r > 170 and g > 170 and b < 150
    resultat = []
    for y in _debuts(zone, colonne, _vert):
        haut = zone.crop((0, y, colonne, min(zone.height, y + 8)))
        milieu = REPONSES[1] + round(y * 480 / jeu.height) + 2
        resultat.append((milieu, any(jaune(*p) for p in _pixels(haut))))
    return resultat


def cliquer(n: int, ident: str, capture, essais: int = 8) -> bool:
    """Clique la réponse n, seulement une fois qu'elle est surlignée en jaune."""
    def verifier():
        if controle.xdotool("getactivewindow") != ident:
            raise SystemExit("Le jeu n'est plus au premier plan : arrêt.")

    def deplacer(dx, dy):
        verifier()
        # Le pointeur système repart du centre pour ne pas sortir de la fenêtre ;
        # le jeu ne suit que le mouvement relatif.
        controle.xdotool("mousemove", "--window", ident, "640", "360")
        controle.xdotool("mousemove_relative", "--", str(dx), str(dy))
        time.sleep(0.3)

    def aller(y):
        for _ in range(3):  # curseur du jeu poussé dans le coin haut gauche
            deplacer(-300, -200)
        deplacer(85, y // 2)  # x = 170 : sur le texte, même court
        deplacer(85, y - y // 2)

    vues = puces(capture())
    if not 1 <= n <= len(vues):
        return False
    aller(vues[n - 1][0])
    for _ in range(essais):
        time.sleep(0.5)
        vues = puces(capture())
        if len(vues) < n:
            return False
        survolee = next((i for i, (_, s) in enumerate(vues) if s), None)
        if survolee == n - 1:
            verifier()
            controle.xdotool("mousedown", "1")
            time.sleep(0.1)
            controle.xdotool("mouseup", "1")
            time.sleep(0.2)
            deplacer(420, -200)  # la flèche ne doit pas cacher le texte suivant
            return True
        if survolee is None:
            aller(vues[n - 1][0])
        else:
            deplacer(0, vues[n - 1][0] - vues[survolee][0])
    return False


def lire(chemin) -> tuple[str, list[str]]:
    brut = Image.open(chemin).convert("RGB")
    jeu = brut.crop(cadre(brut))
    zone = _zone(jeu, REPONSES)

    # Une réponse commence à sa puce et peut occuper plusieurs lignes.
    colonne = round(PUCE * jeu.width / 640)
    debuts = _debuts(zone, colonne, _vert)
    reponses = []
    for i, y in enumerate(debuts):
        fin = debuts[i + 1] - 4 if i + 1 < len(debuts) else zone.height
        reponses.append(_texte(zone.crop((colonne, max(0, y - 6), zone.width, fin))))
    return _texte(_zone(jeu, REPLIQUE)), reponses


# Tolèrent les lectures abîmées (« I! want », « Tell ~2 about », « Whe.. »).
DEMANDE = re.compile(
    r"^\W*(i\W{0,2}\s*want to know|i.d .ike .*info|tell.{0,8}about|what (should|can) i"
    r"|whe\S{0,3} (can|was|is))", re.IGNORECASE)
ADIEU = re.compile(r"all for now|that.?s all|nothing else|maybe later|goodbye|\[done\]",
                   re.IGNORECASE)


def _lettres(texte: str) -> str:
    return re.sub(r"[^a-z]", "", texte.lower())


def choix_evident(reponses: list[str], passe: list) -> int | None:
    """Sans modèle : poser chaque question une fois, puis prendre congé."""
    posees = {_lettres(r) for _, r in passe}
    demandes = [n for n, r in enumerate(reponses, 1) if DEMANDE.search(r)]
    for n in demandes:
        if _lettres(reponses[n - 1]) not in posees:
            return n
    if demandes:  # tout a été demandé
        return next((n for n, r in enumerate(reponses, 1) if ADIEU.search(r)), None)
    return None


def choisir(url: str, replique: str, reponses: list[str], passe: list) -> int:
    """Numéro (à partir de 1) : le choix du modèle, sauf s'il juge une autre
    réponse moins agressive."""
    if len(reponses) == 1:  # rien à décider
        return 1
    evident = choix_evident(reponses, passe)
    if evident:
        return evident
    liste = "\n".join(f"{n}. {r}" for n, r in enumerate(reponses, 1))
    total = len(reponses)
    schema = {
        "type": "object",
        "properties": {
            "tons": {"type": "array", "items": {"enum": list(TONS)},
                     "minItems": total, "maxItems": total},
            "choix": {"type": "integer", "minimum": 1, "maximum": total},
        },
        "required": ["tons", "choix"],
    }
    brut = llm.demander(url, [
        {"role": "system", "content": CONSIGNE},
        {"role": "user", "content":
            f"Already said: {passe[-4:]}\nCharacter: {replique}\nReplies:\n{liste}"},
    ], max_tokens=150, schema=schema)
    donnees = json.loads(brut)
    n = int(donnees["choix"])
    if not 1 <= n <= total:
        raise ValueError(f"choix hors liste : {n}")
    tons = donnees.get("tons", [])
    if len(tons) == total:
        rang = [TONS.index(t) for t in tons]
        print("Tons jugés :", ", ".join(f"{i}={t}" for i, t in enumerate(tons, 1)))
        if rang[n - 1] > min(rang):
            n = rang.index(min(rang)) + 1
        print(f"Ton retenu pour la réponse {n} : {tons[n - 1]}")
    return n



def converser(url: str = "http://127.0.0.1:8090", titre: str = "FALLOUT",
              maximum: int = 10) -> int:
    """Fait progresser automatiquement le dialogue déjà ouvert."""
    ident, _ = controle.trouver_fenetre(titre)
    passe = []
    reponses_faites = 0
    for _ in range(maximum):
        controle.activer(ident)
        _, zone = controle.trouver_fenetre(titre)
        chemin = controle.capturer(zone, "dialogue")
        if mode(normaliser(Image.open(chemin))) != "dialogue":
            print("Pas de dialogue à l'écran.")
            break
        replique, reponses = lire(chemin)
        but = objectifs.extraire(replique)
        if but:
            objectifs.ajouter(but["qui"], but["direction"])
            print(f"Objectif noté : voir {but['qui']} ({but['direction'] or 'lieu inconnu'})")
        if not reponses or len(reponses) > 9:
            print(f"Réponses illisibles : voir {chemin}")
            break
        print(f"\\n« {replique} »")
        for n, r in enumerate(reponses, 1):
            print(f"  {n}. {r}")
        try:
            n = choisir(url, replique, reponses, passe)
        except (OSError, ValueError, KeyError) as erreur:
            print(f"Modèle indisponible ({erreur}) : dialogue interrompu.")
            break
        if passe and passe[-1] == (replique, reponses[n - 1]):
            print("Le dialogue n'avance pas : arrêt.")
            break
        if controle.xdotool("getactivewindow") != ident:
            print("Le jeu n'est plus au premier plan : arrêt.")
            break

        def capturer():
            _, zone = controle.trouver_fenetre(titre)
            return controle.capturer(zone, "dialogue")

        if not cliquer(n, ident, capturer):
            print(f"Réponse {n} non surlignée, aucun clic : voir data/captures/dialogue.png")
            break
        passe.append((replique, reponses[n - 1]))
        JOURNAL.parent.mkdir(parents=True, exist_ok=True)
        with JOURNAL.open("a", encoding="utf-8") as f:
            f.write(f"- Dialogue : « {replique} » -> {reponses[n - 1]}\\n")
        print(f"Répondu : {n}")
        reponses_faites += 1
        time.sleep(2)
    return reponses_faites

def main():
    p = argparse.ArgumentParser(prog="agent.dialogue")
    p.add_argument("--auto", action="store_true", help="répond sans demander")
    p.add_argument("--url", default="http://127.0.0.1:8090")
    p.add_argument("--titre", default="FALLOUT")
    p.add_argument("--maximum", type=int, default=10)
    a = p.parse_args()

    ident, _ = controle.trouver_fenetre(a.titre)
    passe = []
    for _ in range(a.maximum):
        controle.activer(ident)
        _, zone = controle.trouver_fenetre(a.titre)
        chemin = controle.capturer(zone, "dialogue")
        if mode(normaliser(Image.open(chemin))) != "dialogue":
            print("Pas de dialogue à l'écran.")
            break
        replique, reponses = lire(chemin)
        but = objectifs.extraire(replique)
        if but:
            objectifs.ajouter(but["qui"], but["direction"])
            print(f"Objectif noté : voir {but['qui']} ({but['direction'] or 'lieu inconnu'})")
        if not reponses or len(reponses) > 9:
            print(f"Réponses illisibles : voir {chemin}")
            break
        print(f"\n« {replique} »")
        for n, r in enumerate(reponses, 1):
            print(f"  {n}. {r}")
        try:
            n = choisir(a.url, replique, reponses, passe)
        except (OSError, ValueError, KeyError) as erreur:
            print(f"Modèle indisponible ({erreur}). Serveur lancé sur {a.url} ?")
            if a.auto:
                break
            n = None
        if not a.auto:
            invite = f"Entrée = réponse {n}, un autre numéro" if n else "Numéro"
            saisie = input(f"{invite}, ou q : ").strip()
            if saisie == "q" or not (saisie or n):
                break
            if saisie:
                if not saisie.isdigit() or not 1 <= int(saisie) <= len(reponses):
                    print("Numéro invalide : arrêt.")
                    break
                n = int(saisie)
            controle.activer(ident)
        if passe and passe[-1] == (replique, reponses[n - 1]):
            print("Le dialogue n'avance pas : arrêt.")
            break
        if controle.xdotool("getactivewindow") != ident:
            print("Le jeu n'est plus au premier plan : arrêt.")
            break
        def capturer():
            _, zone = controle.trouver_fenetre(a.titre)
            return controle.capturer(zone, "dialogue")

        if not cliquer(n, ident, capturer):
            print(f"Réponse {n} non surlignée, aucun clic : voir data/captures/dialogue.png")
            break
        passe.append((replique, reponses[n - 1]))
        JOURNAL.parent.mkdir(parents=True, exist_ok=True)
        with JOURNAL.open("a", encoding="utf-8") as f:
            f.write(f"- Dialogue : « {replique} » -> {reponses[n - 1]}\n")
        print(f"Répondu : {n}")
        time.sleep(2)


if __name__ == "__main__":
    main()
