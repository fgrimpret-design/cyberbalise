import assert from 'node:assert/strict';
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { test } from 'node:test';
import { versionnerPage } from '../../scripts/versionner-ressources.mjs';

test('l’adresse d’une ressource locale change avec son contenu', t => {
  const racine = mkdtempSync(join(tmpdir(), 'cb-'));
  t.after(() => rmSync(racine, { recursive: true, force: true }));
  mkdirSync(join(racine, 'assets'));
  const script = join(racine, 'assets', 'a.js');
  const page = '<script src="/assets/a.js?v=ancienne"></script>';

  writeFileSync(script, 'un');
  const avant = versionnerPage(page, racine);
  writeFileSync(script, 'deux');
  const apres = versionnerPage(page, racine);

  assert.match(avant, /^<script src="\/assets\/a\.js\?v=[0-9a-f]{10}"><\/script>$/);
  assert.notEqual(avant, apres);
});

test('les ressources externes ou absentes sont laissées telles quelles', () => {
  const page = '<script src="https://exemple.fr/a.js"></script><link href="//exemple.fr/a.css"><script src="/absent.js"></script>';
  assert.equal(versionnerPage(page, tmpdir()), page);
});
