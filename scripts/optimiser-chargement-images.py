#!/usr/bin/env python3
"""Diffère les images secondaires et priorise les visuels LCP identifiés."""
import argparse
import json
import re
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path


RACINE = Path(__file__).resolve().parent.parent
BASE = "https://cyberbalise.fr"
ESPACE_SITEMAP = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
URL_HERO = "/assets/img/hero-home.jpg?v=1"
ELEMENTS_SANS_CONTENU = {
    "area", "base", "br", "col", "embed", "hr", "img", "input",
    "link", "meta", "param", "source", "track", "wbr",
}


class AnalyseurImages(HTMLParser):
    def __init__(self, source):
        super().__init__(convert_charrefs=False)
        self.source = source
        self.debuts_lignes = [0]
        self.debuts_lignes.extend(
            resultat.end() for resultat in re.finditer("\n", source)
        )
        self.pile = []
        self.images = []

    def position(self):
        ligne, colonne = self.getpos()
        return self.debuts_lignes[ligne - 1] + colonne

    def handle_starttag(self, etiquette, attributs):
        debut = self.position()
        texte_balise = self.get_starttag_text()
        cadre = {
            "tag": etiquette.lower(),
            "attrs": {nom.lower(): valeur or "" for nom, valeur in attributs},
            "start": debut,
            "open_end": debut + len(texte_balise),
            "end": None,
        }
        if etiquette.lower() == "img":
            self.images.append({"frame": cadre, "ancestors": list(self.pile)})
        if etiquette.lower() not in ELEMENTS_SANS_CONTENU:
            self.pile.append(cadre)

    def handle_startendtag(self, etiquette, attributs):
        self.handle_starttag(etiquette, attributs)
        if etiquette.lower() not in ELEMENTS_SANS_CONTENU:
            self.handle_endtag(etiquette)

    def handle_endtag(self, etiquette):
        etiquette = etiquette.lower()
        for index in range(len(self.pile) - 1, -1, -1):
            if self.pile[index]["tag"] == etiquette:
                self.pile = self.pile[:index]
                return


def pages_sitemap():
    pages = {}
    sitemap = ET.parse(RACINE / "sitemap.xml")
    for loc in sitemap.findall(f".//{ESPACE_SITEMAP}loc"):
        adresse = (loc.text or "").strip()
        if not adresse.startswith(BASE + "/"):
            raise ValueError(f"URL du sitemap inattendue : {adresse}")
        chemin_url = adresse[len(BASE):]
        fichier = RACINE / chemin_url.strip("/") / "index.html"
        if chemin_url == "/":
            fichier = RACINE / "index.html"
        if not fichier.is_file():
            raise ValueError(f"Page absente du dépôt : {chemin_url}")
        pages[chemin_url] = fichier
    return pages


def contient_type_article(source):
    blocs = re.findall(
        r"<script\b(?=[^>]*type\s*=\s*['\"]application/ld\+json['\"])[^>]*>(.*?)</script\s*>",
        source, re.I | re.S,
    )
    for bloc in blocs:
        donnees = json.loads(bloc)
        noeuds = donnees.get("@graph", [donnees]) if isinstance(donnees, dict) else donnees
        if isinstance(noeuds, dict):
            noeuds = [noeuds]
        if isinstance(noeuds, list):
            for noeud in noeuds:
                if not isinstance(noeud, dict):
                    continue
                types = noeud.get("@type", [])
                if isinstance(types, str):
                    types = [types]
                if "Article" in types:
                    return True
    return False


def modifier_balise(balise, nom, valeur):
    motif = rf"\b{re.escape(nom)}\s*=\s*(['\"])(.*?)\1"
    resultat = re.search(motif, balise, re.I | re.S)
    if resultat:
        if resultat.group(2).lower() == valeur.lower():
            return balise
        return balise[:resultat.start(2)] + valeur + balise[resultat.end(2):]
    fin = balise.rfind(">")
    return balise[:fin] + f' {nom}="{valeur}"' + balise[fin:]


def traiter_page(source, chemin_url):
    analyseur = AnalyseurImages(source)
    analyseur.feed(source)
    article = contient_type_article(source)
    modifications = []
    image_lcp = None

    for image in analyseur.images:
        cadre = image["frame"]
        ancetres = image["ancestors"]
        classes_ancetres = [
            parent["attrs"].get("class", "").split()
            for parent in ancetres
        ]
        dans_entete = any(parent["tag"] == "header" for parent in ancetres)
        dans_hero = any(
            {"hero", "pagehead", "news-hero"} & set(classes)
            for classes in classes_ancetres
        )
        visuel_article = any(
            parent["tag"] == "figure"
            and "news-visual" in parent["attrs"].get("class", "").split()
            for parent in ancetres
        )
        source_image = cadre["attrs"].get("src", "")

        if article and visuel_article:
            if image_lcp is not None:
                raise ValueError(f"Plusieurs images LCP candidates : {chemin_url}")
            image_lcp = cadre
            continue
        if dans_entete or dans_hero or not source_image:
            continue
        if "loading" not in cadre["attrs"]:
            balise = source[cadre["start"]:cadre["open_end"]]
            modifications.append((
                cadre["start"], cadre["open_end"],
                modifier_balise(balise, "loading", "lazy"),
            ))

    if article and image_lcp is None:
        raise ValueError(f"Image principale d’article introuvable : {chemin_url}")
    if image_lcp:
        balise = source[image_lcp["start"]:image_lcp["open_end"]]
        balise = modifier_balise(balise, "loading", "eager")
        balise = modifier_balise(balise, "fetchpriority", "high")
        modifications.append((image_lcp["start"], image_lcp["open_end"], balise))

    if chemin_url == "/" and not re.search(
        r'<link\b(?=[^>]*\brel\s*=\s*["\']preload["\'])'
        r'(?=[^>]*\bas\s*=\s*["\']image["\'])'
        r'(?=[^>]*\bhref\s*=\s*["\']' + re.escape(URL_HERO) + r'["\'])[^>]*>',
        source, re.I,
    ):
        fermeture = re.search(r"</head\s*>", source, re.I)
        if not fermeture:
            raise ValueError("Balise head absente de la page d’accueil.")
        lien = f'<link rel="preload" as="image" href="{URL_HERO}" fetchpriority="high">\n'
        modifications.append((fermeture.start(), fermeture.start(), lien))

    resultat = source
    for debut, fin, remplacement in sorted(modifications, key=lambda ligne: ligne[0], reverse=True):
        resultat = resultat[:debut] + remplacement + resultat[fin:]
    return resultat, sum(
        1 for image in analyseur.images
        if "loading" not in image["frame"]["attrs"]
        and image["frame"] is not image_lcp
        and image["frame"]["attrs"].get("src")
        and not any(parent["tag"] == "header" for parent in image["ancestors"])
        and not any(
            {"hero", "pagehead", "news-hero"} & set(parent["attrs"].get("class", "").split())
            for parent in image["ancestors"]
        )
    ), bool(image_lcp)


def main():
    analyseur_args = argparse.ArgumentParser(description=__doc__)
    analyseur_args.add_argument("--appliquer", action="store_true", help="Enregistrer les changements.")
    args = analyseur_args.parse_args()
    pages = pages_sitemap()
    changements = []
    images_differees = 0
    images_prioritaires = 0
    for chemin_url, fichier in pages.items():
        source = fichier.read_text(encoding="utf-8")
        resultat, differees, prioritaire = traiter_page(source, chemin_url)
        images_differees += differees
        images_prioritaires += int(prioritaire)
        if resultat != source:
            changements.append((chemin_url, fichier, resultat))
    for chemin_url, fichier, contenu in changements:
        if args.appliquer:
            with fichier.open("w", encoding="utf-8", newline="") as cible:
                cible.write(contenu)
        print(chemin_url)
    print(
        f"{len(changements)} page(s), {images_differees} image(s) différée(s), "
        f"{images_prioritaires} visuel(s) LCP prioritaire(s)."
    )
    if not args.appliquer:
        print("Prévisualisation seulement; utiliser --appliquer pour enregistrer.")


if __name__ == "__main__":
    main()
