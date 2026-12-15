<?php
declare(strict_types=1);
/*
 * Gestion des pages du site CyberBalise (site statique : un dossier = une page, ex. /particuliers/menaces/ -> particuliers/menaces/index.html).
 * Liste, lecture, écriture sûre, versions, corbeille, brouillons (hors ligne), mesure, menu centralisé, recherche, sitemap.
 */

const CB_MARK_START = '<!-- CB-CONTENU:DEBUT -->';
const CB_MARK_END   = '<!-- CB-CONTENU:FIN -->';
const CB_MENU_START = '<!-- CB-MENU:DEBUT -->';
const CB_MENU_END   = '<!-- CB-MENU:FIN -->';
const CB_MNAV_START = '<!-- CB-MNAV:DEBUT -->';
const CB_MNAV_END   = '<!-- CB-MNAV:FIN -->';
const CB_CONSTRUCTION = '<!-- CB-PAGE:EN-CONSTRUCTION -->';
const CB_SKIP_DIRS  = ['backoffice', 'assets', 'uploads', 'cdn-cgi', '.well-known'];

function tracking_tag(): string {
    return '<script defer src="' . e(BASE_URL . '/t.js') . '" data-cr-mesure' . (!empty(settings()['respect_dnt']) ? ' data-dnt="1"' : '') . '></script>';
}
function drafts_dir(): string { return DATA_DIR . '/brouillons'; }

/* ---------- Identifiants de page ---------- */
/** Une page = chemin relatif à la racine : « index.html », « a-propos/index.html », « 404.html »… */
function page_name_ok(string $f): bool {
    if ($f === '' || str_contains($f, '..') || str_contains($f, '\\') || str_contains($f, '//')) return false;
    if (!preg_match('~^(?:[a-z0-9][a-z0-9_\-]*/)*[a-zA-Z0-9][a-zA-Z0-9_\-]*\.html$~', $f)) return false;
    $first = explode('/', $f)[0];
    return !in_array($first, CB_SKIP_DIRS, true);
}
function is_draft(string $f): bool { return page_name_ok($f) && is_file(drafts_dir() . '/' . $f); }
function site_path(string $f): string {
    if (!page_name_ok($f)) throw new RuntimeException('Nom de page invalide.');
    return SITE_ROOT . '/' . $f;
}
function draft_path(string $f): string {
    if (!page_name_ok($f)) throw new RuntimeException('Nom de page invalide.');
    return drafts_dir() . '/' . $f;
}
/** Emplacement actuel de la page (brouillon hors ligne, ou en ligne). */
function page_path(string $f): string { return is_draft($f) ? draft_path($f) : site_path($f); }
function page_exists(string $f): bool { return page_name_ok($f) && (is_file(site_path($f)) || is_file(draft_path($f))); }
function page_url_path(string $f): string {
    if ($f === 'index.html') return '/';
    if (str_ends_with($f, '/index.html')) return '/' . substr($f, 0, -strlen('index.html'));
    return '/' . $f;
}
function page_from_url(string $u): ?string {
    $u = '/' . ltrim((string)parse_url($u, PHP_URL_PATH), '/');
    $f = $u === '/' ? 'index.html' : (str_ends_with($u, '/') ? ltrim($u, '/') . 'index.html' : ltrim($u, '/'));
    return page_name_ok($f) ? $f : null;
}

function scan_html(string $root): array {
    $out = [];
    if (!is_dir($root)) return $out;
    $it = new RecursiveIteratorIterator(new RecursiveCallbackFilterIterator(
        new RecursiveDirectoryIterator($root, FilesystemIterator::SKIP_DOTS),
        function ($cur, $key, $iter) use ($root) {
            if ($iter->hasChildren()) {
                $rel = ltrim(substr($cur->getPathname(), strlen($root)), '/');
                return !in_array(explode('/', $rel)[0], CB_SKIP_DIRS, true);
            }
            return str_ends_with($cur->getFilename(), '.html');
        }));
    foreach ($it as $file) {
        $rel = ltrim(str_replace('\\', '/', substr($file->getPathname(), strlen($root))), '/');
        if (page_name_ok($rel)) $out[] = $rel;
    }
    return $out;
}

function list_pages(): array {
    $out = [];
    $files = array_fill_keys(scan_html(SITE_ROOT), false) + array_fill_keys(scan_html(drafts_dir()), true);
    foreach ($files as $f => $draft) {
        $p = $draft ? draft_path($f) : site_path($f);
        $src = (string)@file_get_contents($p);
        $out[] = [
            'file' => $f,
            'title' => page_h1($src) ?: (page_title($src) ?: $f),
            'desc' => page_desc($src),
            'size' => filesize($p),
            'mtime' => filemtime($p),
            'draft' => $draft,
            'tracked' => str_contains($src, 'data-cr-mesure'),
            'visual' => split_content($src) !== null,
            'menu' => str_contains($src, CB_MENU_START),
            'protected' => in_array($f, cfg('protected_files', []), true),
            'depth' => substr_count($f, '/'),
        ];
    }
    usort($out, fn($a, $b) => $a['file'] === 'index.html' ? -1 : ($b['file'] === 'index.html' ? 1 : strcmp(page_url_path($a['file']), page_url_path($b['file']))));
    return $out;
}
/** Dossiers pouvant accueillir une nouvelle page (rubriques existantes). */
function parent_choices(): array {
    $c = ['' => 'Racine du site  /'];
    foreach (list_pages() as $p) {
        if ($p['draft'] || !str_ends_with($p['file'], '/index.html')) continue;
        $c[substr($p['file'], 0, -strlen('index.html'))] = page_url_path($p['file']) . '  ·  ' . $p['title'];
    }
    return $c;
}

/* ---------- Lecture / écriture des métadonnées ---------- */
function page_title(string $src): string {
    return preg_match('~<title>(.*?)</title>~is', $src, $m) ? trim(html_entity_decode(strip_tags($m[1]), ENT_QUOTES, 'UTF-8')) : '';
}
function page_desc(string $src): string {
    return preg_match('~<meta\s+name=["\']description["\']\s+content=["\'](.*?)["\']~is', $src, $m) ? html_entity_decode($m[1], ENT_QUOTES, 'UTF-8') : '';
}
function page_h1(string $src): string {
    return preg_match('~<div class="pagehead">.*?<h1>(.*?)</h1>~is', $src, $m) ? trim(html_entity_decode(strip_tags($m[1]), ENT_QUOTES, 'UTF-8')) : '';
}
function page_lead(string $src): string {
    return preg_match('~</h1><p class="lead">(.*?)</p>~is', $src, $m) ? trim(html_entity_decode(strip_tags($m[1]), ENT_QUOTES, 'UTF-8')) : '';
}
function rx_val(string $s): string { return str_replace(['\\', '$'], ['\\\\', '\$'], $s); }
function set_head_meta(string $src, string $title, string $desc): string {
    $t = htmlspecialchars($title, ENT_QUOTES, 'UTF-8');
    $d = htmlspecialchars($desc, ENT_QUOTES, 'UTF-8');
    if ($title !== '') {
        $src = preg_replace('~<title>.*?</title>~is', '<title>' . rx_val($t) . '</title>', $src, 1);
        $short = htmlspecialchars(preg_replace('~\s+—\s+' . preg_quote(cfg('site_name'), '~') . '$~u', '', $title), ENT_QUOTES, 'UTF-8');
        $src = preg_replace('~<meta property="og:title" content="[^"]*">~', '<meta property="og:title" content="' . rx_val($short) . '">', $src, 1);
        $src = preg_replace('~<meta name="twitter:title" content="[^"]*">~', '<meta name="twitter:title" content="' . rx_val($short) . '">', $src, 1);
    }
    $src = preg_replace('~<meta name="description" content="[^"]*">~', '<meta name="description" content="' . rx_val($d) . '">', $src, 1);
    $src = preg_replace('~<meta property="og:description" content="[^"]*">~', '<meta property="og:description" content="' . rx_val($d) . '">', $src, 1);
    $src = preg_replace('~<meta name="twitter:description" content="[^"]*">~', '<meta name="twitter:description" content="' . rx_val($d) . '">', $src, 1);
    return $src;
}
/** Titre affiché (H1), chapô et date « Mise à jour » de l'en-tête de page. */
function set_pagehead(string $src, string $h1, string $lead, bool $touchDate): string {
    if ($h1 !== '') $src = preg_replace('~(<div class="pagehead">.*?<h1>).*?(</h1>)~is', '${1}' . rx_val(e($h1)) . '${2}', $src, 1);
    if ($lead !== '') $src = preg_replace('~(</h1><p class="lead">).*?(</p>)~is', '${1}' . rx_val(e($lead)) . '${2}', $src, 1);
    if ($touchDate) $src = preg_replace('~(<span class="date">Mise à jour : )[^<]*(</span>)~u', '${1}' . rx_val(fr_month_year()) . '${2}', $src, 1);
    return $src;
}
function fr_month_year(?int $ts = null): string {
    $m = ['Janvier','Février','Mars','Avril','Mai','Juin','Juillet','Août','Septembre','Octobre','Novembre','Décembre'];
    $ts ??= time();
    return $m[(int)date('n', $ts) - 1] . ' ' . date('Y', $ts);
}

function remplacer_meta_page(string $src, string $cle, string $valeur, string $attribut = 'name'): string {
    $valeur = htmlspecialchars($valeur, ENT_QUOTES, 'UTF-8');
    $motif = '~<meta\b(?=[^>]*\b' . preg_quote($attribut, '~') . '\s*=\s*["\']' . preg_quote($cle, '~') . '["\'])[^\>]*>~is';
    $balise = '<meta ' . $attribut . '="' . htmlspecialchars($cle, ENT_QUOTES, 'UTF-8') . '" content="' . $valeur . '">';
    if (preg_match($motif, $src)) return preg_replace($motif, $balise, $src, 1);
    return preg_replace('~</head\s*>~is', $balise . "\n</head>", $src, 1);
}

function creer_webp_locale(string $cheminSource): ?string {
    if (!function_exists('imagecreatefromjpeg') || !function_exists('imagecreatefrompng') || !function_exists('imagewebp')) return null;
    $source = realpath($cheminSource);
    if ($source === false || !is_file($source)) return null;
    $extension = strtolower(pathinfo($source, PATHINFO_EXTENSION));
    if (!in_array($extension, ['jpg', 'jpeg', 'png'], true)) return null;
    $destination = preg_replace('/\.(?:jpe?g|png)$/i', '.webp', $source);
    if (!is_string($destination)) return null;
    if (is_file($destination) && filemtime($destination) >= filemtime($source)) return $destination;
    $image = $extension === 'png' ? @imagecreatefrompng($source) : @imagecreatefromjpeg($source);
    if (!$image) return null;
    if (function_exists('imagepalettetotruecolor')) imagepalettetotruecolor($image);
    imagealphablending($image, false);
    imagesavealpha($image, true);
    $ok = @imagewebp($image, $destination, 80);
    imagedestroy($image);
    if (!$ok) return null;
    @chmod($destination, 0644);
    return $destination;
}

function ajouter_variantes_images(string $src): string {
    if (!preg_match_all('~<img\b[^>]*>~is', $src, $balises, PREG_OFFSET_CAPTURE)) return $src;
    $remplacements = [];
    foreach (array_reverse($balises[0]) as $correspondance) {
        $debut = $correspondance[1];
        $balise = $correspondance[0];
        $avant = substr($src, 0, $debut);
        $debutPicture = strrpos($avant, '<picture');
        $finPicture = strrpos($avant, '</picture');
        if ($debutPicture !== false && ($finPicture === false || $debutPicture > $finPicture)) continue;
        if (preg_match('~\bsrcset\s*=~is', $balise) || !preg_match('~\bsrc\s*=\s*["\']([^"\']+)["\']~is', $balise, $source)) continue;
        $adresse = html_entity_decode($source[1], ENT_QUOTES, 'UTF-8');
        if (!preg_match('~^/(?:assets/img|uploads)/.+\.(?:jpe?g|png)$~i', $adresse)) continue;
        $cheminLocal = preg_split('/[?#]/', $adresse)[0];
        $cheminSource = realpath(SITE_ROOT . '/' . ltrim($cheminLocal, '/'));
        $webp = $cheminSource ? creer_webp_locale($cheminSource) : null;
        if (!$webp) continue;
        $adresseWebp = preg_replace('/\.(?:jpe?g|png)$/i', '.webp', $adresse);
        if (!is_string($adresseWebp)) continue;
        $taille = @getimagesize($cheminSource);
        if ($taille && !preg_match('~\b(?:width|height)\s*=~is', $balise)) {
            $balise = str_replace('>', ' width="' . (int)$taille[0] . '" height="' . (int)$taille[1] . '">', $balise, 1);
        }
        $remplacement = '<picture class="seo-picture"><source srcset="' . htmlspecialchars($adresseWebp, ENT_QUOTES, 'UTF-8') . '" type="image/webp">' . $balise . '</picture>';
        $remplacements[] = [$debut, strlen($correspondance[0]), $remplacement];
    }
    foreach ($remplacements as [$debut, $longueur, $remplacement]) {
        $src = substr($src, 0, $debut) . $remplacement . substr($src, $debut + $longueur);
    }
    return $src;
}

/** Enrichit automatiquement chaque page publiée ou en brouillon lors de son écriture. */
function finaliser_seo_page(string $f, string $src, bool $publiee = false): string {
    $url = rtrim(cfg('site_url'), '/') . page_url_path($f);
    $titre = page_title($src);
    $description = page_desc($src);
    $titreCourt = preg_replace('/\s+—\s+' . preg_quote(cfg('site_name'), '/') . '$/u', '', $titre);
    $titreCourt = is_string($titreCourt) ? $titreCourt : $titre;
    $estArticle = str_starts_with($f, 'actualites/') && $f !== 'actualites/index.html';

    if (!preg_match('~<link\b[^>]*\brel\s*=\s*["\']canonical["\'][^>]*>~is', $src)) {
        $src = preg_replace('~</head\s*>~is', '<link rel="canonical" href="' . htmlspecialchars($url, ENT_QUOTES, 'UTF-8') . '">' . "\n</head>", $src, 1);
    }
    $src = remplacer_meta_page($src, 'description', $description);
    $src = remplacer_meta_page($src, 'author', 'La Rédaction CyberBalise');
    $src = remplacer_meta_page($src, 'og:title', $titreCourt, 'property');
    $src = remplacer_meta_page($src, 'og:description', $description, 'property');
    $src = remplacer_meta_page($src, 'og:url', $url, 'property');
    $src = remplacer_meta_page($src, 'og:type', $estArticle ? 'article' : 'website', 'property');
    $src = remplacer_meta_page($src, 'og:site_name', cfg('site_name'), 'property');
    $src = remplacer_meta_page($src, 'og:locale', 'fr_FR', 'property');
    $src = remplacer_meta_page($src, 'twitter:card', 'summary_large_image');
    $src = remplacer_meta_page($src, 'twitter:title', $titreCourt);
    $src = remplacer_meta_page($src, 'twitter:description', $description);

    $image = rtrim(cfg('site_url'), '/') . '/assets/img/og-default-cyberbalise.jpg';
    if (preg_match('~<img\b[^>]*\bsrc\s*=\s*["\']([^"\']+)["\']~is', $src, $trouvee)) {
        $candidate = html_entity_decode($trouvee[1], ENT_QUOTES, 'UTF-8');
        if (!preg_match('~(?:logo|social-|icone|icon-)~i', $candidate) && preg_match('~\.(?:jpe?g|png|webp)$~i', $candidate)) {
            $image = str_starts_with($candidate, 'http') ? $candidate : rtrim(cfg('site_url'), '/') . '/' . ltrim($candidate, '/');
        }
    }
    $src = remplacer_meta_page($src, 'og:image', $image, 'property');
    $src = remplacer_meta_page($src, 'twitter:image', $image);

    if (!str_contains($src, 'application/rss+xml')) {
        $src = preg_replace('~</head\s*>~is', '<link rel="alternate" type="application/rss+xml" title="CyberBalise — Actualités" href="' . rtrim(cfg('site_url'), '/') . '/feed.xml">' . "\n</head>", $src, 1);
    }

    $datePublication = null;
    if ($estArticle && preg_match('~<meta\b[^>]*\bproperty\s*=\s*["\']article:published_time["\'][^>]*\bcontent\s*=\s*["\'](\d{4}-\d{2}-\d{2})["\']~is', $src, $dateTrouvee)) {
        $datePublication = $dateTrouvee[1];
    } elseif ($estArticle && $publiee) {
        $datePublication = date('Y-m-d');
        $src = remplacer_meta_page($src, 'article:published_time', $datePublication, 'property');
    }
    if ($estArticle && $datePublication) {
        $src = remplacer_meta_page($src, 'article:modified_time', $datePublication, 'property');
    }

    $src = ajouter_variantes_images($src);

    if ($f !== 'index.html') {
        $elements = [['nom' => 'Accueil', 'url' => rtrim(cfg('site_url'), '/') . '/']];
        $segments = explode('/', $f);
        array_pop($segments);
        array_pop($segments);
        $acc = '';
        foreach ($segments as $segment) {
            $acc .= $segment . '/';
            $parent = $acc . 'index.html';
            if (is_file(site_path($parent)) || is_file(draft_path($parent))) {
                $sourceParent = is_file(site_path($parent)) ? (string)file_get_contents(site_path($parent)) : (string)file_get_contents(draft_path($parent));
                $elements[] = ['nom' => page_h1($sourceParent) ?: $segment, 'url' => rtrim(cfg('site_url'), '/') . '/' . $acc];
            }
        }
        $elements[] = ['nom' => $titre ?: $f];
        $htmlFil = [];
        foreach ($elements as $element) {
            $htmlFil[] = isset($element['url'])
                ? '<li><a href="' . htmlspecialchars($element['url'], ENT_QUOTES, 'UTF-8') . '">' . htmlspecialchars($element['nom'], ENT_QUOTES, 'UTF-8') . '</a></li>'
                : '<li aria-current="page">' . htmlspecialchars($element['nom'], ENT_QUOTES, 'UTF-8') . '</li>';
        }
        $fil = '<nav class="seo-breadcrumb" aria-label="Fil d’Ariane"><ol>' . implode('', $htmlFil) . '</ol></nav>';
        if (preg_match('~<nav\b[^>]*class\s*=\s*["\'][^"\']*\bseo-breadcrumb\b[^"\']*["\'][^>]*>.*?</nav\s*>~is', $src)) {
            $src = preg_replace('~<nav\b[^>]*class\s*=\s*["\'][^"\']*\bseo-breadcrumb\b[^"\']*["\'][^>]*>.*?</nav\s*>~is', $fil, $src, 1);
        } elseif (preg_match('~<main\b[^>]*>~is', $src, $main, PREG_OFFSET_CAPTURE)) {
            $position = $main[0][1] + strlen($main[0][0]);
            $src = substr($src, 0, $position) . "\n" . $fil . substr($src, $position);
        }

        $typesSchemas = [];
        if (preg_match_all('~<script\b[^>]*type\s*=\s*["\']application/ld\+json["\'][^>]*>(.*?)</script\s*>~is', $src, $blocs)) {
            foreach ($blocs[1] as $bloc) {
                $donnees = json_decode(trim($bloc), true);
                if (!is_array($donnees)) continue;
                foreach ($donnees['@graph'] ?? [$donnees] as $noeud) {
                    if (is_array($noeud) && isset($noeud['@type']) && is_string($noeud['@type'])) $typesSchemas[] = $noeud['@type'];
                }
            }
        }
        $graph = [];
        if (!in_array('BreadcrumbList', $typesSchemas, true)) {
            $liste = [];
            foreach ($elements as $position => $element) {
                $item = ['@type' => 'ListItem', 'position' => $position + 1, 'name' => $element['nom']];
                if (isset($element['url'])) $item['item'] = $element['url'];
                $liste[] = $item;
            }
            $graph[] = ['@type' => 'BreadcrumbList', 'itemListElement' => $liste];
        }
        if ($estArticle && $publiee && $datePublication && !in_array('Article', $typesSchemas, true)) {
            $graph[] = [
                '@type' => 'Article', 'headline' => $titreCourt, 'description' => $description,
                'mainEntityOfPage' => $url, 'datePublished' => $datePublication, 'dateModified' => $datePublication,
                'inLanguage' => 'fr-FR',
                'author' => ['@type' => 'Organization', 'name' => 'La Rédaction CyberBalise', 'url' => rtrim(cfg('site_url'), '/') . '/a-propos/'],
                'publisher' => ['@type' => 'Organization', 'name' => cfg('site_name'), 'url' => rtrim(cfg('site_url'), '/') . '/'],
                'image' => [$image],
            ];
        }
        if (str_starts_with($f, 'outils/') && !in_array('WebApplication', $typesSchemas, true)) {
            $graph[] = ['@type' => 'WebApplication', 'name' => $titreCourt, 'url' => $url, 'inLanguage' => 'fr-FR', 'applicationCategory' => 'SecurityApplication'];
        }
        if ($graph) {
            $json = json_encode(['@context' => 'https://schema.org', '@graph' => $graph], JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
            if ($json !== false) $src = preg_replace('~</head\s*>~is', '<script type="application/ld+json">' . $json . '</script>' . "\n</head>", $src, 1);
        }
    }

    if (preg_match('~<div\b[^>]*\bclass\s*=\s*["\'][^"\']*\bmeta\b[^"\']*["\'][^>]*>(.*?)</div\s*>~is', $src, $metaBloc)) {
        if (!str_contains($metaBloc[1], 'La Rédaction CyberBalise')) {
            $signature = '<span class="author">Par <a href="/a-propos/">La Rédaction CyberBalise</a></span>';
            $src = preg_replace('~(<div\b[^>]*\bclass\s*=\s*["\'][^"\']*\bmeta\b[^"\']*["\'][^>]*>)~is', '$1' . $signature, $src, 1);
        } elseif (!str_contains($metaBloc[1], 'href="/a-propos/"')) {
            $src = preg_replace('~La Rédaction CyberBalise~u', '<a href="/a-propos/">La Rédaction CyberBalise</a>', $src, 1);
        }
    }
    return $src;
}

/** Zone modifiable en mode visuel : entre les repères CB-CONTENU, sans script. */
function split_content(string $src): ?array {
    $a = strpos($src, CB_MARK_START);
    $b = strpos($src, CB_MARK_END);
    if ($a === false || $b === false || $b <= $a) return null;
    $a += strlen(CB_MARK_START);
    $mid = substr($src, $a, $b - $a);
    if (stripos($mid, '<script') !== false || stripos($mid, '<style') !== false || str_contains($mid, '<?')) return null;
    return [substr($src, 0, $a), $mid, substr($src, $b), 'marqueurs'];
}
function check_code(string $code): ?string {
    if (str_contains($code, '<?php') || str_contains($code, '<?=')) return "Les pages du site sont en HTML statique : le code PHP n'y serait pas exécuté. Retirez-le";
    if (stripos($code, '</html>') === false) return 'La balise de fin </html> est absente : le fichier semble incomplet';
    return null;
}

/* ---------- Versions & corbeille (fichiers PHP inertes) ---------- */
function version_dir(string $f): string { return DATA_DIR . '/versions/' . preg_replace('/[^a-zA-Z0-9_\-.]/', '_', $f); }
function save_version(string $f, string $reason): void {
    $p = page_path($f);
    if (!is_file($p)) return;
    $d = version_dir($f);
    if (!is_dir($d)) @mkdir($d, 0750, true);
    $id = date('Ymd-His') . '-' . bin2hex(random_bytes(2));
    $data = ['ts' => time(), 'user' => current_user()['name'] ?? '?', 'reason' => $reason, 'size' => filesize($p), 'src' => base64_encode((string)file_get_contents($p))];
    write_atomic("$d/$id.php", "<?php\nreturn " . var_export($data, true) . ";\n");
    $all = glob("$d/*.php") ?: [];
    rsort($all);
    foreach (array_slice($all, 30) as $old) @unlink($old);
}
function list_versions(string $f): array {
    $out = [];
    foreach (glob(version_dir($f) . '/*.php') ?: [] as $p) {
        $v = include $p;
        if (is_array($v)) $out[] = ['id' => basename($p, '.php'), 'ts' => $v['ts'], 'user' => $v['user'], 'reason' => $v['reason'], 'size' => $v['size']];
    }
    usort($out, fn($a, $b) => $b['ts'] <=> $a['ts']);
    return $out;
}
function read_version(string $f, string $id): ?string {
    if (!preg_match('/^[0-9]{8}-[0-9]{6}-[a-f0-9]{4}$/', $id)) return null;
    $p = version_dir($f) . "/$id.php";
    if (!is_file($p)) return null;
    $v = include $p;
    return is_array($v) ? base64_decode($v['src']) : null;
}

function ensure_dir(string $file): void {
    $d = dirname($file);
    if (!is_dir($d) && !@mkdir($d, 0755, true)) throw new RuntimeException("Impossible de créer le dossier « " . basename($d) . " » (permissions).");
}
/** Écrit la page à son emplacement actuel (ou en ligne si $where = 'site', hors ligne si 'brouillon'). */
function write_page(string $f, string $src, string $reason, ?string $where = null, bool $version = true): void {
    $publiee = $where === 'site' || ($where === null && !is_draft($f));
    $src = finaliser_seo_page($f, $src, $publiee);
    $p = $where === 'site' ? site_path($f) : ($where === 'brouillon' ? draft_path($f) : page_path($f));
    if ($version && is_file($p)) save_version($f, $reason);
    ensure_dir($p);
    if (!write_atomic($p, $src)) throw new RuntimeException("Écriture impossible : vérifiez les permissions du fichier $f.");
    if ($where !== 'brouillon' && !is_draft($f)) maybe_sitemap();
}
function maybe_sitemap(): void { if (is_file(SITE_ROOT . '/sitemap.xml')) build_sitemap(); }
function remove_empty_dirs(string $file, string $root): void {
    $d = dirname($file);
    while (strlen($d) > strlen($root) && is_dir($d) && count(scandir($d)) === 2) { @rmdir($d); $d = dirname($d); }
}

/* ---------- Brouillon / publication : un brouillon est rangé hors du site (il n'existe pas pour le public) ---------- */
function publish_page(string $f): void {
    if (!is_draft($f)) return;
    if (is_file(site_path($f)) && !str_contains((string)file_get_contents(site_path($f)), CB_CONSTRUCTION)) {
        throw new RuntimeException("Une page en ligne existe déjà à l'adresse " . page_url_path($f) . '.');
    }
    $src = (string)file_get_contents(draft_path($f));
    write_page($f, $src, 'Publication', 'site', false);
    @unlink(draft_path($f));
    remove_empty_dirs(draft_path($f), drafts_dir());
    search_index_add($f);
    maybe_sitemap();
}
function unpublish_page(string $f): void {
    if (is_draft($f)) return;
    if ($f === 'index.html') throw new RuntimeException("La page d'accueil ne peut pas être mise hors ligne.");
    $src = (string)file_get_contents(site_path($f));
    write_page($f, $src, 'Passage en brouillon', 'brouillon', false);
    @unlink(site_path($f));
    remove_empty_dirs(site_path($f), SITE_ROOT);
    search_index_remove($f);
    maybe_sitemap();
}

function trash_page(string $f): void {
    $p = page_path($f);
    $data = ['ts' => time(), 'user' => current_user()['name'] ?? '?', 'file' => $f, 'draft' => is_draft($f), 'src' => base64_encode((string)file_get_contents($p))];
    $id = date('Ymd-His') . '-' . preg_replace('/[^a-zA-Z0-9_\-]/', '_', $f);
    if (!is_dir(DATA_DIR . '/corbeille')) @mkdir(DATA_DIR . '/corbeille', 0750, true);
    write_atomic(DATA_DIR . "/corbeille/$id.php", "<?php\nreturn " . var_export($data, true) . ";\n");
    if (!@unlink($p)) throw new RuntimeException("Suppression impossible (permissions).");
    remove_empty_dirs($p, is_file($p) ? SITE_ROOT : (str_starts_with($p, drafts_dir()) ? drafts_dir() : SITE_ROOT));
    search_index_remove($f);
    maybe_sitemap();
}
function list_trash(): array {
    $out = [];
    foreach (glob(DATA_DIR . '/corbeille/*.php') ?: [] as $p) {
        $v = include $p;
        if (is_array($v)) $out[] = ['id' => basename($p, '.php'), 'file' => $v['file'], 'ts' => $v['ts'], 'user' => $v['user']];
    }
    usort($out, fn($a, $b) => $b['ts'] <=> $a['ts']);
    return $out;
}
/** La page restaurée revient en brouillon : à vérifier puis publier. */
function restore_trash(string $id): string {
    if (!preg_match('/^[0-9]{8}-[0-9]{6}-[a-zA-Z0-9_\-]+$/', $id)) throw new RuntimeException('Élément introuvable.');
    $p = DATA_DIR . "/corbeille/$id.php";
    $v = is_file($p) ? include $p : null;
    if (!is_array($v)) throw new RuntimeException('Élément introuvable.');
    $f = $v['file'];
    if (page_exists($f)) throw new RuntimeException("Une page existe déjà à l'adresse " . page_url_path($f) . '.');
    write_page($f, base64_decode($v['src']), 'Restauration depuis la corbeille', 'brouillon');
    @unlink($p);
    return $f;
}

/* ---------- Mesure d'audience ---------- */
function set_tracking(string $src, bool $on): string {
    $src = preg_replace('~\s*<script[^>]*data-cr-mesure[^>]*></script>~i', '', $src);
    if (!$on) return $src;
    if (stripos($src, '</body>') !== false) return preg_replace('~</body>~i', tracking_tag() . "\n</body>", $src, 1);
    return $src . "\n" . tracking_tag() . "\n";
}
function tracking_all(bool $on): array {
    $done = []; $fail = [];
    foreach (list_pages() as $pg) {
        try {
            $src = (string)file_get_contents(page_path($pg['file']));
            $new = set_tracking($src, $on);
            if ($new !== $src) { write_page($pg['file'], $new, $on ? 'Ajout de la mesure d\'audience' : 'Retrait de la mesure d\'audience'); $done[] = $pg['file']; }
        } catch (Throwable $t) { $fail[] = $pg['file']; }
    }
    return [$done, $fail];
}

/* ---------- Menu centralisé (menu principal + menu mobile, identiques sur toutes les pages) ---------- */
const CB_CHIPS = ['part' => 'Particuliers', 'pro' => 'Pros', 'both' => 'Les deux', '' => ''];
function menu_items(): array {
    $m = php_data_read('menu');
    if (!empty($m['sections'])) return $m['sections'];
    $src = (string)@file_get_contents(SITE_ROOT . '/index.html');
    $sections = [];
    if (preg_match('~<nav class="main"[^>]*>(.*?)</nav>~s', $src, $nav)) {
        preg_match_all('~<div class="nav-item"><a href="([^"]+)">(.*?)</a>(?:<div class="dropdown">(.*?)</div>)?</div>~s', $nav[1], $secs, PREG_SET_ORDER);
        foreach ($secs as $s) {
            $items = [];
            preg_match_all('~<a href="([^"]+)"><div><strong>(.*?)</strong></div>(?:<span class="chip (\w+)">[^<]*</span>)?</a>~s', $s[3] ?? '', $its, PREG_SET_ORDER);
            foreach ($its as $i) $items[] = ['label' => html_entity_decode($i[2], ENT_QUOTES, 'UTF-8'), 'href' => $i[1], 'chip' => $i[3] ?? ''];
            $sections[] = ['label' => html_entity_decode($s[2], ENT_QUOTES, 'UTF-8'), 'href' => $s[1], 'items' => $items];
        }
    }
    return $sections;
}
function mtxt(string $s): string { return htmlspecialchars($s, ENT_NOQUOTES | ENT_SUBSTITUTE, 'UTF-8'); }
function menu_html(array $sections): array {
    $nav = '<nav class="main" aria-label="Navigation principale">';
    $mnav = '<div class="mnav">';
    foreach ($sections as $s) {
        $nav .= '<div class="nav-item"><a href="' . e($s['href']) . '">' . mtxt($s['label']) . '</a>';
        $mnav .= '<div class="mnav-section"><a class="mnav-top" href="' . e($s['href']) . '">' . mtxt($s['label']) . '</a><div class="mnav-children">';
        if (!empty($s['items'])) {
            $nav .= '<div class="dropdown">';
            foreach ($s['items'] as $i) {
                $nav .= '<a href="' . e($i['href']) . '"><div><strong>' . mtxt($i['label']) . '</strong></div></a>';
                $mnav .= '<a href="' . e($i['href']) . '">' . mtxt($i['label']) . '</a>';
            }
            $nav .= '</div>';
        }
        $nav .= '</div>';
        $mnav .= '</div></div>';
    }
    return [$nav . '</nav>', $mnav . '</div>'];
}
function apply_menu(string $src, array $sections): ?string {
    [$nav, $mnav] = menu_html($sections);
    $n = 0;
    $src = preg_replace_callback('~' . preg_quote(CB_MENU_START, '~') . '.*?' . preg_quote(CB_MENU_END, '~') . '~s', fn() => CB_MENU_START . $nav . CB_MENU_END, $src, 1, $c1);
    $src = preg_replace_callback('~' . preg_quote(CB_MNAV_START, '~') . '.*?' . preg_quote(CB_MNAV_END, '~') . '~s', fn() => CB_MNAV_START . $mnav . CB_MNAV_END, $src, 1, $c2);
    return ($c1 + $c2) ? $src : null;
}
/** Enregistre le menu et l'applique à toutes les pages (en ligne et brouillons). */
function save_menu(array $sections): array {
    $old = php_data_read('menu');
    $hist = array_slice(array_merge([['ts' => time(), 'sections' => $old['sections'] ?? menu_items()]], $old['history'] ?? []), 0, 20);
    php_data_write('menu', ['sections' => $sections, 'history' => $hist]);
    $done = 0; $skip = [];
    foreach (list_pages() as $p) {
        $src = (string)file_get_contents(page_path($p['file']));
        $new = apply_menu($src, $sections);
        if ($new === null) { $skip[] = $p['file']; continue; }
        if ($new !== $src) { write_page($p['file'], $new, 'Menu du site', null, false); $done++; }
    }
    return [$done, $skip];
}

/* ---------- Moteur de recherche interne (index de la page d'accueil) ---------- */
function search_index_edit(callable $fn): void {
    $home = SITE_ROOT . '/index.html';
    $src = (string)@file_get_contents($home);
    if (!preg_match('~const SEARCH_INDEX=(\[.*?\]);</script>~s', $src, $m, PREG_OFFSET_CAPTURE)) return;
    $list = json_decode($m[1][0], true);
    if (!is_array($list)) return;
    $new = $fn($list);
    if ($new === $list) return;
    $json = json_encode(array_values($new), JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES | JSON_HEX_TAG);
    $src = substr($src, 0, $m[1][1]) . $json . substr($src, $m[1][1] + strlen($m[1][0]));
    write_atomic($home, $src);
}
function search_index_add(string $f): void {
    if (in_array($f, ['index.html', '404.html'], true)) return;
    $src = (string)@file_get_contents(site_path($f));
    $u = page_url_path($f); $t = page_h1($src) ?: page_title($src);
    $aud = preg_match('~<div class="meta"><span class="chip (\w+)">~', $src, $m) ? ['part' => 'Particuliers', 'pro' => 'Professionnels'][$m[1]] ?? 'Les deux' : 'Les deux';
    search_index_edit(function (array $l) use ($u, $t, $aud, $src) {
        foreach ($l as &$x) if (($x['u'] ?? '') === $u) { $x['t'] = $t; return $l; }
        $l[] = ['t' => $t, 'u' => $u, 'k' => mb_strtolower(mb_substr(page_desc($src), 0, 160)), 'a' => $aud];
        return $l;
    });
}
function search_index_remove(string $f): void {
    $u = page_url_path($f);
    search_index_edit(fn(array $l) => array_values(array_filter($l, fn($x) => ($x['u'] ?? '') !== $u)));
}
function search_index_retitle(string $f, string $t): void {
    $u = page_url_path($f);
    search_index_edit(function (array $l) use ($u, $t) { foreach ($l as &$x) if (($x['u'] ?? '') === $u) $x['t'] = $t; return $l; });
}

/* ---------- Sitemap ---------- */
function build_sitemap(): int {
    $base = rtrim(cfg('site_url'), '/');
    $x = '<?xml version="1.0" encoding="UTF-8"?>' . "\n" . '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' . "\n";
    $n = 0;
    foreach (scan_html(SITE_ROOT) as $f) {
        if (in_array($f, cfg('sitemap_exclude', []), true)) continue;
        if (str_contains((string)file_get_contents(site_path($f)), CB_CONSTRUCTION)) continue;
        $x .= '  <url><loc>' . htmlspecialchars($base . page_url_path($f)) . '</loc><lastmod>' . date('Y-m-d', (int)filemtime(site_path($f))) . "</lastmod></url>\n";
        $n++;
    }
    $x .= "</urlset>\n";
    write_atomic(SITE_ROOT . '/sitemap.xml', $x);
    save_settings(['sitemap_last' => time()]);
    build_feed();
    return $n;
}

function build_feed(): int {
    $articles = [];
    foreach (scan_html(SITE_ROOT) as $f) {
        if (!str_starts_with($f, 'actualites/') || $f === 'actualites/index.html') continue;
        $src = (string)file_get_contents(site_path($f));
        if (str_contains($src, CB_CONSTRUCTION)) continue;
        if (!preg_match('~<meta\s+property=["\']article:published_time["\']\s+content=["\'](\d{4}-\d{2}-\d{2})["\']~i', $src, $date)) continue;
        if (!preg_match('~<link\s+rel=["\']canonical["\']\s+href=["\'](https://[^"\']+)["\']~i', $src, $canonical)) continue;
        $title = page_title($src);
        $description = page_desc($src);
        if ($title === '' || $description === '') continue;
        try {
            $published = new DateTimeImmutable($date[1] . 'T00:00:00+00:00');
        } catch (Exception $e) {
            throw new RuntimeException("Date de publication invalide dans $f.", 0, $e);
        }
        $articles[] = [
            'date' => $published,
            'title' => $title,
            'url' => $canonical[1],
            'description' => $description,
        ];
    }
    usort($articles, fn(array $a, array $b) => $b['date']->getTimestamp() <=> $a['date']->getTimestamp());
    $articles = array_slice($articles, 0, 20);
    $escape = fn(string $value): string => htmlspecialchars($value, ENT_XML1 | ENT_QUOTES, 'UTF-8');
    $xml = '<?xml version="1.0" encoding="UTF-8"?>' . "\n" . '<rss version="2.0"><channel>';
    $xml .= '<title>CyberBalise — Actualités</title><link>' . $escape(rtrim(cfg('site_url'), '/') . '/actualites/') . '</link>';
    $xml .= '<description>Les dernières actualités et analyses de cybersécurité de CyberBalise.</description>';
    $xml .= '<language>fr-FR</language><lastBuildDate>' . gmdate(DATE_RSS) . '</lastBuildDate>';
    foreach ($articles as $article) {
        $xml .= '<item><title>' . $escape($article['title']) . '</title>';
        $xml .= '<link>' . $escape($article['url']) . '</link>';
        $xml .= '<pubDate>' . $article['date']->format(DATE_RSS) . '</pubDate>';
        $xml .= '<description>' . $escape($article['description']) . '</description>';
        $xml .= '<guid isPermaLink="true">' . $escape($article['url']) . '</guid></item>';
    }
    $xml .= '</channel></rss>' . "\n";
    if (!write_atomic(SITE_ROOT . '/feed.xml', $xml)) throw new RuntimeException('Impossible d’écrire le flux RSS.');
    return count($articles);
}

/* ---------- Modèle de nouvelle page ---------- */
function crumbs_html(string $f, string $title): string {
    $h = '<a href="/">Accueil</a>';
    $parts = explode('/', $f); array_pop($parts); array_pop($parts);
    $acc = '';
    foreach ($parts as $seg) {
        $acc .= $seg . '/';
        $pf = $acc . 'index.html';
        if (is_file(site_path($pf))) $h .= ' › <a href="' . e(page_url_path($pf)) . '">' . e(page_h1((string)file_get_contents(site_path($pf))) ?: $seg) . '</a>';
    }
    return $h . ' › <span aria-current="page">' . e($title) . '</span>';
}
function crumbs_schema_json(string $f, string $title): string {
    $items = [['@type' => 'ListItem', 'position' => 1, 'name' => 'Accueil', 'item' => rtrim(cfg('site_url'), '/') . '/']];
    $parts = explode('/', $f); array_pop($parts); array_pop($parts);
    $acc = '';
    foreach ($parts as $seg) {
        $acc .= $seg . '/';
        $pf = $acc . 'index.html';
        if (!is_file(site_path($pf))) continue;
        $items[] = [
            '@type' => 'ListItem',
            'position' => count($items) + 1,
            'name' => page_h1((string)file_get_contents(site_path($pf))) ?: $seg,
            'item' => rtrim(cfg('site_url'), '/') . page_url_path($pf),
        ];
    }
    $items[] = ['@type' => 'ListItem', 'position' => count($items) + 1, 'name' => $title];
    $graph = [
        ['@type' => 'WebPage', '@id' => rtrim(cfg('site_url'), '/') . page_url_path($f) . '#webpage', 'url' => rtrim(cfg('site_url'), '/') . page_url_path($f), 'name' => $title, 'inLanguage' => 'fr-FR'],
        ['@type' => 'BreadcrumbList', 'itemListElement' => $items],
    ];
    $json = json_encode(['@context' => 'https://schema.org', '@graph' => $graph], JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES | JSON_HEX_TAG | JSON_HEX_AMP | JSON_HEX_APOS | JSON_HEX_QUOT);
    if ($json === false) throw new RuntimeException('Impossible de créer les données structurées du fil d’Ariane.');
    return $json;
}
function new_page_source(string $f, string $title, string $desc, string $lead, string $aud, string $content): string {
    $tpl = (string)file_get_contents(BO_DIR . '/templates/page-modele.html');
    $src = strtr($tpl, [
        '{{TITRE_ONGLET}}' => e($title . ' — ' . cfg('site_name')),
        '{{TITRE}}' => e($title),
        '{{DESCRIPTION}}' => e($desc),
        '{{CHAPO}}' => e($lead),
        '{{URL}}' => e(rtrim(cfg('site_url'), '/') . page_url_path($f)),
        '{{FIL}}' => crumbs_html($f, $title),
        '{{SCHEMA_PAGE}}' => crumbs_schema_json($f, $title),
        '{{PUBLIC}}' => '',
        '{{DATE}}' => fr_month_year(),
        '{{CONTENU}}' => $content,
    ]);
    $src = apply_menu($src, menu_items()) ?? $src;
    return set_tracking($src, !empty(settings()['tracking']));
}
