#!/usr/bin/env python3
"""Ajoute les metadonnees sociales et les fils d'Ariane aux pages du sitemap."""
import argparse
import html
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import unquote, urlsplit


RACINE = Path(__file__).resolve().parent.parent
BASE = "https://cyberbalise.fr"
ESPACE_SITEMAP = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
ESPACE_SCHEMA = "https://schema.org"
AUTEUR = "La Rédaction CyberBalise"
IMAGE_DEFAUT = BASE + "/assets/img/og-default-cyberbalise.jpg"
CSS_FIL = "/assets/seo-breadcrumb.css"


def texte_balise(source, nom):
    resultat = re.search(
        rf"<{nom}\b[^>]*>(.*?)</{nom}\s*>", source, re.I | re.S
    )
    if not resultat:
        return ""
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]*>", " ", resultat.group(1)))).strip()


def meta(source, cle, attribut="name"):
    motif = (
        rf"<meta\b(?=[^>]*\b{attribut}\s*=\s*['\"]{re.escape(cle)}['\"])[^>]*"
        rf"\bcontent\s*=\s*['\"]([^'\"]*)['\"][^>]*>"
    )
    resultat = re.search(motif, source, re.I | re.S)
    if resultat:
        return html.unescape(resultat.group(1))
    motif_inverse = (
        rf"<meta\b(?=[^>]*\b{attribut}\s*=\s*['\"]{re.escape(cle)}['\"])[^>]*"
        rf"\bcontent\s*=\s*['\"]([^'\"]*)['\"][^>]*>"
    )
    return html.unescape(resultat.group(1)) if (resultat := re.search(motif_inverse, source, re.I | re.S)) else ""


def url_image_page(source):
    og_image = meta(source, "og:image", "property")
    if og_image and not og_image.lower().split("?", 1)[0].endswith(".svg"):
        return og_image if og_image.startswith("https://") else BASE + og_image

    for balise in re.findall(r"<img\b[^>]*>", source, re.I | re.S):
        source_image = re.search(r"\bsrc\s*=\s*['\"]([^'\"]+)['\"]", balise, re.I)
        if not source_image:
            continue
        chemin = html.unescape(source_image.group(1)).split("?", 1)[0]
        if not chemin.lower().endswith((".jpg", ".jpeg", ".png", ".webp")):
            continue
        if any(mot in chemin.lower() for mot in ("logo", "social-", "icone", "icon-")):
            continue
        if chemin.startswith("/"):
            fichier = RACINE / unquote(chemin.lstrip("/"))
            if fichier.is_file():
                return BASE + chemin
    return IMAGE_DEFAUT


def chemins_sitemap():
    racine_xml = ET.parse(RACINE / "sitemap.xml")
    pages = {}
    for loc in racine_xml.findall(f".//{ESPACE_SITEMAP}loc"):
        adresse = loc.text or ""
        url = urlsplit(adresse)
        if f"{url.scheme}://{url.netloc}" != BASE or not url.path.endswith("/"):
            raise ValueError(f"URL du sitemap inattendue : {adresse}")
        chemin = (RACINE / unquote(url.path).lstrip("/") / "index.html").resolve()
        if url.path == "/":
            chemin = RACINE / "index.html"
        if not chemin.is_relative_to(RACINE) or not chemin.is_file():
            raise ValueError(f"Page absente ou hors dépôt : {url.path}")
        pages[url.path] = chemin
    return pages


def donnees_fil(url_page, pages):
    segments = [partie for partie in url_page.strip("/").split("/") if partie]
    chemin_actuel = ""
    elements = [{"nom": "Accueil", "url": BASE + "/"}]
    for segment in segments[:-1]:
        chemin_actuel += segment + "/"
        url_parent = "/" + chemin_actuel
        fichier_parent = pages.get(url_parent)
        if not fichier_parent:
            continue
        titre_parent = texte_balise(fichier_parent.read_text(encoding="utf-8"), "h1")
        if titre_parent:
            elements.append({"nom": titre_parent, "url": BASE + url_parent})
    fichier = pages[url_page]
    titre = texte_balise(fichier.read_text(encoding="utf-8"), "h1")
    if not titre:
        titre = texte_balise(fichier.read_text(encoding="utf-8"), "title")
    if not titre:
        raise ValueError(f"Titre H1 absent : {url_page}")
    elements.append({"nom": titre})
    return elements


def noeud_fil(elements):
    parties = []
    for position, element in enumerate(elements, 1):
        entree = {"@type": "ListItem", "position": position, "name": element["nom"]}
        if "url" in element:
            entree["item"] = element["url"]
        parties.append(entree)
    return {"@type": "BreadcrumbList", "itemListElement": parties}


def assembler_jsonld(source, url_page, elements):
    blocs = list(re.finditer(
        r"<script\b(?=[^>]*type\s*=\s*['\"]application/ld\+json['\"])[^>]*>(.*?)</script\s*>",
        source, re.I | re.S
    ))
    noeuds = []
    for bloc in blocs:
        try:
            donnees = json.loads(bloc.group(1))
        except json.JSONDecodeError as erreur:
            raise ValueError(f"JSON-LD invalide sur {url_page}: {erreur}") from erreur
        if isinstance(donnees, list):
            noeuds.extend(donnees)
        elif isinstance(donnees, dict) and isinstance(donnees.get("@graph"), list):
            noeuds.extend(donnees["@graph"])
        elif isinstance(donnees, dict):
            noeud = {cle: valeur for cle, valeur in donnees.items() if cle != "@context"}
            noeuds.append(noeud)
        else:
            raise ValueError(f"Structure JSON-LD inattendue sur {url_page}")

    for noeud in noeuds:
        if not isinstance(noeud, dict):
            continue
        types = noeud.get("@type", [])
        if isinstance(types, str):
            types = [types]
        if "Article" in types:
            noeud["author"] = {
                "@type": "Organization",
                "name": AUTEUR,
                "url": BASE + "/a-propos/",
            }
            noeud["publisher"] = {"@id": BASE + "/#organization"}
            if noeud.get("datePublished") and not noeud.get("dateModified"):
                noeud["dateModified"] = noeud["datePublished"]

    noms_types = {
        type_schema
        for noeud in noeuds if isinstance(noeud, dict)
        for type_schema in ([noeud.get("@type")] if isinstance(noeud.get("@type"), str)
                            else noeud.get("@type", []))
    }
    if url_page == "/":
        if "Organization" not in noms_types:
            noeuds.append({
                "@type": "Organization",
                "@id": BASE + "/#organization",
                "name": "CyberBalise",
                "url": BASE + "/",
                "logo": {
                    "@type": "ImageObject",
                    "url": BASE + "/assets/img/logo-cyberbalise-header.png",
                    "width": 760,
                    "height": 125,
                },
                "description": "Guides, comparatifs et fiches réflexes en cybersécurité pour les particuliers et les professionnels.",
            })
        if "WebSite" not in noms_types:
            noeuds.append({
                "@type": "WebSite",
                "@id": BASE + "/#website",
                "url": BASE + "/",
                "name": "CyberBalise",
                "inLanguage": "fr-FR",
                "publisher": {"@id": BASE + "/#organization"},
            })
    else:
        if "BreadcrumbList" not in noms_types:
            noeuds.append(noeud_fil(elements))
        if "WebPage" not in noms_types:
            noeuds.append({
                "@type": "WebPage",
                "@id": BASE + url_page + "#webpage",
                "url": BASE + url_page,
                "name": elements[-1]["nom"],
                "inLanguage": "fr-FR",
            })

    bloc_final = (
        '<script type="application/ld+json">'
        + json.dumps({"@context": ESPACE_SCHEMA, "@graph": noeuds},
                     ensure_ascii=False, separators=(",", ":"))
        + "</script>"
    )
    resultat = source
    for bloc in reversed(blocs):
        debut, fin = bloc.start(), bloc.end()
        if debut and resultat[debut - 1] == "\n":
            debut -= 1
        if fin < len(resultat) and resultat[fin] == "\n":
            fin += 1
        resultat = resultat[:debut] + resultat[fin:]
    fin_tete = re.search(r"</head\s*>", resultat, re.I)
    if not fin_tete:
        raise ValueError(f"Balise head absente : {url_page}")
    return resultat[:fin_tete.start()] + "\n" + bloc_final + "\n" + resultat[fin_tete.start():]


def actualiser_page(url_page, fichier, pages):
    source = fichier.read_text(encoding="utf-8")
    titre_og = texte_balise(source, "title") or meta(source, "og:title", "property")
    description_og = meta(source, "og:description", "property") or meta(source, "description")
    image = url_image_page(source)

    for cle, valeur, attribut in (
        ("og:title", titre_og, "property"),
        ("og:description", description_og, "property"),
        ("og:url", BASE + url_page, "property"),
        ("og:type", "article" if meta(source, "article:published_time", "property") else "website", "property"),
        ("og:site_name", "CyberBalise", "property"),
        ("og:locale", "fr_FR", "property"),
        ("og:image", image, "property"),
        ("twitter:card", "summary_large_image", "name"),
        ("twitter:title", titre_og, "name"),
        ("twitter:description", description_og, "name"),
        ("twitter:image", image, "name"),
    ):
        valeur_html = html.escape(valeur, quote=True)
        motif = (
            rf"<meta\b(?=[^>]*\b{attribut}\s*=\s*['\"]{re.escape(cle)}['\"])[^>]*>"
        )
        balise = f'<meta {attribut}="{cle}" content="{valeur_html}">'
        if re.search(motif, source, re.I):
            source = re.sub(motif, balise, source, count=1, flags=re.I)
        else:
            emplacement = re.search(r"<link\b[^>]*rel\s*=\s*['\"]canonical['\"][^>]*>", source, re.I)
            if not emplacement:
                raise ValueError(f"Canonical absente : {url_page}")
            source = source[:emplacement.end()] + "\n" + balise + source[emplacement.end():]

    if url_page.startswith(("/actualites/", "/particuliers/", "/pro/", "/offres/")):
        if not re.search(r"<meta\b[^>]*\bname\s*=\s*['\"]author['\"]", source, re.I):
            source = re.sub(
                r"</head\s*>",
                f'<meta name="author" content="{AUTEUR}">\n</head>',
                source, count=1, flags=re.I,
            )

    if CSS_FIL not in source:
        source = re.sub(
            r"</head\s*>",
            f'<link rel="stylesheet" href="{CSS_FIL}">\n</head>',
            source, count=1, flags=re.I,
        )

    if url_page != "/":
        elements = donnees_fil(url_page, pages)
        etiquettes = "".join(
            f'<li><a href="{html.escape(element["url"], quote=True)}">{html.escape(element["nom"])}</a></li>'
            if "url" in element else
            f'<li aria-current="page">{html.escape(element["nom"])}</li>'
            for element in elements
        )
        fil = f'<nav class="seo-breadcrumb" aria-label="Fil d’Ariane"><ol>{etiquettes}</ol></nav>'
        existant = re.search(r'<nav\b[^>]*class\s*=\s*["\'][^"\']*\bseo-breadcrumb\b[^"\']*["\'][^>]*>.*?</nav\s*>', source, re.I | re.S)
        if existant:
            source = source[:existant.start()] + fil + source[existant.end():]
        else:
            ancien_fil = re.search(r'<div\b[^>]*class\s*=\s*["\'][^"\']*\bcrumbs\b[^"\']*["\'][^>]*>.*?</div\s*>', source, re.I | re.S)
            if ancien_fil:
                source = source[:ancien_fil.start()] + fil + source[ancien_fil.end():]
            else:
                ouverture_main = re.search(r"<main\b[^>]*>", source, re.I)
                if not ouverture_main:
                    raise ValueError(f"Balise main absente : {url_page}")
                source = source[:ouverture_main.end()] + "\n" + fil + source[ouverture_main.end():]

    source = assembler_jsonld(source, url_page, donnees_fil(url_page, pages) if url_page != "/" else [])
    return source


def main():
    analyseur = argparse.ArgumentParser(description=__doc__)
    analyseur.add_argument("--appliquer", action="store_true", help="Enregistrer les changements.")
    args = analyseur.parse_args()
    pages = chemins_sitemap()
    changements = []
    for url_page, fichier in pages.items():
        contenu = actualiser_page(url_page, fichier, pages)
        original = fichier.read_text(encoding="utf-8")
        if contenu != original:
            changements.append((url_page, fichier, contenu))
    for url_page, fichier, contenu in changements:
        print(url_page)
        if args.appliquer:
            with fichier.open("w", encoding="utf-8", newline="") as cible:
                cible.write(contenu)
    print(f"{len(changements)} page(s) {'mise(s) à jour' if args.appliquer else 'à mettre à jour'} sur {len(pages)}.")


if __name__ == "__main__":
    main()
