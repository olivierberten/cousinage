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
  UnionStatus,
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
  /** The child of a parent's spouse. */
  sibling: GenderedLabels;
  /** `{term}` = the ancestor or descendant term of the same generation. */
  pattern: string;
}
/**
 * Adoptive relations: gendered patterns wrapping the term, a general one and
 * optionally one per kind. `{term}` is the term, `{term_lc}` the term with its
 * first letter in lower case (German "Adoptiv{term_lc}").
 */
type AdoptiveRule = { pattern: GenderedLabels } & Partial<
  Record<'ancestor' | 'descendant' | 'sibling' | 'pibling' | 'nibling' | 'cousin', GenderedLabels>
>;
export interface KinshipRules {
  self: string;
  neutral_separator: string;
  spouse: Record<UnionStatus, GenderedLabels>;
  sibling: GenderedLabels;
  half_sibling: GenderedLabels;
  twin: GenderedLabels;
  ancestor: GradedTerm;
  descendant: GradedTerm;
  pibling: GradedTerm;
  nibling: GradedTerm;
  cousin: CousinRuleRomance | CousinRuleOrdinal;
  in_law: { pattern: string };
  adoptive: AdoptiveRule;
  foster: Record<'ancestor' | 'descendant' | 'sibling', GenderedLabels>;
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

/** `term` with its first letter in lower case, for compounds (German Adoptiv + Vater). */
function lowerFirst(term: string): string {
  const i = term.search(/\p{L}/u);
  return i < 0 ? term : term.slice(0, i) + term[i].toLowerCase() + term.slice(i + 1);
}

/** `term` qualified as adoptive, with the pattern of `kind` if listed, else the general one. */
function adoptive(term: string, kind: keyof AdoptiveRule, gender: Gender, rules: KinshipRules): string {
  const pattern = pick(rules.adoptive[kind] ?? rules.adoptive.pattern, gender, '');
  return pattern.replaceAll('{term_lc}', lowerFirst(term)).replaceAll('{term}', term);
}

function cousin(
  d: Extract<ConsanguinealDescriptor, { kind: 'cousin' }>,
  rules: KinshipRules,
): string {
  const rule = rules.cousin;
  const sep = rules.neutral_separator;
  const { degree, removal, gender } = d;
  if (rule.style === 'romance') {
    const exact = rule.degree_terms[String(degree)];
    let base = exact
      ? pick(exact, gender, sep)
      : pick(rule.degree_fallback, gender, sep).replaceAll('{degree_ordinal}', String(degree + 1));
    if (d.adoptive) base = adoptive(base, 'cousin', gender, rules);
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
  return d.adoptive ? adoptive(base, 'cousin', gender, rules) : base;
}

function consanguineal(d: ConsanguinealDescriptor, rules: KinshipRules): string {
  const sep = rules.neutral_separator;
  if (d.kind === 'self') return rules.self;
  if (d.kind === 'cousin') return cousin(d, rules);
  if ((d.kind === 'ancestor' || d.kind === 'descendant' || d.kind === 'sibling') && d.foster) {
    return pick(rules.foster[d.kind], d.gender, sep);
  }
  let term: string;
  switch (d.kind) {
    case 'ancestor':
      term = gradedTerm(rules.ancestor, d.generations, d.gender, sep);
      break;
    case 'descendant':
      term = gradedTerm(rules.descendant, d.generations, d.gender, sep);
      break;
    case 'sibling':
      term =
        d.birth_order === 'twin'
          ? pick(rules.twin, d.gender, sep)
          : pick(d.half ? rules.half_sibling : rules.sibling, d.gender, sep);
      break;
    case 'pibling':
      term = gradedTerm(rules.pibling, d.distance, d.gender, sep);
      break;
    case 'nibling':
      term = gradedTerm(rules.nibling, d.distance, d.gender, sep);
      break;
  }
  return d.adoptive ? adoptive(term, d.kind, d.gender, rules) : term;
}

function step(core: StepCore, rules: KinshipRules): string {
  if (core.kind === 'sibling') return pick(rules.step.sibling, core.gender, rules.neutral_separator);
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
    return pick(rules.spouse[descriptor.status], descriptor.gender, rules.neutral_separator);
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
