#!/usr/bin/env python3
"""Raccourcit les descriptions trop longues sans ajouter de faits."""
import argparse
import html
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import unquote, urlsplit


RACINE = Path(__file__).resolve().parent.parent
BASE = "https://cyberbalise.fr"
ESPACE_SITEMAP = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
MAX_DESCRIPTION = 155


def pages_du_sitemap():
    for element in ET.parse(RACINE / "sitemap.xml").findall(
        f".//{ESPACE_SITEMAP}loc"
    ):
        adresse = element.text or ""
        url = urlsplit(adresse)
        if f"{url.scheme}://{url.netloc}" != BASE or not url.path.endswith("/"):
            raise ValueError(f"URL du sitemap inattendue : {adresse}")
        fichier = RACINE / unquote(url.path).lstrip("/") / "index.html"
        if url.path == "/":
            fichier = RACINE / "index.html"
        if not fichier.is_file():
            raise ValueError(f"Page absente du dépôt : {url.path}")
        yield url.path, fichier


def raccourcir(description):
    phrases = [
        description[:fin].strip()
        for fin in (
            correspondance.end()
            for correspondance in re.finditer(r"[.!?](?=\s|$)", description)
        )
    ]
    candidates = [phrase for phrase in phrases if len(phrase) <= MAX_DESCRIPTION]
    if candidates:
        return max(candidates, key=len)
    debut = description[:MAX_DESCRIPTION - 1].rsplit(" ", 1)[0].rstrip(" ,;:—-")
    if not debut:
        raise ValueError(f"Description impossible à raccourcir : {description}")
    return debut + "…"


def remplacer_meta(source, cle, valeur, attribut):
    motif = (
        rf"<meta\b(?=[^>]*\b{attribut}\s*=\s*['\"]{re.escape(cle)}['\"])[^>]*>"
    )
    valeur_html = html.escape(valeur, quote=True)
    balise = f'<meta {attribut}="{cle}" content="{valeur_html}">'
    if not re.search(motif, source, re.I):
        raise ValueError(f"Métadonnée absente : {cle}")
    return re.sub(motif, balise, source, count=1, flags=re.I)


def main():
    analyseur = argparse.ArgumentParser(description=__doc__)
    analyseur.add_argument("--appliquer", action="store_true", help="Enregistrer les changements.")
    args = analyseur.parse_args()
    changements = []
    for url, fichier in pages_du_sitemap():
        source = fichier.read_text(encoding="utf-8")
        correspondance = re.search(
            r"<meta\b(?=[^>]*\bname\s*=\s*['\"]description['\"])[^>]*"
            r"\bcontent\s*=\s*(['\"])(.*?)\1[^>]*>",
            source, re.I | re.S,
        )
        if not correspondance:
            raise ValueError(f"Meta description absente : {url}")
        ancienne = html.unescape(correspondance.group(2))
        if len(ancienne) <= MAX_DESCRIPTION:
            continue
        nouvelle = raccourcir(ancienne)
        resultat = source
        resultat = remplacer_meta(resultat, "description", nouvelle, "name")
        resultat = remplacer_meta(resultat, "og:description", nouvelle, "property")
        resultat = remplacer_meta(resultat, "twitter:description", nouvelle, "name")
        changements.append((url, fichier, ancienne, nouvelle, resultat))

    for url, fichier, ancienne, nouvelle, resultat in changements:
        print(f"{url} ({len(ancienne)} -> {len(nouvelle)}): {nouvelle}")
        if args.appliquer:
            with fichier.open("w", encoding="utf-8", newline="") as cible:
                cible.write(resultat)
    print(f"{len(changements)} description(s) {'modifiée(s)' if args.appliquer else 'à modifier'}.")


if __name__ == "__main__":
    main()
