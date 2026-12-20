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
import type { ConsanguinealDescriptor, Gender, KinshipDescriptor } from '../types.js';

const ROOT = resolve(import.meta.dirname, '../..');
const read = (path: string) => JSON.parse(readFileSync(resolve(ROOT, path), 'utf-8'));

const golden: Record<string, string> = read('contract/golden.json');
const LOCALES = ['de', 'en', 'es', 'fr', 'nl'];
const RULES: Record<string, KinshipRules> = Object.fromEntries(
  LOCALES.map((loc) => [loc, read(`src/cousinage/rules/${loc}.json`)]),
);

/** The descriptor of a consanguineal coordinate, as the topology maps it. */
function fromCoordinate(up: number, down: number, half: boolean, gender: Gender): ConsanguinealDescriptor {
  if (up === 0 && down === 0) return { kind: 'self' };
  if (up === 0) return { kind: 'ancestor', generations: down, gender };
  if (down === 0) return { kind: 'descendant', generations: up, gender };
  if (up === 1 && down === 1) return { kind: 'sibling', half, gender };
  if (up === 1) return { kind: 'pibling', distance: down, gender };
  if (down === 1) return { kind: 'nibling', distance: up, gender };
  return { kind: 'cousin', degree: Math.min(up, down) - 1, removal: Math.abs(up - down), gender };
}

/** The locale and the descriptor a golden key names (see scripts/golden.py). */
function fromKey(key: string): [string, KinshipDescriptor] {
  const parts = key.split('|');
  const last = parts[parts.length - 1];
  const gender = (last === '_' ? null : last) as Gender;
  const [kind, locale] = parts;
  const n = (i: number) => Number(parts[i]);
  switch (kind) {
    case 'spouse':
      return [locale, { kind: 'spouse', gender }];
    case 'consang':
      return [locale, fromCoordinate(n(2), n(3), n(4) === 1, gender)];
    case 'inlaw':
      return [locale, { kind: 'in_law', core: fromCoordinate(n(2), n(3), false, gender), gender }];
    case 'step': {
      const line = parts[2] as 'ancestor' | 'descendant';
      return [locale, { kind: 'step', core: { kind: line, generations: n(3), gender }, gender }];
    }
    default:
      throw new Error(`unknown golden key ${key}`);
  }
}

test('the golden covers every kind of case', () => {
  const kinds = new Set(Object.keys(golden).map((key) => key.split('|')[0]));
  assert.deepEqual([...kinds].sort(), ['consang', 'inlaw', 'spouse', 'step']);
});

test('every golden case renders to its frozen term', () => {
  const wrong = Object.entries(golden).flatMap(([key, term]) => {
    const [locale, descriptor] = fromKey(key);
    const got = renderKinship(descriptor, RULES[locale]);
    return got === term ? [] : [`${key}: ${got} ≠ ${term}`];
  });
  assert.deepEqual(wrong, []);
});

test('a step-parent apart from a parent-in-law', () => {
  const core = { kind: 'ancestor' as const, generations: 1, gender: 'M' as const };
  assert.equal(renderKinship({ kind: 'step', core, gender: 'M' }, RULES.en), 'stepfather');
  assert.equal(renderKinship({ kind: 'in_law', core, gender: 'M' }, RULES.en), 'father-in-law');
});
