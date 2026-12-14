# Rapport final — refonte SEO de CyberBalise

**Date du contrôle : 14 décembre 2026**
**Périmètre : 161 URL du sitemap local**
**Branche : `seo/audit-2026-12`**

## Résultats mesurés

| Lot | Indicateur | Avant (audit fourni) | Après (contrôle local) | Statut |
|---|---|---:|---:|---|
| P0 | Pages avec `og:image` | 39/160 | 161/161 | Terminé |
| P0 | Pages avec `twitter:card` | 0/160 | 161/161 | Terminé |
| P1 | Pages offres avec un titre de 60 caractères maximum | 0/29 | 29/29 | Terminé |
| P1 | Titres de plus de 60 caractères | 33 | 0 | Terminé |
| P1 | Descriptions de plus de 155 caractères | 23 | 0 | Terminé |
| P2 | Pages avec JSON-LD valide | 37/160 | 161/161 | Terminé |
| P2 | Pages avec fil d’Ariane visible et `BreadcrumbList` | 0/160 | 160/160 (hors accueil) | Terminé |
| P3 | Images de contenu sans dimensions statiques | 221 | 0 | Terminé, hors aperçus importés |
| P3 | Fichiers WebP sous `assets/img/` | 0 | 134, dont 120 variantes référencées | Terminé |
| P4 | Flux RSS | Absent | 19 actualités datées | Terminé |

L’audit initial portait sur 160 URL. Le sitemap local en contient 161 au contrôle final. La reconnaissance locale avait également mesuré des écarts différents de l’audit fourni : notamment 40 pages avec `og:image`, 38 avec JSON-LD, 83 descriptions trop longues et 249 images sans dimensions.

## Données structurées et édition

- Un bloc JSON-LD strictement analysable par page ; `BreadcrumbList` et fil visible sur les 160 pages hors accueil.
- Six `ItemList` : les cinq hubs de comparaison (4, 5, 5, 6 et 8 fiches) et la liste de 17 actualités visibles.
- 24 `Product`, dont 18 avec un `Offer` fondé sur une URL d’offre présente dans la fiche. Aucun prix n’est encodé : les tarifs relevés dans les pages ne sont pas tous assez récents pour les déclarer actuels.
- 24 `FAQPage`, 5 `WebApplication`, 1 `DefinedTermSet` contenant exactement les 55 termes visibles, ainsi que `AboutPage` et `ContactPage`.
- Les 38 pages `Article` ont une signature collective et un lien vers la page À propos. Faute de date de révision distincte attestée, `dateModified` reste égal à `datePublished`.
- Les 29 fiches et comparatifs ont également une signature collective cliquable. La page `/a-propos/` sert de présentation de la rédaction ; aucun parcours individuel n’a été inventé.
- Aucun `Review`, `aggregateRating` ni prix de produit n’a été ajouté sans preuve suffisante. Les notes Trustpilot présentes sont celles des éditeurs, pas des évaluations de CyberBalise.
- Aucun `sameAs` n’a été ajouté : les comptes sociaux trouvés sont dans l’en-tête, pas dans le pied de page demandé.

## Images et performances

- Accueil réduit de 79 à 22 images : six logos d’offres, quatre actualités et quatre fiches pratiques conservés ; liens et textes contrôlés comme inchangés.
- 640 blocs `<picture>` utilisent des variantes WebP ; les 120 fichiers WebP référencés existent. Le plus volumineux mesure 141,3 Ko.
- 181 images secondaires différées ; les 38 visuels principaux d’articles ont priorité haute. Le fond LCP de l’accueil est préchargé.
- Les dimensions des visuels de profil de la checklist sont définies à partir des fichiers réels (640 × 480). Les deux aperçus du détecteur d’arnaque (`sd-prev` et `sd-prev-busy`) affichent une image fournie par l’utilisateur : ses dimensions sont inconnues avant import et ne sont donc pas inventées.

## Flux, back-office et vérifications

- `feed.xml` est un RSS 2.0 produit à partir des dates, canoniques et descriptions des actualités ; 19 articles disposent des métadonnées nécessaires. Le lien RSS est présent dans le `<head>` et le pied de page ; le back-office régénère le flux avec le sitemap.
- `python scripts\seo_check.py .` : 161 pages, 0 erreur, 0 avertissement. Les deux aperçus d’images importées sont signalés séparément et exclus du contrôle des dimensions statiques.
- Les générateurs de titres, descriptions, schémas, signatures, dimensions, chargement d’images et allègement de l’accueil ont été relancés en mode aperçu : aucun changement supplémentaire requis. Le générateur WebP ne propose plus de recréer les variantes existantes.
- Vérification navigateur locale de l’accueil et de la fiche NordVPN à 390 et 1440 px : 22 images sur l’accueil, aucun débordement horizontal ; fil d’Ariane correct, signature cliquable et visuel WebP chargé sur la fiche.
- Les 23 liens sponsorisés de `/offres/vpn/` sont identiques à ceux du commit de base `66dda9e` (URL et attributs `rel`).
- Le HTML a été contrôlé localement ; les blocs JSON-LD ont été analysés comme JSON strict. Le validateur schema.org externe n’a pas été utilisé afin de ne pas transmettre le code du site à un service tiers.

## Points restant à traiter ou à confirmer

- Les relevés de prix des comparatifs sont anciens au 14 décembre 2026 : les pages VPN et sauvegardes citent notamment des relevés des 1er et 28 octobre ; le hub antivirus des relevés du 22 octobre au 9 novembre ; le hub mots de passe inclut des relevés d’octobre et un relevé du 16 novembre. Ces dates n’ont pas été remplacées ni présentées comme nouvelles sans vérification des sites officiels. Les prix affichés doivent être actualisés par la rédaction.
- Six pages produit n’ont pas de lien d’offre dédié dans leur contenu (`Bitdefender` et `LastPass` en ont un, les autres cas avec URL dédiée sont encodés) : KeePassXC, Backblaze, Google One, iDrive, Microsoft OneDrive et pCloud. Elles ont un nœud `Product`, mais pas d’`Offer` fabriqué à partir des liens d’affiliation génériques de l’en-tête.
- Les fiches produit et comparatifs n’ont pas toutes de date de publication au jour près ; seules les dates réelles déjà présentes sont conservées. Aucune date de publication ou de révision n’a été inventée.
- Le contrôle PHP du back-office n’a pas pu être exécuté : aucun interpréteur PHP n’est disponible dans l’environnement.
- Le site n’a pas été poussé ; aucune vérification de production n’a donc été faite. Aucun endpoint `/search/` n’a été créé, car cette URL et ce comportement ne faisaient pas partie des corrections explicitement réalisables sans ajouter une nouvelle page.
