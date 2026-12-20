/**
 * cousinage — the term naming a kinship descriptor, in several languages.
 *
 * The rules of each language ship beside the code:
 * `import fr from 'cousinage/rules/fr.json'`.
 */
export { renderKinship, type KinshipRules } from './render.js';
export type {
  ConsanguinealDescriptor,
  Gender,
  GenderedLabels,
  KinshipDescriptor,
  KinshipSide,
  StepCore,
} from './types.js';
