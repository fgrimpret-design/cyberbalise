#!/usr/bin/env python3
"""Génère le flux RSS depuis les dates et métadonnées des actualités."""
import argparse
import html
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import format_datetime
from pathlib import Path
from urllib.parse import urlsplit


RACINE = Path(__file__).resolve().parent.parent
BASE = "https://cyberbalise.fr"


def extraire_meta(source, cle, attribut):
    balises = re.findall(r"<meta\b[^>]*>", source, re.I | re.S)
    for balise in balises:
        cle_trouvee = re.search(
            rf"\b{attribut}\s*=\s*['\"]{re.escape(cle)}['\"]", balise, re.I
        )
        if not cle_trouvee:
            continue
        valeur = re.search(r"\bcontent\s*=\s*(['\"])(.*?)\1", balise, re.I | re.S)
        if valeur:
            return html.unescape(valeur.group(2))
    return ""


def generer(sortie):
    espace = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    localisations = ET.parse(RACINE / "sitemap.xml").findall(".//s:loc", espace)
    articles = []
    sans_date = []
    for entree in localisations:
        adresse = (entree.text or "").strip()
        url = urlsplit(adresse)
        if not url.path.startswith("/actualites/") or url.path == "/actualites/":
            continue
        fichier = RACINE / Path(*url.path.strip("/").split("/")) / "index.html"
        if not fichier.is_file():
            raise ValueError(f"Page absente du dépôt : {url.path}")
        source = fichier.read_text(encoding="utf-8")
        date_texte = extraire_meta(source, "article:published_time", "property")
        titre = re.search(r"<title\b[^>]*>(.*?)</title\s*>", source, re.I | re.S)
        canonique = re.search(
            r"<link\b(?=[^>]*\brel\s*=\s*['\"]canonical['\"])[^>]*"
            r"\bhref\s*=\s*['\"]([^'\"]+)['\"][^>]*>",
            source, re.I | re.S
        )
        description = re.search(
            r"<meta\b(?=[^>]*\bname\s*=\s*['\"]description['\"])[^>]*"
            r"\bcontent\s*=\s*(['\"])(.*?)\1[^>]*>",
            source, re.I | re.S
        )
        if not date_texte or not titre or not canonique or not description:
            sans_date.append(url.path)
            continue
        date_publication = datetime.strptime(date_texte, "%Y-%m-%d").replace(tzinfo=timezone.utc)
        articles.append({
            "date": date_publication,
            "titre": re.sub(r"\s+", " ", html.unescape(titre.group(1))).strip(),
            "url": canonique.group(1),
            "description": html.unescape(description.group(2)),
        })

    articles.sort(key=lambda article: article["date"], reverse=True)
    articles = articles[:20]
    if not articles:
        raise ValueError("Aucune actualité datée exploitable pour le flux.")

    canal = ET.Element("rss", {"version": "2.0"})
    chaine = ET.SubElement(canal, "channel")
    for nom, valeur in (
        ("title", "CyberBalise — Actualités"),
        ("link", BASE + "/actualites/"),
        ("description", "Les dernières actualités et analyses de cybersécurité de CyberBalise."),
        ("language", "fr-FR"),
        ("lastBuildDate", format_datetime(datetime.now(timezone.utc))),
    ):
        ET.SubElement(chaine, nom).text = valeur
    for article in articles:
        element = ET.SubElement(chaine, "item")
        ET.SubElement(element, "title").text = article["titre"]
        ET.SubElement(element, "link").text = article["url"]
        ET.SubElement(element, "pubDate").text = format_datetime(article["date"])
        ET.SubElement(element, "description").text = article["description"]
        ET.SubElement(element, "guid", {"isPermaLink": "true"}).text = article["url"]

    sortie.parent.mkdir(parents=True, exist_ok=True)
    ET.ElementTree(canal).write(sortie, encoding="utf-8", xml_declaration=True)
    print(f"{len(articles)} actualité(s) ajoutée(s) au flux : {sortie}")
    if sans_date:
        print("Pages ignorées faute de métadonnées complètes : " + ", ".join(sans_date))


def main():
    analyseur = argparse.ArgumentParser(description=__doc__)
    analyseur.add_argument("--sortie", type=Path, default=RACINE / "feed.xml")
    args = analyseur.parse_args()
    generer(args.sortie.resolve())


if __name__ == "__main__":
    main()
