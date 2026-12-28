// Suffixe les scripts et feuilles de style locaux des pages HTML avec une empreinte de leur contenu.
// L'hébergeur les met en cache un an (immutable) : sans nouvelle adresse, les navigateurs gardent l'ancienne version.
import { createHash } from 'node:crypto';
import { existsSync, readFileSync, readdirSync, writeFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

const REFERENCE = /(<(?:script|link)\b[^>]*?\s(?:src|href)=")(\/(?!\/)[^"?#]+\.(?:js|css))(?:\?[^"#]*)?(")/g;

export function versionnerPage(html, racine) {
  return html.replace(REFERENCE, (reference, debut, chemin, fin) => {
    const fichier = join(racine, chemin);
    if (!existsSync(fichier)) return reference;
    const empreinte = createHash('sha256').update(readFileSync(fichier)).digest('hex').slice(0, 10);
    return `${debut}${chemin}?v=${empreinte}${fin}`;
  });
}

function listerPages(dossier) {
  return readdirSync(dossier, { withFileTypes: true }).flatMap(entree => {
    const chemin = join(dossier, entree.name);
    if (entree.isDirectory()) return ['node_modules', '.git'].includes(entree.name) ? [] : listerPages(chemin);
    return entree.name.endsWith('.html') ? [chemin] : [];
  });
}

if (import.meta.url === pathToFileURL(process.argv[1]).href) {
  const racine = resolve(process.argv[2] ?? '.');
  let modifiees = 0;
  for (const page of listerPages(racine)) {
    const html = readFileSync(page, 'utf8');
    const resultat = versionnerPage(html, racine);
    if (resultat !== html) {
      writeFileSync(page, resultat);
      modifiees += 1;
    }
  }
  console.log(`${modifiees} pages versionnées.`);
}
