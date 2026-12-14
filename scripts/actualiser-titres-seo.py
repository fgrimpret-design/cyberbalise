#!/usr/bin/env python3
"""Actualise les titres publics à partir du sitemap, sans modifier les liens."""
import argparse
import html
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import unquote, urlsplit


RACINE = Path(__file__).resolve().parent.parent
BASE = "https://cyberbalise.fr"
TITRES = {
    "/": "CyberBalise : guides, comparatifs et fiches réflexes cyber",
    "/particuliers/": "Guides cybersécurité pour particuliers : fiches réflexes",
    "/pro/": "Cybersécurité en entreprise : guides pour TPE et PME",
    "/lexique/": "Lexique cybersécurité : les termes expliqués simplement",
    "/outils/": "Outils cyber gratuits : quiz, checklist, détecteur d'arnaque",
    "/actualites/": "Actualités cybersécurité et vie privée : nos décryptages",
    "/offres/": "Comparatif cybersécurité 2026 : VPN, antivirus, sauvegardes",
    "/offres/sauvegardes-cloud/": "Comparatif sauvegardes cloud 2026 : prix et limites",
    "/offres/vpn/nordvpn/": "Avis NordVPN 2026 : prix, fonctionnalités et limites",
    "/offres/vpn/surfshark/": "Avis Surfshark 2026 : prix, vitesses et limites",
    "/offres/vpn/proton-vpn/": "Avis Proton VPN 2026 : gratuit, prix et limites",
    "/offres/vpn/purevpn/": "Avis PureVPN 2026 : prix, vitesses et limites",
    "/offres/vpn/fastestvpn/": "Avis FastestVPN 2026 : prix, vitesses et limites",
    "/offres/vpn/turbo-vpn/": "Avis Turbo VPN 2026 : gratuit, prix et limites",
    "/offres/vpn/hide-me-vpn/": "Avis hide.me VPN 2026 : gratuit, prix et limites",
    "/offres/antivirus/bitdefender/": "Avis Bitdefender 2026 : prix, protections et limites",
    "/offres/antivirus/malwarebytes/": "Avis Malwarebytes 2026 : prix, protections et limites",
    "/offres/antivirus/intego/": "Avis Intego 2026 : prix, protections et limites sur Mac",
    "/offres/antivirus/surfshark-antivirus/": "Avis Surfshark Antivirus 2026 : prix et limites",
    "/offres/antivirus/panda-dome/": "Avis Panda Dome 2026 : prix, couverture et limites",
    "/offres/gestionnaires-mots-de-passe/keepassxc/": "KeePassXC : avis sur le gestionnaire libre, limites incluses",
    "/offres/gestionnaires-mots-de-passe/keeper/": "Avis Keeper 2026 : prix, sécurité et ce qu'on regrette",
    "/offres/gestionnaires-mots-de-passe/nordpass/": "Avis NordPass 2026 : prix, sécurité et limites",
    "/offres/gestionnaires-mots-de-passe/proton-pass/": "Avis Proton Pass 2026 : prix, sécurité et limites",
    "/offres/gestionnaires-mots-de-passe/lastpass/": "Avis LastPass 2026 : prix, sécurité et limites",
    "/offres/sauvegardes-cloud/backblaze/": "Avis Backblaze 2026 : prix, restauration et limites",
    "/offres/sauvegardes-cloud/google-one/": "Google One : avis, prix et limites de l'offre stockage",
    "/offres/sauvegardes-cloud/idrive/": "Avis iDrive 2026 : prix, sauvegarde et limites",
    "/offres/sauvegardes-cloud/microsoft-onedrive/": "Avis OneDrive 2026 : prix, stockage et limites",
    "/offres/sauvegardes-cloud/pcloud/": "Avis pCloud 2026 : prix, stockage et limites",
    "/offres/sauvegardes-cloud/proton-drive/": "Avis Proton Drive 2026 : prix, stockage et limites",
    "/offres/vpn/adguard-vpn/": "Avis AdGuard VPN 2026 : prix, vitesses et limites",
    "/particuliers/wifi-public-risques-protection/": "Wi-Fi public : 5 risques et comment s’en protéger",
    "/particuliers/objets-connectes-8-reglages/": "Objets connectés : 8 réglages pour les sécuriser",
    "/particuliers/fausse-page-de-connexion-phishing/": "Fausse page de connexion : la repérer en 3 gestes",
    "/particuliers/enfant-internet-reglages-par-age/": "Enfant sur Internet : protections adaptées de 3 à 18 ans",
    "/particuliers/arnaques-cryptomonnaies-5-schemas/": "Arnaques aux cryptos : 5 schémas à reconnaître",
    "/pro/incident-cyber-tpe-kit-de-crise/": "Incident cyber en TPE : le kit de crise du dirigeant",
    "/actualites/hackers-nord-coreens-cryptomonnaies/": "Pirates nord-coréens : pourquoi sont-ils si redoutés ?",
    "/actualites/oiseaux-capteurs-surveillance/": "Pigeons et oiseaux marins : des capteurs volants",
    "/actualites/ingerence-russe-presidentielle-2027/": "La Russie influence-t-elle la politique française ?",
    "/actualites/commission-europeenne-meta-publicites-arnaques-dsa/": "Publicités arnaques : Bruxelles accuse Meta",
    "/actualites/faux-aumonier-ia-lyon-confidences/": "Faux aumônier de Lyon : les confidences recueillies par IA",
    "/actualites/java4shell-faille-java-correctifs/": "Java4Shell : la faille Java qui impose des mises à jour",
    "/actualites/nordpass-top-200-mots-de-passe-2026/": "Mots de passe : « 123456 » toujours numéro un en 2026",
    "/actualites/arcticrat-malware-android-ia-sms-bancaires/": "ArcticRAT : le malware Android qui confie vos SMS à une IA",
    "/actualites/frigos-pirates-europe-cyberattaque/": "Frigos européens : les hackers prorusses à l’assaut",
    "/actualites/pirater-telephone-particulier/": "Pirater le téléphone d’un particulier : quels risques ?",
    "/actualites/cortege-application-manifestations-etudiantes/": "Cortège : une application pour protéger son fils",
    "/actualites/espionnage-telephones-services-renseignement/": "Comment les services de renseignement écoutent un téléphone",
    "/actualites/chimeraz-donnees-partis-politiques/": "Chimeraz : des données de partis politiques revendiquées",
    "/actualites/hisense-whitearmor-rancongiciel/": "Hisense et rançongiciel : les annonces de WhiteArmor",
    "/actualites/kushner-iphone-espionnage/": "Le téléphone de Jared Kushner espionné ? Les faits",
    "/offres/antivirus/": "Comparatif antivirus : 5 offres dès 15,98 € la 1re année",
    "/offres/gestionnaires-mots-de-passe/": "Gestionnaires de mots de passe : comparatif des offres",
    "/guides/": "Guides de cybersécurité et fiches pratiques — CyberBalise",
    "/a-propos/": "À propos de CyberBalise : mission et méthode",
    "/contact/": "Contacter CyberBalise : une question ou un signalement",
    "/pro/fondamentaux/mfa-generalise/": "MFA généralisé en entreprise : protéger les accès",
    "/pro/metiers/e-commercants/": "Cybersécurité pour e-commerçants : guide pratique",
    "/pro/metiers/": "Cybersécurité par métier : conseils pour TPE et PME",
    "/transparence-affiliation/": "Transparence et affiliation : notre modèle économique",
}


def raccourcir(titre):
    titre = re.sub(r"\s+[—-]\s+(?:Dossier spécial\s+[—-]\s+|Dossier\s+)?CyberBalise$", "", titre, flags=re.I)
    if len(titre) <= 60:
        return titre
    raise ValueError(f"Titre à raccourcir manuellement : {titre}")


def pages_du_sitemap():
    sitemap = ET.parse(RACINE / "sitemap.xml")
    for element in sitemap.findall("{http://www.sitemaps.org/schemas/sitemap/0.9}url/{http://www.sitemaps.org/schemas/sitemap/0.9}loc"):
        url = urlsplit(element.text or "")
        if f"{url.scheme}://{url.netloc}" != BASE or not url.path.endswith("/"):
            raise ValueError(f"URL du sitemap inattendue : {element.text}")
        chemin = (RACINE / unquote(url.path).lstrip("/") / "index.html").resolve()
        if not chemin.is_relative_to(RACINE) or not chemin.is_file():
            raise ValueError(f"Page absente ou hors dépôt : {url.path}")
        yield url.path, chemin


def main():
    analyseur = argparse.ArgumentParser(description=__doc__)
    analyseur.add_argument("--appliquer", action="store_true", help="Enregistrer les modifications proposées.")
    args = analyseur.parse_args()
    pages = list(pages_du_sitemap())
    absentes = TITRES.keys() - {url for url, _ in pages}
    if absentes:
        raise ValueError(f"Pages demandées absentes du sitemap : {sorted(absentes)}")
    modifications = []
    for url, chemin in pages:
        with chemin.open(encoding="utf-8", newline="") as fichier:
            contenu = fichier.read()
        correspondance = re.search(r"(<title>)(.*?)(</title>)", contenu, re.I | re.S)
        if not correspondance:
            raise ValueError(f"Titre absent : {url}")
        ancien = html.unescape(correspondance.group(2).strip())
        nouveau = TITRES[url] if url in TITRES else raccourcir(ancien) if len(ancien) > 60 else ancien
        if len(nouveau) > 60:
            raise ValueError(f"Titre trop long : {url}")
        if nouveau == ancien:
            continue
        resultat = contenu[:correspondance.start(2)] + html.escape(nouveau, quote=False) + contenu[correspondance.end(2):]
        modifications.append((url, chemin, ancien, nouveau, resultat))
    for url, chemin, ancien, nouveau, resultat in modifications:
        print(f"{url} : {ancien} -> {nouveau}")
        if args.appliquer:
            with chemin.open("w", encoding="utf-8", newline="") as fichier:
                fichier.write(resultat)
    print(f"{len(modifications)} titre(s) {'modifiés' if args.appliquer else 'à modifier'}.")


if __name__ == "__main__":
    main()
