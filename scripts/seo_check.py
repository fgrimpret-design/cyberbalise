#!/usr/bin/env python3
"""Vérifie localement les critères SEO des pages HTML publiques."""
import html
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import urlsplit


BASE = "https://cyberbalise.fr"
ESPACE_SITEMAP = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
MAX_TITLE = 60
MIN_TITLE = 30
MAX_DESCRIPTION = 155


def attributs(balise):
    return {
        nom.lower(): html.unescape(valeur)
        for nom, _, valeur in re.findall(
            r"([:\w-]+)\s*=\s*(['\"])(.*?)\2", balise, re.S
        )
    }


def texte_sans_balises(source):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]*>", " ", source))).strip()


def pages_html(racine):
    sitemap = racine / "sitemap.xml"
    if sitemap.is_file():
        pages = []
        for loc in ET.parse(sitemap).findall(f".//{ESPACE_SITEMAP}loc"):
            adresse = (loc.text or "").strip()
            url = urlsplit(adresse)
            if f"{url.scheme}://{url.netloc}" != BASE:
                raise ValueError(f"URL du sitemap inattendue : {adresse}")
            chemin = racine / Path(*url.path.strip("/").split("/")) / "index.html"
            if url.path == "/":
                chemin = racine / "index.html"
            if not chemin.is_file():
                raise ValueError(f"Page absente : {url.path}")
            pages.append((url.path, chemin))
        return pages
    return [
        ("/" + fichier.relative_to(racine).as_posix().replace("index.html", "").rstrip("/") + "/", fichier)
        for fichier in racine.rglob("index.html")
        if not any(part in {"backoffice", "tests", "node_modules", ".git"} for part in fichier.parts)
    ]


def verifier(racine):
    erreurs, avertissements = [], []
    pages = pages_html(racine)
    pages_comparatives = {
        "/offres/": 4,
        "/offres/antivirus/": 5,
        "/offres/gestionnaires-mots-de-passe/": 5,
        "/offres/sauvegardes-cloud/": 6,
        "/offres/vpn/": 8,
    }
    apercus_dynamiques = 0
    for chemin_url, fichier in pages:
        source = fichier.read_text(encoding="utf-8")
        etiquette = chemin_url
        titre_match = re.search(r"<title\b[^>]*>(.*?)</title\s*>", source, re.I | re.S)
        titre = texte_sans_balises(titre_match.group(1)) if titre_match else ""
        if not titre:
            erreurs.append(f"{etiquette} titre absent")
        elif len(titre) > MAX_TITLE:
            erreurs.append(f"{etiquette} titre de {len(titre)} caractères (> {MAX_TITLE})")
        elif len(titre) < MIN_TITLE:
            avertissements.append(f"{etiquette} titre court ({len(titre)} caractères)")

        metadonnees = [
            attributs(balise)
            for balise in re.findall(r"<meta\b[^>]*>", source, re.I | re.S)
        ]
        description = next(
            (item.get("content", "") for item in metadonnees if item.get("name", "").lower() == "description"),
            "",
        )
        if not description:
            erreurs.append(f"{etiquette} meta description absente")
        elif len(description) > MAX_DESCRIPTION:
            erreurs.append(f"{etiquette} description de {len(description)} caractères (> {MAX_DESCRIPTION})")

        canonique = next(
            (
                attributs(balise).get("href", "")
                for balise in re.findall(r"<link\b[^>]*>", source, re.I | re.S)
                if "canonical" in attributs(balise).get("rel", "").lower().split()
            ),
            "",
        )
        if not canonique:
            erreurs.append(f"{etiquette} canonical absente")
        elif not canonique.startswith("https://"):
            erreurs.append(f"{etiquette} canonical non absolue")
        elif canonique.rstrip("/") != (BASE + chemin_url).rstrip("/"):
            erreurs.append(f"{etiquette} canonical inattendue : {canonique}")

        images_og = [
            item.get("content", "")
            for item in metadonnees
            if item.get("property", "").lower() == "og:image"
        ]
        if not images_og:
            erreurs.append(f"{etiquette} og:image absente")
        elif not images_og[0].startswith("https://"):
            erreurs.append(f"{etiquette} og:image non absolue")
        if not any(item.get("name", "").lower() == "twitter:card" for item in metadonnees):
            erreurs.append(f"{etiquette} twitter:card absente")

        h1s = re.findall(r"<h1\b[^>]*>(.*?)</h1\s*>", source, re.I | re.S)
        if len(h1s) != 1:
            erreurs.append(f"{etiquette} contient {len(h1s)} balise(s) h1")
        elif "bonneprotection" in texte_sans_balises(h1s[0]).lower():
            erreurs.append(f"{etiquette} H1 concatène « bonne » et « protection »")

        blocs = re.findall(
            r"<script\b(?=[^>]*\btype\s*=\s*['\"]application/ld\+json['\"])[^>]*>(.*?)</script\s*>",
            source, re.I | re.S,
        )
        if len(blocs) != 1:
            erreurs.append(f"{etiquette} contient {len(blocs)} bloc(s) JSON-LD")
        types = []
        noeuds_json = []
        for bloc in blocs:
            try:
                donnees = json.loads(bloc)
            except json.JSONDecodeError as erreur:
                erreurs.append(f"{etiquette} JSON-LD invalide : {erreur}")
                continue
            noeuds = donnees.get("@graph", [donnees]) if isinstance(donnees, dict) else donnees
            if not isinstance(noeuds, list):
                erreurs.append(f"{etiquette} graphe JSON-LD mal formé")
                continue
            noeuds_json.extend(noeuds)
            types.extend(
                type_schema
                for noeud in noeuds if isinstance(noeud, dict)
                for type_schema in ([noeud.get("@type")] if isinstance(noeud.get("@type"), str)
                                    else noeud.get("@type", []))
            )
        if chemin_url != "/" and "BreadcrumbList" not in types:
            erreurs.append(f"{etiquette} BreadcrumbList absent")
        if chemin_url != "/" and "seo-breadcrumb" not in source:
            erreurs.append(f"{etiquette} fil d’Ariane visible absent")
        if chemin_url == "/" and not {"Organization", "WebSite"}.issubset(set(types)):
            erreurs.append(f"{etiquette} Organization/WebSite absent")
        if chemin_url in pages_comparatives:
            listes = [
                noeud for noeud in noeuds_json
                if isinstance(noeud, dict) and noeud.get("@type") == "ItemList"
            ]
            if len(listes) != 1:
                erreurs.append(f"{etiquette} ItemList de comparatif absent ou dupliqué")
            elif len(listes[0].get("itemListElement", [])) != pages_comparatives[chemin_url]:
                erreurs.append(f"{etiquette} ItemList ne couvre pas toutes les fiches visibles")
        if chemin_url == "/actualites/":
            listes = [
                noeud for noeud in noeuds_json
                if isinstance(noeud, dict) and noeud.get("@type") == "ItemList"
            ]
            cartes = re.findall(
                r"<a\b(?=[^>]*\bclass\s*=\s*['\"][^'\"]*\bnh-item\b[^'\"]*['\"])",
                source, re.I | re.S,
            )
            if len(listes) != 1 or len(listes[0].get("itemListElement", [])) != len(cartes):
                erreurs.append(f"{etiquette} ItemList d’actualités différent des cartes visibles")
        if chemin_url == "/lexique/":
            ensembles = [
                noeud for noeud in noeuds_json
                if isinstance(noeud, dict) and noeud.get("@type") == "DefinedTermSet"
            ]
            if len(ensembles) != 1 or len(ensembles[0].get("hasDefinedTerm", [])) != len(
                re.findall(r"<dt\b", source, re.I)
            ):
                erreurs.append(f"{etiquette} termes JSON-LD différents du lexique visible")
        if chemin_url.startswith("/offres/") and len(chemin_url.strip("/").split("/")) >= 3:
            if "Product" not in types:
                erreurs.append(f"{etiquette} Product absent")
        if chemin_url.startswith("/outils/") and chemin_url.count("/") == 3:
            if "WebApplication" not in types:
                erreurs.append(f"{etiquette} WebApplication absente")
        if chemin_url == "/contact/" and "ContactPage" not in types:
            erreurs.append(f"{etiquette} ContactPage absent")
        if chemin_url == "/a-propos/" and "AboutPage" not in types:
            erreurs.append(f"{etiquette} AboutPage absent")
        for noeud in noeuds_json:
            if isinstance(noeud, dict) and noeud.get("@type") == "Article":
                if noeud.get("datePublished") != noeud.get("dateModified"):
                    erreurs.append(f"{etiquette} dates Article divergentes ou non établies")
                if not noeud.get("author") or not noeud.get("publisher"):
                    erreurs.append(f"{etiquette} auteur ou éditeur Article absent")
                if 'href="/a-propos/">La Rédaction CyberBalise</a>' not in source:
                    erreurs.append(f"{etiquette} signature Article cliquable absente")
        if chemin_url.startswith("/offres/") and (
            'href="/a-propos/">La Rédaction CyberBalise</a>' not in source
        ):
            erreurs.append(f"{etiquette} signature de fiche/comparatif cliquable absente")

        for image in re.findall(r"<img\b[^>]*>", source, re.I | re.S):
            attrs = attributs(image)
            if attrs.get("id") in {"sd-prev", "sd-prev-busy"} and "src" not in attrs:
                apercus_dynamiques += 1
                continue
            if "logo" in attrs.get("class", "").lower() or "social-" in attrs.get("src", "").lower():
                continue
            if "width" not in attrs or "height" not in attrs:
                avertissements.append(f"{etiquette} image sans dimensions")
                break
    return pages, erreurs, avertissements, apercus_dynamiques


def main():
    racine = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
    if not racine.is_dir():
        print(f"Dossier HTML absent : {racine}", file=sys.stderr)
        return 1
    pages, erreurs, avertissements, apercus_dynamiques = verifier(racine)
    print(f"{len(pages)} pages analysées — {len(erreurs)} erreurs, {len(avertissements)} avertissements")
    if apercus_dynamiques:
        print(f"{apercus_dynamiques} aperçu(s) d’image fourni(s) par l’utilisateur, sans dimensions statiques (ignorés).")
    for erreur in erreurs[:80]:
        print("ERREUR  " + erreur)
    for avertissement in avertissements[:40]:
        print("AVERT.  " + avertissement)
    return 1 if erreurs else 0


if __name__ == "__main__":
    raise SystemExit(main())
