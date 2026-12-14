#!/usr/bin/env python3
"""Ajoute les dimensions intrinsèques aux images locales du sitemap."""
import argparse
import html
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import unquote, urlsplit

from PIL import Image


RACINE = Path(__file__).resolve().parent.parent
BASE = "https://cyberbalise.fr"
ESPACE_SITEMAP = "{http://www.sitemaps.org/schemas/sitemap/0.9}"


def attributs(balise):
    return {
        nom.lower(): valeur
        for nom, _, valeur in re.findall(
            r"([:\w-]+)\s*=\s*(['\"])(.*?)\2", balise, re.S
        )
    }


def dimensions_image(chemin):
    if chemin.suffix.lower() == ".svg":
        source = chemin.read_text(encoding="utf-8", errors="replace")[:4096]
        viewbox = re.search(r"\bviewBox\s*=\s*['\"]([^'\"]+)['\"]", source, re.I)
        if viewbox:
            valeurs = re.findall(r"[-+]?\d*\.?\d+", viewbox.group(1))
            if len(valeurs) == 4:
                return round(float(valeurs[2])), round(float(valeurs[3]))
        racine = re.search(r"<svg\b([^>]*)>", source, re.I | re.S)
        if racine:
            dimensions = re.findall(
                r"\b(width|height)\s*=\s*['\"]([\d.]+)(?:px)?['\"]",
                racine.group(1), re.I
            )
            par_nom = {nom.lower(): round(float(valeur)) for nom, valeur in dimensions}
            if "width" in par_nom and "height" in par_nom:
                return par_nom["width"], par_nom["height"]
        return None
    with Image.open(chemin) as image:
        return image.size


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


def traiter_balise(balise, fichier_page):
    attrs = attributs(balise)
    if "width" in attrs and "height" in attrs:
        return balise, False, None
    source = html.unescape(attrs.get("src", "")).split("?", 1)[0].split("#", 1)[0]
    if not source or source.startswith(("data:", "blob:", "http://", "https://")):
        return balise, False, source or "(src dynamique ou absent)"
    image = (RACINE / unquote(source.lstrip("/"))) if source.startswith("/") else (fichier_page.parent / unquote(source))
    image = image.resolve()
    if not image.is_relative_to(RACINE) or not image.is_file():
        return balise, False, source
    dimensions = dimensions_image(image)
    if not dimensions or dimensions[0] <= 0 or dimensions[1] <= 0:
        return balise, False, source
    largeur = attrs.get("width", str(dimensions[0]))
    hauteur = attrs.get("height", str(dimensions[1]))
    if "width" in attrs and "height" not in attrs:
        hauteur = str(dimensions[1])
    elif "height" in attrs and "width" not in attrs:
        largeur = str(dimensions[0])
    ajout = ""
    if "width" not in attrs:
        ajout += f' width="{largeur}"'
    if "height" not in attrs:
        ajout += f' height="{hauteur}"'
    fin = balise.rfind(">")
    debut_fin = fin - 1 if balise[:fin].rstrip().endswith("/") else fin
    return balise[:debut_fin] + ajout + balise[debut_fin:], True, None


def main():
    analyseur = argparse.ArgumentParser(description=__doc__)
    analyseur.add_argument("--appliquer", action="store_true", help="Enregistrer les modifications.")
    args = analyseur.parse_args()
    total_images = 0
    pages_modifiees = 0
    non_resolues = set()
    for url, fichier in pages_du_sitemap():
        source = fichier.read_text(encoding="utf-8")
        modifiee = False

        def remplacer(correspondance):
            nonlocal total_images, modifiee
            balise, modif, inconnue = traiter_balise(correspondance.group(0), fichier)
            if modif:
                total_images += 1
                modifiee = True
            if inconnue:
                non_resolues.add((url, inconnue))
            return balise

        resultat = re.sub(r"<img\b[^>]*>", remplacer, source, flags=re.I | re.S)
        if modifiee:
            pages_modifiees += 1
            if args.appliquer:
                with fichier.open("w", encoding="utf-8", newline="") as cible:
                    cible.write(resultat)
    print(f"{total_images} balise(s) image à dimensionner sur {pages_modifiees} page(s).")
    if non_resolues:
        print(f"{len(non_resolues)} source(s) dynamique(s), distante(s) ou absente(s) laissée(s) inchangée(s) :")
        for url, source in sorted(non_resolues):
            print(f"  {url} : {source}")
    if args.appliquer:
        print("Dimensions ajoutées.")


if __name__ == "__main__":
    main()
