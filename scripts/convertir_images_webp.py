#!/usr/bin/env python3
"""Crée des variantes WebP et les utilise avec un repli vers les images sources."""
import argparse
import html
from io import BytesIO
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import unquote, urlsplit

from PIL import Image, ImageOps


RACINE = Path(__file__).resolve().parent.parent
BASE = "https://cyberbalise.fr"
ESPACE_SITEMAP = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
EXCLUS = ("logo", "social-", "provider-logos", "vpn-providers", "pixel", "tracking")


def attributs(balise):
    return {
        nom.lower(): html.unescape(valeur)
        for nom, _, valeur in re.findall(
            r"([:\w-]+)\s*=\s*(['\"])(.*?)\2", balise, re.S
        )
    }


def fichiers_sitemap():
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


def source_image(balise, page):
    attrs = attributs(balise)
    adresse = attrs.get("src", "").split("?", 1)[0].split("#", 1)[0]
    if not adresse.startswith("/assets/img/"):
        return None
    if Path(urlsplit(adresse).path).suffix.lower() not in (".jpg", ".jpeg", ".png"):
        return None
    if any(mot in adresse.lower() for mot in EXCLUS):
        return None
    chemin = (RACINE / unquote(adresse.lstrip("/"))).resolve()
    if not chemin.is_relative_to(RACINE) or not chemin.is_file():
        raise ValueError(f"Image référencée absente dans {page}: {adresse}")
    return adresse, chemin, chemin.with_suffix(".webp")


def convertir(source, destination):
    with Image.open(source) as image:
        image = ImageOps.exif_transpose(image)
        if image.mode not in ("RGB", "RGBA"):
            image = image.convert("RGBA" if "A" in image.getbands() else "RGB")
        profil = image.info.get("icc_profile")
        largeur = image.width
        while True:
            redimensionnee = image
            if largeur < image.width:
                hauteur = round(image.height * largeur / image.width)
                redimensionnee = image.resize((largeur, hauteur), Image.Resampling.LANCZOS)
            tampon = BytesIO()
            options = {"format": "WEBP", "quality": 80, "method": 6}
            if profil:
                options["icc_profile"] = profil
            redimensionnee.save(tampon, **options)
            if tampon.tell() <= 150 * 1024:
                destination.write_bytes(tampon.getvalue())
                return
            if largeur <= 640:
                raise ValueError(f"Impossible d’alléger sous 150 Ko : {source}")
            largeur = max(640, int(largeur * 0.9))


def proteger_scripts(source):
    masque = list(source)
    for correspondance in re.finditer(
        r"<(script|style)\b[^>]*>.*?</\1\s*>", source, re.I | re.S
    ):
        for position in range(correspondance.start(), correspondance.end()):
            if source[position] not in "\r\n":
                masque[position] = " "
    return "".join(masque)


def main():
    analyseur = argparse.ArgumentParser(description=__doc__)
    analyseur.add_argument("--appliquer", action="store_true", help="Créer les WebP et modifier les pages.")
    args = analyseur.parse_args()
    variantes = {}
    modifications = []

    for url, page in fichiers_sitemap():
        source = page.read_text(encoding="utf-8")
        masque = proteger_scripts(source)
        balises = list(re.finditer(r"<img\b[^>]*>", masque, re.I | re.S))
        remplacements = []
        for balise in balises:
            attrs = attributs(balise.group(0))
            infos = source_image(balise.group(0), page)
            if not infos or "srcset" in attrs:
                continue
            adresse, fichier_image, webp = infos
            if not webp.is_file():
                variantes[webp] = fichier_image
            avant_image = source[:balise.start()]
            debut_picture = avant_image.rfind("<picture")
            fin_picture = avant_image.rfind("</picture")
            dans_picture = debut_picture > fin_picture
            if re.search(
                rf"<source\b[^>]*\bsrcset\s*=\s*['\"]{re.escape(adresse.rsplit('.', 1)[0] + '.webp')}['\"]",
                source[debut_picture:balise.start()] if dans_picture else "", re.I | re.S
            ):
                continue
            if dans_picture:
                raise ValueError(f"Balise img dans un picture sans WebP : {page}")
            attributs_image = balise.group(0)
            picture = (
                '<picture class="seo-picture">'
                f'<source srcset="{html.escape(adresse.rsplit(".", 1)[0] + ".webp", quote=True)}" type="image/webp">'
                + attributs_image
                + "</picture>"
            )
            remplacements.append((balise.start(), balise.end(), picture))

        resultat = source
        for debut, fin, remplacement in reversed(remplacements):
            resultat = resultat[:debut] + remplacement + resultat[fin:]
        if resultat != source:
            modifications.append((url, page, resultat, len(remplacements)))

    print(f"{len(variantes)} variante(s) WebP à créer ; {sum(n for _, _, _, n in modifications)} image(s) à convertir sur {len(modifications)} page(s).")
    if not args.appliquer:
        for destination, source in list(variantes.items())[:12]:
            print(f"  {source.relative_to(RACINE)} -> {destination.relative_to(RACINE)}")
        return

    for destination, source in variantes.items():
        convertir(source, destination)
    for _, page, resultat, _ in modifications:
        with page.open("w", encoding="utf-8", newline="") as cible:
            cible.write(resultat)
    print("Variantes WebP créées et pages mises à jour.")


if __name__ == "__main__":
    main()
