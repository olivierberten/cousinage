/**
 * The TypeScript renderer against the golden snapshot of contract/golden.json:
 * every case it pins renders to its frozen term. Run on the built files
 * (`npm test`).
 */
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { test } from 'node:test';

import { renderKinship, type KinshipRules } from '../render.js';
import type { KinshipDescriptor } from '../types.js';

const ROOT = resolve(import.meta.dirname, '../..');
const read = (path: string) => JSON.parse(readFileSync(resolve(ROOT, path), 'utf-8'));

interface GoldenCase {
  locale: string;
  descriptor: KinshipDescriptor;
  term: string;
}
const golden: GoldenCase[] = read('contract/golden.json');
const LOCALES = ['de', 'en', 'es', 'fr', 'nl'];
const RULES: Record<string, KinshipRules> = Object.fromEntries(
  LOCALES.map((loc) => [loc, read(`src/cousinage/rules/${loc}.json`)]),
);

test('the golden covers every locale and every kind of descriptor', () => {
  assert.deepEqual([...new Set(golden.map((c) => c.locale))].sort(), LOCALES);
  const kinds = new Set(golden.map((c) => c.descriptor.kind));
  assert.deepEqual(
    [...kinds].sort(),
    ['ancestor', 'cousin', 'descendant', 'in_law', 'nibling', 'pibling', 'sibling', 'spouse', 'step'],
  );
});

test('every golden case renders to its frozen term', () => {
  const wrong = golden.flatMap(({ locale, descriptor, term }) => {
    const got = renderKinship(descriptor, RULES[locale]);
    return got === term ? [] : [`${locale} ${JSON.stringify(descriptor)}: ${got} ≠ ${term}`];
  });
  assert.deepEqual(wrong, []);
});

test('a step-parent apart from a parent-in-law', () => {
  const core = { kind: 'ancestor' as const, generations: 1, gender: 'M' as const };
  assert.equal(renderKinship({ kind: 'step', core, gender: 'M' }, RULES.en), 'stepfather');
  assert.equal(renderKinship({ kind: 'in_law', core, gender: 'M' }, RULES.en), 'father-in-law');
});

test('a German compound lowers the first letter of the term it qualifies', () => {
  const sister = { kind: 'sibling' as const, half: false, gender: 'F' as const, adoptive: true as const };
  assert.equal(renderKinship(sister, RULES.de), 'Adoptivschwester');
});
