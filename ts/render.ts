/**
 * Kinship term rendering.
 *
 * Turns a {@link KinshipDescriptor} into a localized, gendered term using the
 * morphology rules of rules/<locale>.json. The Python renderer
 * (src/cousinage/render.py) reads the same rules; both are held to
 * contract/golden.json.
 *
 * Graded relations (ancestor, descendant, pibling, nibling) are driven by a
 * `terms` map keyed by generation/distance plus a single `prefix` morpheme
 * stacked for grades deeper than the deepest listed term. A language pins as
 * many explicit grades as it needs (irregular forms such as Dutch
 * "betovergrootvader"); the prefix only fills the regular tail. Adding a
 * language is therefore a data change in its rules — the one exception being a
 * structurally new cousin system, which needs a `style` here and in render.py.
 *
 * RTL safety: when a neutral form is built by joining masculine and feminine
 * forms, each form is wrapped in Unicode Bidi isolation marks (FSI U+2068 /
 * PDI U+2069) so mixed-direction scripts do not reorder.
 */
import type {
  ConsanguinealDescriptor,
  Gender,
  GenderedLabels,
  KinshipDescriptor,
  StepCore,
} from './types.js';

const FSI = '\u2068';
const PDI = '\u2069';

// Shape of rules/<locale>.json (the fields this renderer reads).

/** A relation graded by generation or distance, with a productive tail. */
interface GradedTerm {
  /** Explicit forms keyed by grade (generation for lineal, distance otherwise). */
  terms: Record<string, GenderedLabels>;
  /** Morpheme stacked once per grade beyond the deepest listed term. */
  prefix: string;
}
interface CousinRuleRomance {
  style: 'romance';
  degree_terms: Record<string, GenderedLabels>;
  degree_fallback: GenderedLabels;
  removal_suffix: string;
  removal_plural_from: number;
  /** Suffix spliced into removal_suffix's {plural} slot (e.g. "s", German "en"). */
  removal_plural_suffix: string;
}
interface CousinRuleOrdinal {
  style: 'ordinal';
  ordinals: Record<string, string>;
  ordinal_fallback: string;
  pattern: string;
  removal_terms: Record<string, string>;
  removal_fallback: string;
}
/**
 * Step relations: explicit forms per generation for each direction, and a
 * pattern wrapping the consanguineal term for generations not listed.
 */
interface StepRule {
  ancestor: Record<string, GenderedLabels>;
  descendant: Record<string, GenderedLabels>;
  /** `{term}` = the ancestor or descendant term of the same generation. */
  pattern: string;
}
export interface KinshipRules {
  self: string;
  neutral_separator: string;
  spouse: GenderedLabels;
  sibling: GenderedLabels;
  half_sibling: GenderedLabels;
  ancestor: GradedTerm;
  descendant: GradedTerm;
  pibling: GradedTerm;
  nibling: GradedTerm;
  cousin: CousinRuleRomance | CousinRuleOrdinal;
  in_law: { pattern: string };
  step: StepRule;
}

/** Pick a gendered form, falling back to a Bidi-isolated "M/F" neutral. */
function pick(labels: GenderedLabels, gender: Gender, separator: string): string {
  if (gender === 'M' && labels.M) return labels.M;
  if (gender === 'F' && labels.F) return labels.F;
  if (labels.N) return labels.N;
  if (labels.M && labels.F) return `${FSI}${labels.M}${PDI}${separator}${FSI}${labels.F}${PDI}`;
  return labels.M ?? labels.F ?? '';
}

/**
 * Resolve a graded relation. Uses an explicit form when the grade is listed;
 * otherwise stacks `prefix` on the deepest listed form below the grade.
 */
function gradedTerm(rule: GradedTerm, grade: number, gender: Gender, sep: string): string {
  const exact = rule.terms[String(grade)];
  if (exact) return pick(exact, gender, sep);

  const grades = Object.keys(rule.terms).map(Number);
  const below = grades.filter((g) => g < grade).sort((a, b) => a - b);
  const base = below.length ? below[below.length - 1] : Math.min(...grades);
  const steps = Math.max(grade - base, 0);
  return rule.prefix.repeat(steps) + pick(rule.terms[String(base)], gender, sep);
}

function cousin(
  rule: KinshipRules['cousin'],
  degree: number,
  removal: number,
  gender: Gender,
  sep: string,
): string {
  if (rule.style === 'romance') {
    const exact = rule.degree_terms[String(degree)];
    let base = exact
      ? pick(exact, gender, sep)
      : pick(rule.degree_fallback, gender, sep).replaceAll('{degree_ordinal}', String(degree + 1));
    if (removal > 0) {
      const plural = removal >= rule.removal_plural_from ? rule.removal_plural_suffix : '';
      base += rule.removal_suffix
        .replaceAll('{removal}', String(removal))
        .replaceAll('{plural}', plural);
    }
    return base;
  }
  // Ordinal systems (e.g. English "first cousin") are gender-neutral.
  const ordinal = rule.ordinals[String(degree)] ?? rule.ordinal_fallback.replaceAll('{degree}', String(degree));
  let base = rule.pattern.replaceAll('{ordinal}', ordinal);
  if (removal > 0) {
    base += ' ' + (rule.removal_terms[String(removal)] ?? rule.removal_fallback.replaceAll('{removal}', String(removal)));
  }
  return base;
}

function consanguineal(d: ConsanguinealDescriptor, rules: KinshipRules): string {
  const sep = rules.neutral_separator;
  switch (d.kind) {
    case 'self':
      return rules.self;
    case 'ancestor':
      return gradedTerm(rules.ancestor, d.generations, d.gender, sep);
    case 'descendant':
      return gradedTerm(rules.descendant, d.generations, d.gender, sep);
    case 'sibling':
      return pick(d.half ? rules.half_sibling : rules.sibling, d.gender, sep);
    case 'pibling':
      return gradedTerm(rules.pibling, d.distance, d.gender, sep);
    case 'nibling':
      return gradedTerm(rules.nibling, d.distance, d.gender, sep);
    case 'cousin':
      return cousin(rules.cousin, d.degree, d.removal, d.gender, sep);
  }
}

function step(core: StepCore, rules: KinshipRules): string {
  const listed = rules.step[core.kind][String(core.generations)];
  if (listed) return pick(listed, core.gender, rules.neutral_separator);
  return rules.step.pattern.replaceAll('{term}', consanguineal(core, rules));
}

/**
 * Render a kinship descriptor to a localized term.
 *
 * @param descriptor the topology of the relationship
 * @param rules      rules/<locale>.json of the language wanted
 */
export function renderKinship(descriptor: KinshipDescriptor, rules: KinshipRules): string {
  if (descriptor.kind === 'spouse') {
    return pick(rules.spouse, descriptor.gender, rules.neutral_separator);
  }
  if (descriptor.kind === 'in_law') {
    const core = consanguineal(descriptor.core, rules);
    return rules.in_law.pattern.replaceAll('{term}', core);
  }
  if (descriptor.kind === 'step') {
    return step(descriptor.core, rules);
  }
  return consanguineal(descriptor, rules);
}
