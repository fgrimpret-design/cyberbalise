#!/usr/bin/env python3
"""Aligne les signatures visibles des articles sur leur auteur éditorial."""
import argparse
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path


RACINE = Path(__file__).resolve().parent.parent
BASE = "https://cyberbalise.fr"
ESPACE_SITEMAP = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
SIGNATURE = "La Rédaction CyberBalise"


def date_article(source, url):
    blocs = re.findall(
        r"<script\b(?=[^>]*type\s*=\s*['\"]application/ld\+json['\"])[^>]*>(.*?)</script\s*>",
        source, re.I | re.S,
    )
    dates = []
    for bloc in blocs:
        donnees = json.loads(bloc)
        noeuds = donnees.get("@graph", [donnees]) if isinstance(donnees, dict) else donnees
        if isinstance(noeuds, dict):
            noeuds = [noeuds]
        for noeud in noeuds if isinstance(noeuds, list) else []:
            if not isinstance(noeud, dict):
                continue
            types = noeud.get("@type", [])
            if isinstance(types, str):
                types = [types]
            if "Article" in types:
                date = noeud.get("datePublished")
                if not date:
                    raise ValueError(f"datePublished absente : {url}")
                dates.append(date)
    if len(dates) > 1:
        raise ValueError(f"Plusieurs nœuds Article sur {url}")
    return dates[0] if dates else None


def actualiser(source, url):
    date_schema = date_article(source, url)
    if date_schema is None:
        return source, False
    meta = re.search(
        r"<div\b(?=[^>]*\bclass\s*=\s*['\"][^'\"]*\bnews-meta\b[^'\"]*['\"])[^>]*>"
        r"(.*?)</div\s*>",
        source, re.I | re.S,
    )
    if not meta:
        raise ValueError(f"Bloc de signature visible absent : {url}")
    dates_visibles = re.findall(
        r"<time\b[^>]*\bdatetime\s*=\s*['\"]([^'\"]+)['\"][^>]*>",
        meta.group(1), re.I | re.S,
    )
    if dates_visibles != [date_schema]:
        raise ValueError(f"La date visible ne correspond pas à datePublished : {url}")

    contenu = meta.group(1)
    auteur = re.search(r"<span>\s*Par\s+(.*?)\s*</span>", contenu, re.I | re.S)
    if not auteur:
        raise ValueError(f"Signature éditoriale visible absente : {url}")
    nom_actuel = re.sub(r"\s+", " ", re.sub(r"<[^>]*>", " ", auteur.group(1))).strip()
    if nom_actuel == SIGNATURE and 'href="/a-propos/"' in auteur.group(1):
        return source, False
    if nom_actuel == SIGNATURE:
        remplacement = f'<span>Par <a href="/a-propos/">{SIGNATURE}</a></span>'
    elif nom_actuel == "CyberBalise":
        remplacement = f'<span>Par <a href="/a-propos/">{SIGNATURE}</a></span>'
    else:
        raise ValueError(f"Signature inattendue « {nom_actuel} » : {url}")

    contenu = contenu[:auteur.start()] + remplacement + contenu[auteur.end():]
    resultat = source[:meta.start(1)] + contenu + source[meta.end(1):]
    return resultat, True


def actualiser_signature_comparatif(source, url):
    titre = re.search(r"<h1\b[^>]*>.*?</h1\s*>", source, re.I | re.S)
    if not titre:
        raise ValueError(f"Titre H1 absent : {url}")
    bloc = re.search(
        r"(<(div|p)\b(?=[^>]*\bclass\s*=\s*['\"][^'\"]*\bmeta\b[^'\"]*['\"])[^>]*>)"
        r"(.*?)</\2\s*>",
        source[titre.end():], re.I | re.S,
    )
    if not bloc:
        raise ValueError(f"Bloc de métadonnées visible absent : {url}")
    contenu = bloc.group(3)
    auteur = re.search(r"<span\b[^>]*>\s*Par\s+(.*?)</span\s*>", contenu, re.I | re.S)
    signature = f'<span>Par <a href="/a-propos/">{SIGNATURE}</a></span>'
    if auteur:
        nom = re.sub(r"\s+", " ", re.sub(r"<[^>]*>", " ", auteur.group(1))).strip()
        if nom != SIGNATURE:
            raise ValueError(f"Signature inattendue « {nom} » : {url}")
        if 'href="/a-propos/"' in auteur.group(1):
            return source, False
        contenu = contenu[:auteur.start()] + signature + contenu[auteur.end():]
    else:
        contenu = signature + contenu
    debut = titre.end() + bloc.start(3)
    fin = titre.end() + bloc.end(3)
    return source[:debut] + contenu + source[fin:], True


def main():
    analyseur = argparse.ArgumentParser(description=__doc__)
    analyseur.add_argument("--appliquer", action="store_true", help="Enregistrer les changements.")
    args = analyseur.parse_args()
    pages = ET.parse(RACINE / "sitemap.xml")
    changements = []
    articles = 0
    pages_offres = 0
    for loc in pages.findall(f".//{ESPACE_SITEMAP}loc"):
        adresse = (loc.text or "").strip()
        if not adresse.startswith(BASE + "/"):
            raise ValueError(f"URL du sitemap inattendue : {adresse}")
        chemin_url = adresse[len(BASE):]
        fichier = RACINE / chemin_url.strip("/") / "index.html"
        if chemin_url == "/":
            fichier = RACINE / "index.html"
        if not fichier.is_file():
            raise ValueError(f"Page absente du dépôt : {chemin_url}")
        source = fichier.read_text(encoding="utf-8")
        date = date_article(source, chemin_url)
        if date is not None:
            articles += 1
            resultat, modifiee = actualiser(source, chemin_url)
        elif chemin_url.startswith("/offres/"):
            pages_offres += 1
            resultat, modifiee = actualiser_signature_comparatif(source, chemin_url)
        else:
            continue
        if modifiee:
            changements.append((chemin_url, fichier, resultat))

    for chemin_url, fichier, contenu in changements:
        print(chemin_url)
        if args.appliquer:
            with fichier.open("w", encoding="utf-8", newline="") as cible:
                cible.write(contenu)
    print(
        f"{len(changements)} signature(s) à actualiser sur "
        f"{articles} article(s) et {pages_offres} fiche(s)/comparatif(s)."
    )
    if not args.appliquer:
        print("Prévisualisation seulement; utiliser --appliquer pour enregistrer.")


if __name__ == "__main__":
    main()
