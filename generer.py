#!/usr/bin/env python3
"""Génère index.html à partir des dépôts PUBLICS de TmzVQS sur GitHub.

Une seule page, tout est dedans (CSS, données, petit script de filtre) :
aucune police, image ou requête externe, donc pas de temps de chargement.

Usage : python3 generer.py
Jeton : GITHUB_TOKEN dans l'environnement, sinon celui de `gh auth token`.
Pour cacher un dépôt : EXCLURE. Pour renommer ou mettre en avant : NOMS, A_LA_UNE.
"""
import html
import json
import os
import re
import subprocess
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

COMPTE = "TmzVQS"
ICI = Path(__file__).resolve().parent
EXCLURE: set[str] = {"TmzVQS.github.io", "TmzVQS"}
A_LA_UNE = ["MeloDyx", "Nutrifood", "DomoTech", "Pellicule"]
NOMS = {
    "MeloDyx": "MéloDyx", "MeloDyx-Desktop": "MéloDyx Desktop", "Monivie": "Moni-vie",
    "Medifiche": "Médifiche", "Nutrifood": "NutriFood", "Depot": "Dépôt",
    "HyperOuieCloudIIIBazzite": "HyperOuïe", "windows-sync-horloge": "Sync horloge Windows",
    "MacWiFiSigner": "Mac Wi-Fi Signer", "SansGoogle": "Sans Google", "TestEcran": "Test Écran",
    "BazziteAutoUpdater": "Bazzite Auto Updater", "MesDroits": "Mes Droits",
    "MinimalSteam": "Minimal Steam", "SteamJaquettes": "Steam Jaquettes",
    "ClairObscur": "Clair Obscur", "AtelierNX": "Atelier NX", "PowerCap": "PowerCap",
}
# Plateformes imposées quand sujets et description trompent la détection.
FORCEES = {"MeloDyx-Desktop": ["mac", "windows", "linux"], "Recomps": ["mac"],
           "SansGoogle": ["web"], "windows-sync-horloge": ["windows"]}
DESCRIPTIONS = {
    "SaveSteam": "Appli web locale : parcourir les préfixes Proton de Steam et sauvegarder les parties des jeux",
}

PLATEFORMES = {  # clé : (libellé, mots dans les sujets ou la description)
    "android": ("Android", ["android"]),
    "mac": ("macOS", ["macos", "mac ", "(mac)", "mac,", "mac/"]),
    "windows": ("Windows", ["windows"]),
    "linux": ("Linux", ["linux", "bazzite", "appimage"]),
    "web": ("Web", ["navigateur", "web-app", "github-pages", "web app"]),
}
THEMES = {
    "prive": ("Vie privée", ["no-tracking", "privacy", "degoogled", "rgpd", "end-to-end-encryption"]),
    "sante": ("Santé", ["health", "nutrition", "santé"]),
    "jeux": ("Jeux", ["steam", "game-launcher", "emulation", "doom", "game-library", "recomp", "switch"]),
    "musique": ("Musique et vidéo", ["music-player", "movies", "media-library", "youtube"]),
}

REQUETE = """
query($login: String!) {
  user(login: $login) {
    repositories(first: 100, privacy: PUBLIC, ownerAffiliations: OWNER,
                 orderBy: {field: PUSHED_AT, direction: DESC}) {
      nodes {
        name description url homepageUrl isFork isArchived stargazerCount pushedAt
        primaryLanguage { name color }
        repositoryTopics(first: 30) { nodes { topic { name } } }
        latestRelease { tagName }
      }
    }
  }
}"""


def jeton() -> str:
    t = os.environ.get("GITHUB_TOKEN")
    if t:
        return t
    return subprocess.run(["gh", "auth", "token"], check=True, capture_output=True, text=True).stdout.strip()


def depots() -> list[dict]:
    corps = json.dumps({"query": REQUETE, "variables": {"login": COMPTE}}).encode()
    req = urllib.request.Request("https://api.github.com/graphql", data=corps, headers={
        "Authorization": f"bearer {jeton()}", "Content-Type": "application/json",
        "User-Agent": "generateur-vitrine"})
    with urllib.request.urlopen(req, timeout=30) as r:
        donnees = json.load(r)
    if "errors" in donnees:
        raise SystemExit(donnees["errors"])
    return [d for d in donnees["data"]["user"]["repositories"]["nodes"]
            if not d["isFork"] and not d["isArchived"] and d["name"] not in EXCLURE]


def trouver(table: dict, texte: str) -> list[str]:
    return [cle for cle, (_, mots) in table.items() if any(m in texte for m in mots)]


def monogramme(nom: str) -> str:
    majuscules = re.findall(r"[A-ZÉ]", nom)
    return ("".join(majuscules[:2]) if len(majuscules) >= 2 else nom[:2]).title()[:2]


TEINTES = {"android": (142, 172), "mac": (239, 262), "windows": (199, 221), "linux": (25, 340),
           "web": (330, 290)}


def fiche(d: dict, grande: bool = False) -> str:
    nom = d["name"]
    affiche = NOMS.get(nom, nom)
    desc = DESCRIPTIONS.get(nom) or d["description"] or ""
    sujets = [n["topic"]["name"] for n in d["repositoryTopics"]["nodes"]]
    texte = (" ".join(sujets) + " " + desc.lower() + " ").lower()
    plats = FORCEES.get(nom) or trouver(PLATEFORMES, texte)
    if not plats and (d["primaryLanguage"] or {}).get("name") == "HTML":
        plats = ["web"]
    themes = trouver(THEMES, texte)
    h1, h2 = TEINTES.get(plats[0] if plats else "web", (250, 300))
    lang = d["primaryLanguage"] or {}
    e = html.escape
    puces = "".join(f'<li>{PLATEFORMES[p][0]}</li>' for p in plats)
    version = d["latestRelease"]["tagName"] if d["latestRelease"] else ""
    liens = [f'<a href="{e(d["url"])}">Code</a>']
    if version:
        liens.insert(0, f'<a class="principal" href="{e(d["url"])}/releases/latest">Télécharger</a>')
    if d["homepageUrl"]:
        liens.insert(0, f'<a class="principal" href="{e(d["homepageUrl"])}">Ouvrir</a>')
    meta = []
    if lang:
        meta.append(f'<span><i style="background:{e(lang.get("color") or "#888")}"></i>{e(lang["name"])}</span>')
    if version:
        meta.append(f'<span>{e(version)}</span>')
    if d["stargazerCount"]:
        meta.append(f'<span>★ {d["stargazerCount"]}</span>')
    recherche = e(f"{affiche} {nom} {desc} {' '.join(sujets)}".lower())
    return f'''<article class="fiche{' grande' if grande else ''}" data-f="{' '.join(plats + themes)}" data-q="{recherche}">
  <div class="tete"><span class="mono" style="--h1:{h1};--h2:{h2}">{e(monogramme(affiche))}</span>
    <div><h3>{e(affiche)}</h3><ul class="plats">{puces}</ul></div></div>
  <p>{e(desc)}</p>
  <div class="pied"><div class="meta">{''.join(meta)}</div><div class="liens">{''.join(liens)}</div></div>
</article>'''


def main() -> None:
    tous = depots()
    par_nom = {d["name"]: d for d in tous}
    une = [par_nom[n] for n in A_LA_UNE if n in par_nom]
    reste = [d for d in tous if d["name"] not in A_LA_UNE]
    versions = sum(1 for d in tous if d["latestRelease"])
    filtres = [("tout", "Tout")] + [(k, v[0]) for k, v in PLATEFORMES.items()] + [(k, v[0]) for k, v in THEMES.items()]
    boutons = "".join(f'<button type="button" data-filtre="{k}" aria-pressed="{str(k == "tout").lower()}">{v}</button>'
                      for k, v in filtres)
    gabarit = (ICI / "gabarit.html").read_text(encoding="utf-8")
    page = (gabarit
            .replace("{{A_LA_UNE}}", "\n".join(fiche(d, True) for d in une))
            .replace("{{PROJETS}}", "\n".join(fiche(d) for d in une + reste))
            .replace("{{FILTRES}}", boutons)
            .replace("{{NB_PROJETS}}", str(len(tous)))
            .replace("{{NB_VERSIONS}}", str(versions))
            .replace("{{DATE}}", datetime.now(timezone.utc).strftime("%d/%m/%Y")))
    (ICI / "index.html").write_text(page, encoding="utf-8")
    print(f"index.html : {len(tous)} projets, {len(page) // 1024} Ko")


if __name__ == "__main__":
    main()
