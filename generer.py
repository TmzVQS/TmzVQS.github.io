#!/usr/bin/env python3
"""Génère index.html à partir des dépôts PUBLICS de TmzVQS sur GitHub.

Une seule page : CSS, données et filtre sont dedans, sans police ni script externe.
Les captures (images/<dépôt>.webp, petites, chargées à la demande) sont prises dans le
README ou le dossier docs/ de chaque dépôt, et relues à chaque passage : changer la première
image du README change celle du site. Si GitHub ne répond pas, l'ancienne capture reste.
Les boutons de téléchargement pointent directement sur les fichiers de la dernière version.

Usage : python3 generer.py   (jeton : GITHUB_TOKEN, sinon `gh auth token` ; captures : cwebp)
Cacher un dépôt : EXCLURE. Ordre : EN_PREMIER. Texte simple : SIMPLE. Garder une
capture choisie à la main (images/<dépôt>.webp) : CAPTURES_FIGEES.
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
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

COMPTE = "TmzVQS"
ICI = Path(__file__).resolve().parent
IMAGES = ICI / "images"
EXCLURE: set[str] = {"TmzVQS.github.io", "TmzVQS", "Podium", "Depot"}  # Dépôt : remplacé par DomoTech
CAPTURES_FIGEES = {"Calendrimoi"}  # celle du README est un bandeau, illisible en petit
EN_PREMIER = ["DomoTech", "DomoTech-Swift", "HestiaVestia", "HestiaVestia-Android", "MeloDyx", "Nutrifood", "Pellicule", "Nuage", "Fichiers", "Calendrimoi",
              "Monivie", "Moni-sport", "Medifiche", "MesDroits", "Empile", "MeloDyx-Desktop", "Carnet"]
NOMS = {
    "MeloDyx": "MéloDyx", "HestiaVestia-Android": "HestiaVestia pour Android", "MeloDyx-Desktop": "MéloDyx pour ordinateur", "Monivie": "Moni-vie", "Moni-sport": "Moni-sport",
    "Medifiche": "Médifiche", "Podium": "Moni-sport Podium", "Nutrifood": "NutriFood", "Depot": "Dépôt",
    "HyperOuieCloudIIIBazzite": "HyperOuïe", "windows-sync-horloge": "Horloge Windows",
    "MacWiFiSigner": "Mac Wi-Fi Signer", "SansGoogle": "Sans Google", "TestEcran": "Test Écran",
    "BazziteAutoUpdater": "Bazzite Auto Updater", "MesDroits": "Mes Droits",
    "MinimalSteam": "Minimal Steam", "SteamJaquettes": "Steam Jaquettes pour Linux", "SteamJaquettes-Mac": "Steam Jaquettes pour Mac",
    "ClairObscur": "Clair Obscur", "AtelierNX": "Atelier NX", "DoomLauncher": "Doom Launcher",
    "THAW-Mods": "THAW Mods", "Genesis-Linux": "Genesis pour Linux",
}
# Ce que fait l'appli, en mots de tous les jours. Sans entrée : la description GitHub.
SIMPLE = {
    "Depot": "Le plus simple pour commencer sur Android : Dépôt installe toutes les applis de cette page et les met à jour tout seul.",
    "MeloDyx": "Écoutez la musique de YouTube sans publicité, même sans Internet : téléchargez vos titres et faites vos playlists.",
    "MeloDyx-Desktop": "MéloDyx sur ordinateur : écoutez et téléchargez votre musique, puis envoyez-la sur votre téléphone par le Wi-Fi de la maison.",
    "Nutrifood": "Que cuisiner avec ce qu'il y a dans le frigo ? 6 500 recettes, un scanner pour savoir si un produit est bon pour la santé, et un journal de vos repas.",
    "Pellicule": "Une galerie photo qui retrouve vos photos par ce qu'elles montrent (« plage », « chat »), par visage ou par lieu, sans rien envoyer sur Internet.",
    "Nuage": "La météo de l'endroit où vous êtes, avec le radar de pluie. Sans publicité et sans être suivi.",
    "Fichiers": "Retrouvez, rangez et faites le ménage dans les fichiers du téléphone, avec une corbeille et un coffre-fort protégé.",
    "Calendrimoi": "Un agenda qui marche sans Internet : écrivez « dentiste mardi 14h » et le rendez-vous est créé. Avec widgets et synchro Google, Proton ou Apple.",
    "Monivie": "Votre santé expliquée simplement, sur Android, iPhone et iPad : sommeil, cœur, tension, poids, prises de sang, et un rapport PDF à montrer au médecin (Android).",
    "Moni-sport": "Enregistrez vos sorties au GPS (course, rando, vélo…), trouvez les itinéraires et lieux de sport autour de vous, suivez vos parcours. Sans compte.",
    "Medifiche": "Un pilulier qui rappelle l'heure des médicaments, vos prises de sang expliquées et comparées d'une année à l'autre, et une fiche claire pour le médecin.",
    "MesDroits": "Demandez à une entreprise ce qu'elle sait de vous, ou qu'elle efface vos données : la lettre est prête et l'appli suit les délais.",
    "Empile": "Un écran d'accueil Android avec des piles de widgets à faire défiler du doigt, un habillage de verre, et les couleurs, icônes et grilles que vous voulez.",
    "DomoTech": "Le plus simple pour commencer sur Android : DomoTech installe et met à jour toutes les applis de cette page, et sauvegarde vos photos et données sur l'ordinateur par le Wi-Fi.",
    "DomoTech-Swift": "Pour Mac et iPhone : votre santé, votre sport, vos repas et vos prises de sang expliqués simplement dans une belle appli Mac, avec les données de l'iPhone et de l'Apple Watch, sans cloud.",
    "HestiaVestia": "La maison connectée sur iPhone, iPad et Mac : lampes, robot aspirateur, chauffage, scénarios et consommation, avec un serveur qui reste chez vous.",
    "HestiaVestia-Android": "La maison connectée sur téléphone et tablette Android : lampes, robot aspirateur, scénarios et consommation, avec widgets et boutons rapides. Le serveur reste chez vous.",
    "Carnet": "Rangez sur l'ordinateur, par personne et en sécurité, les relevés de santé envoyés par NutriFood, Moni-vie et Médifiche.",
    "SansGoogle": "Un guide pas à pas pour utiliser un téléphone Android sans Google : quelles applis prendre, quels réglages, comment sauvegarder.",
    "Pli": "Ouvrez dans le navigateur un document médical protégé qu'un patient vous a envoyé. Rien n'est gardé sur un serveur.",
    "TestEcran": "Testez votre écran dans le navigateur : pixels morts, couleurs, noirs, fluidité.",
    "MacSleep": "Choisissez quand le Mac se met en veille, s'éteint ou se rallume (par exemple : éteint à minuit, rallumé à 8 h).",
    "Biblifilm": "Vos films et séries bien rangés sur Mac, iPad et iPhone, avec affiches et résumés trouvés tout seuls. À la maison ou dehors, un clic pour regarder.",
    "Biblijeu": "Tous vos jeux au même endroit avec leurs jaquettes : un clic pour jouer, et vos sauvegardes sont mises à l'abri.",
    "Recomps": "Pour les joueurs sur Mac : trouvez, téléchargez et tenez à jour les jeux Nintendo 64 adaptés pour ordinateur.",
    "AtelierNX": "Pour les bricoleurs : transforme des jeux Switch en applis Mac ou iPhone, sans taper de commandes.",
    "MacWiFiSigner": "Pour les développeurs : garde vos propres applis iPhone installées en les renouvelant tout seul par le Wi-Fi.",
    "ClairObscur": "Passe l'ordinateur en mode clair ou sombre aux heures que vous choisissez.",
    "MinimalSteam": "Lancez vos jeux Steam et les autres depuis une bibliothèque simple, sans le magasin ni le reste de Steam.",
    "SteamJaquettes": "Ajoute de belles jaquettes aux jeux que vous avez ajoutés vous-même à Steam.",
    "SteamJaquettes-Mac": "Ajoutez vos jeux à Steam sur Mac en quelques clics : leurs jaquettes, fonds et logos arrivent tout seuls, et vous changez ceux que vous voulez.",
    "SaveSteam": "Retrouvez et sauvegardez les parties de vos jeux Steam sous Linux.",
    "PowerCap": "Faites consommer moins (et chauffer moins) votre carte graphique NVIDIA, et voyez ce que consomme votre PC.",
    "HyperOuieCloudIIIBazzite": "Réglez le casque HyperX Cloud III sous Linux : égaliseur, son 3D, micro.",
    "DoomLauncher": "Jouez à DOOM sous Linux : choisissez l'épisode et les mods dans une fenêtre simple.",
    "THAW-Mods": "Ajoutez des skaters, des cartes et des musiques à Tony Hawk's American Wasteland sous Linux : cochez, installez, tout se range tout seul.",
    "Genesis-Linux": "Installez la collection de mods Star Wars Genesis pour Starfield sous Linux, guidé étape par étape. Version de test.",
    "BazziteAutoUpdater": "Met à jour, redémarre et éteint votre PC Bazzite tout seul, aux heures choisies.",
    "Podium": "Le classement en ligne de Moni-sport : seulement vos totaux du jour (km, dénivelé, sorties) sous un pseudo, jamais vos trajets.",
    "NASBox": "Transformez un Mac en serveur multimédia pour la maison (films, musique, sauvegardes) et gérez-le depuis un autre Mac.",
    "windows-sync-horloge": "Windows et Linux sur le même PC ? Remet Windows à l'heure juste à chaque démarrage.",
}
# Plateformes imposées quand la détection se trompe.
FORCEES = {"DomoTech-Swift": ["mac"], "HestiaVestia": ["mac"], "MeloDyx-Desktop": ["mac", "windows", "linux"], "Recomps": ["mac"], "SansGoogle": ["web"],
           "windows-sync-horloge": ["windows"], "Biblifilm": ["mac"], "Biblijeu": ["mac"], "SteamJaquettes-Mac": ["mac"],
           "ClairObscur": ["linux"], "AtelierNX": ["mac"], "SaveSteam": ["linux"], "Pli": ["web"]}
PLATEFORMES = {  # clé : (libellé, mots dans les sujets ou la description)
    "android": ("Android", ["android"]),
    "mac": ("Mac", ["macos", "mac ", "(mac)", "mac,", "mac/"]),
    "windows": ("Windows", ["windows"]),
    "linux": ("Linux", ["linux", "bazzite", "appimage"]),
    "ios": ("iPhone et iPad", []),   # seulement par IPA : « iPhone » dans un texte ne suffit pas
    "web": ("Navigateur", ["navigateur", "web-app", "github-pages"]),
}
# Applis iPhone/iPad : le .ipa non signé est dans la dernière version, le code sur la branche iOS ou ipadOS.
# dépôt : (libellé, fichier)
IPA = {
    "Biblifilm": ("iPhone et iPad", "Biblifilm-iPad.ipa"),
    "MeloDyx": ("iPhone et iPad", "MeloDyx-iOS.ipa"),   # un seul fichier pour les deux
    "Monivie": ("iPhone et iPad", "Monivie-iOS.ipa"),
    "HestiaVestia": ("iPhone et iPad", "HestiaVestia.ipa"),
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
    except urllib.error.HTTPError as e:
        if e.code != 404:   # 404 : pas de README. Autre erreur : ne pas choisir une autre image par défaut
            return []
    except Exception:
        return []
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
    deja = cible.exists()
    if shutil.which("cwebp") and not (deja and d["name"] in CAPTURES_FIGEES):
        for url in candidates(d)[:1 if deja else 4]:   # déjà une capture : seulement la première image, sinon on la garde
            try:
                with tempfile.TemporaryDirectory() as t:
                    f = Path(t) / "source"
                    f.write_bytes(urllib.request.urlopen(url, timeout=60).read())
                    IMAGES.mkdir(exist_ok=True)
                    neuve = Path(t) / "neuve.webp"
                    preparer(f, neuve)
                    if min(dimensions(neuve)) > 0:
                        shutil.copyfile(neuve, cible)
                        break
            except Exception as e:
                print(f"{d['name']} : capture non relue ({e})")
                continue
    if not cible.exists():
        return None
    w, h = dimensions(cible)
    return f"images/{cible.name}", w, h


# ---------- Téléchargements ----------
def fichier_ios(d: dict) -> list[tuple[str, str, int, bool]]:
    """Le .ipa de la dernière version du dépôt, s'il y en a un."""
    if d["name"] not in IPA or not d["latestRelease"]:
        return []
    lib, nom = IPA[d["name"]]
    return [(lib, a["downloadUrl"], a["size"], True)
            for a in d["latestRelease"]["releaseAssets"]["nodes"] if a["name"] == nom]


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
        elif n.endswith((".dmg", ".pkg")) or (n.endswith(".zip") and ("mac" in n or n == d["name"].lower() + ".zip" and FORCEES.get(d["name"]) == ["mac"])):
            res.append(("Mac", a["downloadUrl"], a["size"], True))
    return res + fichier_ios(d)


PLAT_DE_FICHIER = {"Android": "android", "Linux": "linux", "Windows": "windows", "Mac": "mac",
                   "iPhone": "ios", "iPad": "ios", "iPhone et iPad": "ios"}
LECTURE = ICI / "lecture"


def taille(o: int) -> str:
    mo = o / 1048576
    return f"{mo:.0f} Mo" if mo >= 1 else "< 1 Mo"


def plateformes(d: dict, dl: list) -> list[str]:
    nom = d["name"]
    if nom in FORCEES:
        plats = list(FORCEES[nom])
    else:
        sujets = [n["topic"]["name"] for n in d["repositoryTopics"]["nodes"]]
        mots = (" ".join(sujets) + " " + (d["description"] or "") + " ").lower()
        plats = [k for k, (_, m) in PLATEFORMES.items() if any(x in mots for x in m)]
    for lib, *_ in dl:
        p = PLAT_DE_FICHIER.get(lib.split(",")[0])
        if p and p not in plats:
            plats.append(p)
    return [p for p in PLATEFORMES if p in plats] or ["web"]


# ---------- README ----------
def lecture(d: dict) -> None:
    """Écrit lecture/<dépôt>.html : le README rendu par GitHub, liens et images réparés, sans badges."""
    branche = (d["defaultBranchRef"] or {}).get("name", "main")
    req = urllib.request.Request(f"https://api.github.com/repos/{COMPTE}/{d['name']}/readme", headers={
        "Authorization": f"bearer {jeton()}", "User-Agent": "vitrine-tmzvqs", "Accept": "application/vnd.github.html"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            h = r.read().decode("utf-8", "replace")
    except Exception:
        h = ""
    depot = f"https://github.com/{COMPTE}/{d['name']}"
    brut = f"https://raw.githubusercontent.com/{COMPTE}/{d['name']}/{branche}/"

    def absolu(m: re.Match) -> str:
        attr, url = m.group(1), html.unescape(m.group(2))
        if re.match(r"^(https?:|mailto:|data:|#)", url):
            pass
        elif url.startswith("../../"):
            url = depot + "/" + url[6:]
        elif url.startswith("/"):
            url = "https://github.com" + url
        else:
            url = (brut if attr == "src" else f"{depot}/blob/{branche}/") + url.lstrip("./")
        return f'{attr}="{html.escape(url)}"'

    h = re.sub(r'<a[^>]*>\s*<img[^>]*(shields\.io|/badge)[^>]*>\s*</a>', "", h)
    h = re.sub(r'<img[^>]*data-canonical-src="[^"]*shields\.io[^"]*"[^>]*>', "", h)
    h = re.sub(r'<a id="user-content-[^"]*" class="anchor".*?</a>', "", h, flags=re.S)
    h = re.sub(r'\b(src|href)="([^"]*)"', absolu, h)
    h = h.replace("<img ", '<img loading="lazy" ')
    h = re.sub(r'<a href="(https?:[^"]*)"', r'<a target="_blank" rel="noopener" href="\1"', h)
    LECTURE.mkdir(exist_ok=True)
    (LECTURE / f"{d['name']}.html").write_text(h, encoding="utf-8")


ICONES = {
    "tout": '<svg viewBox="0 0 24 24"><rect x="3" y="3" width="7.5" height="7.5" rx="2"/><rect x="13.5" y="3" width="7.5" height="7.5" rx="2"/><rect x="3" y="13.5" width="7.5" height="7.5" rx="2"/><rect x="13.5" y="13.5" width="7.5" height="7.5" rx="2"/></svg>',
    "android": '<svg viewBox="0 0 24 24"><path d="M3.5 18a8.5 8.5 0 0 1 17 0z"/><path d="M7 8.2 5.3 5.4M17 8.2l1.7-2.8" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" fill="none"/><circle cx="8.8" cy="14" r="1.1" fill="#0b0f17"/><circle cx="15.2" cy="14" r="1.1" fill="#0b0f17"/></svg>',
    "mac": '<svg viewBox="0 0 24 24"><path d="M16.4 2.5c.1 1.2-.3 2.3-1 3.1-.7.8-1.8 1.4-2.8 1.3-.1-1.1.4-2.3 1-3 .8-.8 1.9-1.4 2.8-1.4zM20.2 16.6c-.5 1.1-.8 1.6-1.4 2.6-.9 1.4-2.2 3.1-3.8 3.1-1.4 0-1.8-.9-3.7-.9s-2.3.9-3.7.9c-1.6 0-2.8-1.6-3.7-3-2.6-4-2.8-8.5-1.2-11 1.1-1.7 2.9-2.8 4.6-2.8 1.7 0 2.8.9 4.2.9 1.4 0 2.2-.9 4.2-.9 1.5 0 3.1.8 4.2 2.2-3.7 2-3.1 7.3.2 8.7z"/></svg>',
    "windows": '<svg viewBox="0 0 24 24"><path d="M3 5.5 10.5 4.4v7.1H3zM11.7 4.2 21 3v8.5h-9.3zM3 12.7h7.5v7.1L3 18.6zM11.7 12.7H21V21l-9.3-1.3z"/></svg>',
    "linux": '<svg viewBox="0 0 24 24"><path fill-rule="evenodd" d="M12 2C9.5 2 8 4 8 6.8c0 1.5-.6 2.6-1.6 4C5.2 12.5 4 14.6 4 17c0 2.8 3.4 5 8 5s8-2.2 8-5c0-2.4-1.2-4.5-2.4-6.2-1-1.4-1.6-2.5-1.6-4C16 4 14.5 2 12 2zM12 11.2c-1.9 0-3.2 2.2-3.2 4.9s1.3 4.5 3.2 4.5 3.2-1.8 3.2-4.5-1.3-4.9-3.2-4.9zM10.4 6a1 1 0 1 0 0 2 1 1 0 1 0 0-2zM13.6 6a1 1 0 1 0 0 2 1 1 0 1 0 0-2zM10.9 8.9h2.2L12 10.3z"/></svg>',
    "ios": '<svg viewBox="0 0 24 24"><path fill-rule="evenodd" d="M8 2h8a2.5 2.5 0 0 1 2.5 2.5v15A2.5 2.5 0 0 1 16 22H8a2.5 2.5 0 0 1-2.5-2.5v-15A2.5 2.5 0 0 1 8 2zm0 2v14.5h8V4h-2.2l-.4.8h-2.8l-.4-.8zM12 19.4a.9.9 0 1 0 0 1.8.9.9 0 1 0 0-1.8z"/></svg>',
    "web": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c2.6 2.8 2.6 15.2 0 18M12 3c-2.6 2.8-2.6 15.2 0 18"/></svg>',
}


def fiche(d: dict, infos: dict) -> str:
    e = html.escape
    nom, affiche, plats = d["name"], infos["nom"], infos["plats"]
    img = capture(d)
    if img:
        src, w, h = img
        forme = " portrait" if h > w else (" bandeau" if w > 2.2 * h else "")
        visuel = (f'<div class="visuel{forme}"><img src="{src}" width="{w}" height="{h}" '
                  f'alt="" loading="lazy" decoding="async"></div>')
    else:
        visuel = f'<div class="visuel vide">{ICONES[plats[0]]}</div>'
    puces = "".join(f'<li class="p-{p}" title="{PLATEFORMES[p][0]}">{ICONES[p]}</li>' for p in plats)
    recherche = e(f"{affiche} {nom} {infos['texte']} {d['description'] or ''}".lower())
    return (f'<article class="fiche p-{plats[0]}" data-nom="{e(nom)}" data-p="{" ".join(plats)}" data-q="{recherche}">\n'
            f'<a class="ouvrir" href="#/{e(nom)}" aria-label="Voir {e(affiche)}">{visuel}</a>\n'
            f'<div class="corps"><h3><a href="#/{e(nom)}">{e(affiche)}</a></h3><p>{e(infos["texte"])}</p></div>\n'
            f'<div class="pied"><ul class="puces">{puces}</ul><span class="action"></span></div>\n</article>')


def musiques() -> dict:
    """Les musiques d'ambiance déposées dans musique/ : jour, soir et nuit (.m4a, .mp3, .ogg ou .opus),
    avec titre et artiste pris dans musique/infos.json (affichés et crédités dans le bipeur).
    Sans fichier, le bipeur n'apparaît pas ; s'il en manque, le site prend celle du jour."""
    import hashlib
    dossier = ICI / "musique"
    infos = json.loads((dossier / "infos.json").read_text(encoding="utf-8")) if (dossier / "infos.json").exists() else {}
    trouve = {}
    for moment in ("jour", "soir", "nuit"):
        for ext in ("m4a", "mp3", "ogg", "opus"):
            f = dossier / f"{moment}.{ext}"
            if f.exists():
                empreinte = hashlib.sha1(f.read_bytes()).hexdigest()[:8]   # stable d'un déploiement à l'autre
                i = infos.get(moment, {})
                trouve[moment] = {"src": f"musique/{f.name}?v={empreinte}", "titre": i.get("titre") or moment.capitalize(),
                                  "artiste": i.get("artiste", "")}
                break
    return trouve


def main() -> None:
    tous = depots()
    rang = {n: i for i, n in enumerate(EN_PREMIER)}
    tous.sort(key=lambda d: rang.get(d["name"], len(rang)))   # tri stable : le reste par date
    donnees, fiches = {}, []
    for d in tous:
        dl = fichiers(d)
        infos = {
            "nom": NOMS.get(d["name"], d["name"]),
            "texte": SIMPLE.get(d["name"]) or d["description"] or "",
            "plats": plateformes(d, dl),
            "dl": [{"l": l, "u": u, "t": taille(s), "p": PLAT_DE_FICHIER.get(l.split(",")[0], ""), "principal": pr}
                   for l, u, s, pr in dl],
            "site": (d["homepageUrl"] or "") if "web" in (plateformes(d, dl)) else "",  # bouton « Ouvrir dans le navigateur »
            "version": d["latestRelease"]["tagName"].lstrip("v") if d["latestRelease"] and dl else "",
            "code": d["url"],
        }
        donnees[d["name"]] = infos
        fiches.append(fiche(d, infos))
        lecture(d)
    comptes = {k: sum(k in v["plats"] for v in donnees.values()) for k in PLATEFORMES}
    choix = [("tout", "Tout", len(tous))] + [(k, v[0], comptes[k]) for k, v in PLATEFORMES.items()]
    boutons = "".join(
        f'<button type="button" class="choix p-{k}" data-filtre="{k}" aria-pressed="{str(k == "tout").lower()}">'
        f'<span class="ico">{ICONES[k]}</span><span class="lib">{l}<small>{n} appli{"s" if n > 1 else ""}</small></span></button>'
        for k, l, n in choix)
    page = ((ICI / "gabarit.html").read_text(encoding="utf-8")
            .replace("{{PROJETS}}", "\n".join(fiches))
            .replace("{{CHOIX}}", boutons)
            .replace("{{DONNEES}}", json.dumps(donnees, ensure_ascii=False).replace("</", "<\\/"))
            .replace("{{MUSIQUE}}", json.dumps(musiques(), ensure_ascii=False).replace("</", "<\\/"))
            .replace("{{NB}}", str(len(tous)))
            .replace("{{DATE}}", datetime.now(timezone.utc).strftime("%d/%m/%Y")))
    (ICI / "index.html").write_text(page, encoding="utf-8")
    for f in LECTURE.glob("*.html"):
        if f.stem not in donnees:
            f.unlink()
    poids = sum(f.stat().st_size for f in IMAGES.glob("*.webp")) if IMAGES.exists() else 0
    print(f"index.html : {len(tous)} projets, {len(page) // 1024} Ko ; captures : {poids // 1024} Ko")


if __name__ == "__main__":
    main()
