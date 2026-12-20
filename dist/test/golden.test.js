/**
 * The TypeScript renderer against the golden snapshot of contract/golden.json:
 * every case it pins renders to its frozen term. Run on the built files
 * (`npm test`).
 */
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { test } from 'node:test';
import { renderKinship } from '../render.js';
const ROOT = resolve(import.meta.dirname, '../..');
const read = (path) => JSON.parse(readFileSync(resolve(ROOT, path), 'utf-8'));
const golden = read('contract/golden.json');
const LOCALES = ['de', 'en', 'es', 'fr', 'nl'];
const RULES = Object.fromEntries(LOCALES.map((loc) => [loc, read(`src/cousinage/rules/${loc}.json`)]));
test('the golden covers every locale and every kind of descriptor', () => {
    assert.deepEqual([...new Set(golden.map((c) => c.locale))].sort(), LOCALES);
    const kinds = new Set(golden.map((c) => c.descriptor.kind));
    assert.deepEqual([...kinds].sort(), ['ancestor', 'cousin', 'descendant', 'in_law', 'nibling', 'pibling', 'sibling', 'spouse', 'step']);
});
test('every golden case renders to its frozen term', () => {
    const wrong = golden.flatMap(({ locale, descriptor, term }) => {
        const got = renderKinship(descriptor, RULES[locale]);
        return got === term ? [] : [`${locale} ${JSON.stringify(descriptor)}: ${got} ≠ ${term}`];
    });
    assert.deepEqual(wrong, []);
});
test('a step-parent apart from a parent-in-law', () => {
    const core = { kind: 'ancestor', generations: 1, gender: 'M' };
    assert.equal(renderKinship({ kind: 'step', core, gender: 'M' }, RULES.en), 'stepfather');
    assert.equal(renderKinship({ kind: 'in_law', core, gender: 'M' }, RULES.en), 'father-in-law');
});
test('a German compound lowers the first letter of the term it qualifies', () => {
    const sister = { kind: 'sibling', half: false, gender: 'F', adoptive: true };
    assert.equal(renderKinship(sister, RULES.de), 'Adoptivschwester');
});
