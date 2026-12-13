#!/usr/bin/env python3
"""Génère index.html à partir des dépôts PUBLICS de TmzVQS sur GitHub.

Une seule page : CSS, données et filtre sont dedans, sans police ni script externe.
Les captures (images/<dépôt>.webp, petites, chargées à la demande) sont prises dans le
README ou le dossier docs/ de chaque dépôt la première fois, puis gardées.
Les boutons de téléchargement pointent directement sur les fichiers de la dernière version.

Usage : python3 generer.py   (jeton : GITHUB_TOKEN, sinon `gh auth token` ; captures : cwebp)
Cacher un dépôt : EXCLURE. Ordre : EN_PREMIER. Texte simple : SIMPLE. Changer une capture :
remplacer images/<dépôt>.webp.
"""
from __future__ import annotations
import html
import json
import os
import re
import shutil
import struct
import subprocess
import tempfile
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

COMPTE = "TmzVQS"
ICI = Path(__file__).resolve().parent
IMAGES = ICI / "images"
EXCLURE: set[str] = {"TmzVQS.github.io", "TmzVQS"}
EN_PREMIER = ["Depot", "MeloDyx", "Nutrifood", "Pellicule", "Nuage", "Fichiers", "Calendrimoi",
              "Monivie", "Medifiche", "MesDroits", "DomoTech", "MeloDyx-Desktop", "Carnet"]
NOMS = {
    "MeloDyx": "MéloDyx", "MeloDyx-Desktop": "MéloDyx pour ordinateur", "Monivie": "Moni-vie",
    "Medifiche": "Médifiche", "Nutrifood": "NutriFood", "Depot": "Dépôt",
    "HyperOuieCloudIIIBazzite": "HyperOuïe", "windows-sync-horloge": "Horloge Windows",
    "MacWiFiSigner": "Mac Wi-Fi Signer", "SansGoogle": "Sans Google", "TestEcran": "Test Écran",
    "BazziteAutoUpdater": "Bazzite Auto Updater", "MesDroits": "Mes Droits",
    "MinimalSteam": "Minimal Steam", "SteamJaquettes": "Steam Jaquettes",
    "ClairObscur": "Clair Obscur", "AtelierNX": "Atelier NX", "DoomLauncher": "Doom Launcher",
}
# Ce que fait l'appli, en mots de tous les jours. Sans entrée : la description GitHub.
SIMPLE = {
    "Depot": "Le plus simple pour commencer sur Android : Dépôt installe toutes les applis de cette page et les met à jour tout seul.",
    "MeloDyx": "Écoutez la musique de YouTube sans publicité, même sans Internet : téléchargez vos titres et faites vos playlists.",
    "MeloDyx-Desktop": "MéloDyx sur ordinateur : écoutez et téléchargez votre musique, puis envoyez-la sur votre téléphone par le Wi-Fi de la maison.",
    "Nutrifood": "Que cuisiner avec ce qu'il y a dans le frigo ? 4 600 recettes, un scanner pour savoir si un produit est bon pour la santé, et un journal de vos repas.",
    "Pellicule": "Une galerie photo qui retrouve vos photos par ce qu'elles montrent (« plage », « chat »), par visage ou par lieu, sans rien envoyer sur Internet.",
    "Nuage": "La météo de l'endroit où vous êtes, avec le radar de pluie. Sans publicité et sans être suivi.",
    "Fichiers": "Retrouvez, rangez et faites le ménage dans les fichiers du téléphone, avec une corbeille et un coffre-fort protégé.",
    "Calendrimoi": "Un agenda qui marche sans Internet : écrivez « dentiste mardi 14h » et le rendez-vous est créé. Avec widgets et synchro Google, Proton ou Apple.",
    "Monivie": "Toutes vos mesures de santé au même endroit (tension, poids, sommeil, pas…) et un rapport PDF à montrer au médecin.",
    "Medifiche": "Un pilulier qui rappelle l'heure des médicaments, un journal pour noter comment vous allez, et une fiche claire pour le médecin.",
    "MesDroits": "Demandez à une entreprise ce qu'elle sait de vous, ou qu'elle efface vos données : la lettre est prête et l'appli suit les délais.",
    "DomoTech": "Sauvegardez les photos et les données du téléphone Android sur votre ordinateur, par le Wi-Fi, en sécurité.",
    "Carnet": "Rangez sur l'ordinateur, par personne et en sécurité, les relevés de santé envoyés par NutriFood, Moni-vie et Médifiche.",
    "SansGoogle": "Un guide pas à pas pour utiliser un téléphone Android sans Google : quelles applis prendre, quels réglages, comment sauvegarder.",
    "Pli": "Ouvrez dans le navigateur un document médical protégé qu'un patient vous a envoyé. Rien n'est gardé sur un serveur.",
    "TestEcran": "Testez votre écran dans le navigateur : pixels morts, couleurs, noirs, fluidité.",
    "MacSleep": "Choisissez quand le Mac se met en veille, s'éteint ou se rallume (par exemple : éteint à minuit, rallumé à 8 h).",
    "Biblifilm": "Vos films et séries bien rangés, avec affiches et résumés trouvés tout seuls. Un clic pour regarder.",
    "Biblijeu": "Tous vos jeux au même endroit avec leurs jaquettes : un clic pour jouer, et vos sauvegardes sont mises à l'abri.",
    "Recomps": "Pour les joueurs sur Mac : trouvez, téléchargez et tenez à jour les jeux Nintendo 64 adaptés pour ordinateur.",
    "AtelierNX": "Pour les bricoleurs : transforme des jeux Switch en applis Mac ou iPhone, sans taper de commandes.",
    "MacWiFiSigner": "Pour les développeurs : garde vos propres applis iPhone installées en les renouvelant tout seul par le Wi-Fi.",
    "ClairObscur": "Passe l'ordinateur en mode clair ou sombre aux heures que vous choisissez.",
    "MinimalSteam": "Lancez vos jeux Steam et les autres depuis une bibliothèque simple, sans le magasin ni le reste de Steam.",
    "SteamJaquettes": "Ajoute de belles jaquettes aux jeux que vous avez ajoutés vous-même à Steam.",
    "SaveSteam": "Retrouvez et sauvegardez les parties de vos jeux Steam sous Linux.",
    "PowerCap": "Faites consommer moins (et chauffer moins) votre carte graphique NVIDIA, et voyez ce que consomme votre PC.",
    "HyperOuieCloudIIIBazzite": "Réglez le casque HyperX Cloud III sous Linux : égaliseur, son 3D, micro.",
    "DoomLauncher": "Jouez à DOOM sous Linux : choisissez l'épisode et les mods dans une fenêtre simple.",
    "BazziteAutoUpdater": "Met à jour, redémarre et éteint votre PC Bazzite tout seul, aux heures choisies.",
    "windows-sync-horloge": "Windows et Linux sur le même PC ? Remet Windows à l'heure juste à chaque démarrage.",
}
# Plateformes imposées quand la détection se trompe.
FORCEES = {"MeloDyx-Desktop": ["mac", "windows", "linux"], "Recomps": ["mac"], "SansGoogle": ["web"],
           "windows-sync-horloge": ["windows"], "Biblifilm": ["mac"], "Biblijeu": ["mac"],
           "ClairObscur": ["linux"], "AtelierNX": ["mac"], "SaveSteam": ["linux"], "Pli": ["web"]}
PLATEFORMES = {  # clé : (libellé, mots dans les sujets ou la description)
    "android": ("Android", ["android"]),
    "mac": ("Mac", ["macos", "mac ", "(mac)", "mac,", "mac/"]),
    "windows": ("Windows", ["windows"]),
    "linux": ("Linux", ["linux", "bazzite", "appimage"]),
    "web": ("Navigateur", ["navigateur", "web-app", "github-pages"]),
}

REQUETE = """
query($login: String!) {
  user(login: $login) {
    repositories(first: 100, privacy: PUBLIC, ownerAffiliations: OWNER,
                 orderBy: {field: PUSHED_AT, direction: DESC}) {
      nodes {
        name description url homepageUrl isFork isArchived pushedAt defaultBranchRef { name }
        repositoryTopics(first: 30) { nodes { topic { name } } }
        latestRelease { tagName releaseAssets(first: 30) { nodes { name size downloadUrl } } }
      }
    }
  }
}"""


def jeton() -> str:
    return os.environ.get("GITHUB_TOKEN") or subprocess.run(
        ["gh", "auth", "token"], check=True, capture_output=True, text=True).stdout.strip()


def api(url: str, corps: bytes | None = None, brut: bool = False):
    req = urllib.request.Request(url, data=corps, headers={
        "Authorization": f"bearer {jeton()}", "User-Agent": "vitrine-tmzvqs",
        "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read() if brut else json.load(r)


def depots() -> list[dict]:
    d = api("https://api.github.com/graphql",
            json.dumps({"query": REQUETE, "variables": {"login": COMPTE}}).encode())
    if "errors" in d:
        raise SystemExit(d["errors"])
    return [x for x in d["data"]["user"]["repositories"]["nodes"]
            if not x["isFork"] and not x["isArchived"] and x["name"] not in EXCLURE]


# ---------- Captures ----------
def dimensions(fichier: Path) -> tuple[int, int]:
    b = fichier.read_bytes()
    if b[:8] == b"\x89PNG\r\n\x1a\n":
        return struct.unpack(">II", b[16:24])
    if b[:4] == b"RIFF" and b[8:12] == b"WEBP":
        t = b[12:16]
        if t == b"VP8X":
            return 1 + int.from_bytes(b[24:27], "little"), 1 + int.from_bytes(b[27:30], "little")
        if t == b"VP8L":
            v = int.from_bytes(b[21:25], "little")
            return (v & 0x3FFF) + 1, ((v >> 14) & 0x3FFF) + 1
        return struct.unpack("<HH", b[26:30])[0] & 0x3FFF, struct.unpack("<HH", b[26:30])[1] & 0x3FFF
    i = 2  # JPEG
    while i < len(b) - 9:
        if b[i] != 0xFF:
            i += 1
            continue
        m = b[i + 1]
        if m in (0xC0, 0xC1, 0xC2):
            h, w = struct.unpack(">HH", b[i + 5:i + 9])
            return w, h
        i += 2 + struct.unpack(">H", b[i + 2:i + 4])[0]
    return 0, 0


def candidates(d: dict) -> list[str]:
    """Adresses d'images : celles du README d'abord, puis docs/ et captures du dépôt."""
    branche = (d["defaultBranchRef"] or {}).get("name", "main")
    brut = f"https://raw.githubusercontent.com/{COMPTE}/{d['name']}/{branche}/"
    res = []
    try:
        readme = api(f"https://api.github.com/repos/{COMPTE}/{d['name']}/readme", brut=False)
        import base64
        texte = base64.b64decode(readme["content"]).decode("utf-8", "replace")
        for src in re.findall(r'!\[[^\]]*\]\(([^)\s]+)|<img[^>]+src="([^"]+)"', texte):
            src = src[0] or src[1]
            if re.search(r"(icon|logo|badge|shields\.io)", src, re.I):
                continue
            res.append(src if src.startswith("http") else brut + src.lstrip("./"))
    except Exception:
        pass
    try:
        arbre = api(f"https://api.github.com/repos/{COMPTE}/{d['name']}/git/trees/{branche}?recursive=1")
        chemins = [t["path"] for t in arbre["tree"] if re.search(r"\.(png|jpe?g|webp)$", t["path"], re.I)
                   and re.search(r"(docs|capture|screenshot|apercu)", t["path"], re.I)
                   and not re.search(r"(icon|logo|mipmap|drawable|xcassets)", t["path"], re.I)]
        res += [brut + c for c in sorted(chemins)]
    except Exception:
        pass
    return [r for r in res if re.search(r"\.(png|jpe?g|webp)(\?|$)", r, re.I)]


def preparer(source: Path, cible: Path) -> None:
    w, h = dimensions(source)
    taille = ["0", "480"] if h > w else ["640", "0"]   # portrait : 480 de haut, sinon 640 de large
    subprocess.run(["cwebp", "-quiet", "-q", "70", "-m", "6", "-resize", *taille, str(source), "-o", str(cible)],
                   check=True)


def capture(d: dict) -> tuple[str, int, int] | None:
    cible = IMAGES / f"{d['name']}.webp"
    if not cible.exists() and shutil.which("cwebp"):
        for url in candidates(d)[:4]:
            try:
                with tempfile.TemporaryDirectory() as t:
                    f = Path(t) / "source"
                    f.write_bytes(urllib.request.urlopen(url, timeout=60).read())
                    IMAGES.mkdir(exist_ok=True)
                    preparer(f, cible)
                    break
            except Exception:
                continue
    if not cible.exists():
        return None
    w, h = dimensions(cible)
    return f"images/{cible.name}", w, h


# ---------- Téléchargements ----------
def fichiers(d: dict) -> list[tuple[str, str, int, bool]]:
    """(libellé, adresse, taille, principal) pour chaque fichier utile de la dernière version."""
    if not d["latestRelease"]:
        return []
    res = []
    for a in d["latestRelease"]["releaseAssets"]["nodes"]:
        n = a["name"].lower()
        if n.endswith(".apk"):
            if "armeabi-v7a" in n:
                res.append(("Android, ancien téléphone", a["downloadUrl"], a["size"], False))
            elif "x86" in n:
                res.append(("Android, émulateur PC", a["downloadUrl"], a["size"], False))
            else:
                res.append(("Android", a["downloadUrl"], a["size"], True))
        elif n.endswith(".appimage"):
            res.append(("Linux", a["downloadUrl"], a["size"], True))
        elif n.endswith((".exe", ".msi")):
            res.append(("Windows", a["downloadUrl"], a["size"], True))
        elif n.endswith((".dmg", ".pkg")) or (n.endswith(".zip") and ("mac" in n)):
            res.append(("Mac", a["downloadUrl"], a["size"], True))
    return res


PLAT_DE_FICHIER = {"Android": "android", "Linux": "linux", "Windows": "windows", "Mac": "mac"}


def taille(o: int) -> str:
    mo = o / 1048576
    return f"{mo:.0f} Mo" if mo >= 1 else "< 1 Mo"


def fiche(d: dict) -> str:
    e = html.escape
    nom = d["name"]
    affiche = NOMS.get(nom, nom)
    texte = SIMPLE.get(nom) or d["description"] or ""
    sujets = [n["topic"]["name"] for n in d["repositoryTopics"]["nodes"]]
    dl = fichiers(d)
    if nom in FORCEES:
        plats = list(FORCEES[nom])
    else:
        mots = (" ".join(sujets) + " " + (d["description"] or "") + " ").lower()
        plats = [k for k, (_, m) in PLATEFORMES.items() if any(x in mots for x in m)]
    for lib, *_ in dl:
        p = PLAT_DE_FICHIER.get(lib.split(",")[0])
        if p and p not in plats:
            plats.append(p)
    plats = [p for p in PLATEFORMES if p in plats]
    img = capture(d)
    if img:
        src, w, h = img
        visuel = (f'<div class="visuel{" portrait" if h > w else ""}"><img src="{src}" width="{w}" height="{h}" '
                  f'alt="Capture d\'écran de {e(affiche)}" loading="lazy" decoding="async"></div>')
    else:
        visuel = f'<div class="visuel vide"><span>{e(affiche)}</span></div>'

    boutons = [f'<a class="dl p-{PLAT_DE_FICHIER[l]}" href="{e(u)}" download>Télécharger pour {e(l)}<small>{taille(s)}</small></a>'
               for l, u, s, principal in dl if principal]
    autres = [f'<a href="{e(u)}" download>{e(l)} ({taille(s)})</a>' for l, u, s, principal in dl if not principal]
    if d["homepageUrl"]:
        boutons.insert(0, f'<a class="dl p-web" href="{e(d["homepageUrl"])}">Ouvrir dans le navigateur</a>')
    if not boutons:
        boutons.append(f'<a class="dl secondaire" href="{e(d["url"])}">Voir comment l\'installer</a>')
    version = d["latestRelease"]["tagName"].lstrip("v") if d["latestRelease"] and dl else ""
    bas = []
    if version:
        bas.append(f"Version {e(version)}")
    bas.append(f'<a href="{e(d["url"])}">Code source</a>')
    if autres:
        bas.append("Autres : " + ", ".join(autres))
    recherche = e(f"{affiche} {nom} {texte} {d['description'] or ''} {' '.join(sujets)}".lower())
    principale = plats[0] if plats else "web"
    return f'''<article class="fiche p-{principale}" data-p="{' '.join(plats)}" data-q="{recherche}">
{visuel}
<div class="corps">
<ul class="plats">{''.join(f'<li class="p-{p}">{PLATEFORMES[p][0]}</li>' for p in plats)}</ul>
<h3>{e(affiche)}</h3>
<p class="texte">{e(texte)}</p>
<div class="boutons">{''.join(boutons)}</div>
<p class="infos">{' · '.join(bas)}</p>
</div>
</article>'''


def main() -> None:
    tous = depots()
    rang = {n: i for i, n in enumerate(EN_PREMIER)}
    tous.sort(key=lambda d: rang.get(d["name"], len(rang)))   # tri stable : le reste par date
    filtres = [("tout", "Tout")] + [(k, v[0]) for k, v in PLATEFORMES.items()]
    boutons = "".join(f'<button type="button" data-filtre="{k}" aria-pressed="{str(k == "tout").lower()}">{v}</button>'
                      for k, v in filtres)
    page = ((ICI / "gabarit.html").read_text(encoding="utf-8")
            .replace("{{PROJETS}}", "\n".join(fiche(d) for d in tous))
            .replace("{{FILTRES}}", boutons)
            .replace("{{NB}}", str(len(tous)))
            .replace("{{DATE}}", datetime.now(timezone.utc).strftime("%d/%m/%Y")))
    (ICI / "index.html").write_text(page, encoding="utf-8")
    poids = sum(f.stat().st_size for f in IMAGES.glob("*.webp")) if IMAGES.exists() else 0
    print(f"index.html : {len(tous)} projets, {len(page) // 1024} Ko ; captures : {poids // 1024} Ko")


if __name__ == "__main__":
    main()
