#!/usr/bin/env python3
"""Réduit les vignettes de l’accueil sans supprimer de liens ni de texte."""
import argparse
import html
import re
from html.parser import HTMLParser
from pathlib import Path


RACINE = Path(__file__).resolve().parent.parent
ACCUEIL = RACINE / "index.html"
ELEMENTS_SANS_CONTENU = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}


class AnalyseurAccueil(HTMLParser):
    def __init__(self, source):
        super().__init__(convert_charrefs=False)
        self.source = source
        self.debuts_lignes = [0]
        self.debuts_lignes.extend(
            correspondance.end()
            for correspondance in re.finditer("\n", source)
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
            self.images.append({
                "frame": cadre,
                "ancestors": list(self.pile),
            })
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
                cadre = self.pile[index]
                cadre["end"] = self.source.find(">", self.position()) + 1
                self.pile = self.pile[:index]
                return


def element_avec_classe(cadres, etiquette, classe):
    for cadre in reversed(cadres):
        classes = cadre["attrs"].get("class", "").split()
        if cadre["tag"] == etiquette and classe in classes:
            return cadre
    return None


def proposer_modifications(source):
    analyseur = AnalyseurAccueil(source)
    analyseur.feed(source)
    modifications = []
    compte = {"offres": 0, "actualites": 0, "fiches": 0}
    cartes_vues = set()
    for image in analyseur.images:
        cadre = image["frame"]
        ancetres = image["ancestors"]
        classes = cadre["attrs"].get("class", "").split()
        sections = [
            section["attrs"].get("class", "").split()
            for section in ancetres if section["tag"] == "section"
        ]
        offre = element_avec_classe(ancetres, "a", "best-seller-card")
        if offre and "seller-card-brand-logo" in classes:
            if compte["offres"] < 6:
                compte["offres"] += 1
                continue
            compte["offres"] += 1
            if not cadre["attrs"].get("alt", "").strip():
                continue
            remplacement = (
                '<span class="seller-card-brand-name">'
                + html.escape(cadre["attrs"]["alt"].strip())
                + "</span>"
            )
            modifications.append((cadre["start"], cadre["open_end"], remplacement))
            continue

        ancre = element_avec_classe(ancetres, "a", "acard")
        dans_fiches = any("fiches-section" in section for section in sections)
        dans_actualites = any("news-section" in section for section in sections)
        if ancre and (dans_fiches or dans_actualites):
            cle = ("fiches" if dans_fiches else "actualites", id(ancre))
            if cle not in cartes_vues:
                cartes_vues.add(cle)
                compte[cle[0]] += 1
            if compte[cle[0]] <= 4:
                continue
        elif not any(
            {"home-categories-section", "comparisons-section", "guides-section"} & set(section)
            for section in sections
        ):
            continue

        image_pere = next((cadre_parent for cadre_parent in reversed(ancetres) if cadre_parent["tag"] == "picture"), None)
        if image_pere:
            if image_pere["end"] is None:
                raise ValueError("Balise picture non fermée dans l’accueil.")
            modifications.append((image_pere["start"], image_pere["end"], ""))
        else:
            modifications.append((cadre["start"], cadre["open_end"], ""))

    resultat = source
    for debut, fin, remplacement in sorted(modifications, key=lambda modification: (modification[0], modification[1]), reverse=True):
        resultat = resultat[:debut] + remplacement + resultat[fin:]

    ancres_avant = re.findall(r"<a\b[^>]*\bhref\s*=\s*(['\"])(.*?)\1", source, re.I | re.S)
    ancres_apres = re.findall(r"<a\b[^>]*\bhref\s*=\s*(['\"])(.*?)\1", resultat, re.I | re.S)
    if ancres_avant != ancres_apres:
        raise ValueError("L’allègement modifierait des liens de l’accueil.")
    if len(re.findall(r"<img\b", resultat, re.I)) > 30:
        raise ValueError("Le nombre d’images resterait supérieur à 30.")
    return resultat, len(analyseur.images), len(re.findall(r"<img\b", resultat, re.I))


def main():
    analyseur = argparse.ArgumentParser(description=__doc__)
    analyseur.add_argument("--appliquer", action="store_true", help="Enregistrer la page d’accueil allégée.")
    args = analyseur.parse_args()
    source = ACCUEIL.read_text(encoding="utf-8")
    resultat, avant, apres = proposer_modifications(source)
    print(f"Vignettes : {avant} -> {apres} images; liens existants conservés.")
    if args.appliquer:
        with ACCUEIL.open("w", encoding="utf-8", newline="") as cible:
            cible.write(resultat)
        print("Accueil allégé.")


if __name__ == "__main__":
    main()
