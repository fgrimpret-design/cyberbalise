# Reconnaissance SEO — 14 décembre 2026

## 1. Origine des pages

Le site public est constitué de fichiers HTML statiques présents dans le dépôt. Le back-office peut créer une page depuis un modèle, puis l'enregistrer comme fichier HTML ; les pages existantes ne sont pas régénérées globalement depuis ce modèle. Voir `backoffice/inc/pages.php`, fonctions `write_page` et `new_page_source`.

## 2. Métadonnées

Les titres, descriptions, URL canoniques et balises Open Graph sont présents dans le `<head>` de chaque page, par exemple `index.html` et `actualites/hackers-nord-coreens-cryptomonnaies/index.html`. Le modèle de nouvelles pages définit ses propres métadonnées dans `backoffice/templates/page-modele.html`. Le back-office modifie certains champs avec `set_head_meta` dans `backoffice/inc/pages.php`.

## 3. Modèles et familles de pages

Un modèle générique de création est identifié : `backoffice/templates/page-modele.html`. Il ne constitue pas un layout partagé qui mettrait automatiquement à jour toutes les pages. Les fichiers existants présentent plusieurs familles de présentation : accueil (`index.html`), rubriques (`actualites/index.html`, `particuliers/index.html`, `pro/index.html`), actualités (`actualites/*/index.html`), guides (`particuliers/`, `pro/`), comparatifs et offres (`offres/`), lexique (`lexique/`), outils (`outils/`) et pages légales ou utilitaires. Le nombre exact de variantes HTML indépendantes n'a pas été établi.

## 4. Images

Le dépôt contient 193 fichiers sous `assets/img/` : 138 JPEG, 14 PNG, 5 WebP, 35 SVG et une icône. Les références figurent dans les pages HTML et certaines images peuvent être externes. Le total inclut les images du dossier d'actualité en préparation.

## 5. Sitemap

`sitemap.xml` est présent à la racine. Le back-office peut le régénérer avec `build_sitemap` dans `backoffice/inc/pages.php` : le champ `lastmod` provient alors de la date de modification du fichier. Le workflow de déploiement examiné ne reconstruit pas ce sitemap.

## 6. Back-office

Le back-office PHP lit et écrit les fichiers HTML du site ; les brouillons sont placés sous `backoffice/data/brouillons/`. Le modèle générique alimente la création de pages. La base SQLite ou MySQL définie dans `backoffice/inc/db.php` sert notamment aux comptes, mesures et journaux : les pages éditoriales ne sont pas stockées dans une table de contenu.

## 7. Construction et sortie

Le site n'a pas de commande identifiée qui reconstruit l'ensemble du HTML : la racine du dépôt contient les pages servies. `package.json` définit des tests et un benchmark, pas de construction globale. Le workflow `.github/workflows/deploy-ionos.yml` minifie les scripts du détecteur dans son environnement de déploiement, puis synchronise la racine vers IONOS.

## Périmètre et points bloquants

- 163 fichiers HTML publics candidats ont été recensés hors back-office, tests et dépendances ; ce total comprend notamment la page 404 et le dossier d'actualité non commité. Il n'est pas directement comparable aux 160 URL de l'audit.
- Le dossier sur les pirates nord-coréens est en cours de rédaction et plusieurs fichiers partagés avec la future refonte sont déjà modifiés. Aucun fichier existant n'a été rétabli ni commité pendant cette reconnaissance.
- Le nom proposé dans la demande ne suffit pas à établir l'auteur réel de chaque contenu ni son parcours professionnel. Une confirmation est nécessaire avant d'ajouter des signatures et une page auteur.
- Les corrections transversales nécessitent un traitement des fichiers HTML existants ainsi qu'une adaptation du modèle et du back-office pour les futures pages. Une modification du seul modèle générique ne modifierait pas les pages existantes.
- La signature retenue est « La Rédaction CyberBalise » : elle désigne une équipe et doit être représentée par une organisation, sans inventer d'auteurs individuels.
- Mesure locale sur les 161 pages présentes dans le sitemap : 40 possèdent `og:image`, aucune ne possède `twitter:card`, 38 possèdent au moins un bloc JSON-LD et aucune ne contient de `BreadcrumbList`. On compte 41 titres de plus de 60 caractères, 84 descriptions de plus de 155 caractères et 248 images sans au moins une dimension. Ces chiffres diffèrent de l'audit fourni, dont le périmètre et les seuils ne sont pas identiques.
- Le comparatif VPN contient 23 liens dont l'attribut `rel` comprend le jeton `sponsored`. Leur valeur est `sponsored noopener` : une recherche de la chaîne exacte `rel="sponsored"` ne les dénombre pas.
- Certains titres prescrits ne satisfont pas simultanément toutes les consignes : le titre NordVPN évoque des « vitesses réelles », sans mesure repérée dans la fiche. Les promesses non établies ne doivent pas être ajoutées.
