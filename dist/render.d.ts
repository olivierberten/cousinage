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
import type { GenderedLabels, KinshipDescriptor, UnionStatus } from './types.js';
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
type AdoptiveRule = {
    pattern: GenderedLabels;
} & Partial<Record<'ancestor' | 'descendant' | 'sibling' | 'pibling' | 'nibling' | 'cousin', GenderedLabels>>;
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
    in_law: {
        pattern: string;
    };
    adoptive: AdoptiveRule;
    foster: Record<'ancestor' | 'descendant' | 'sibling', GenderedLabels>;
    step: StepRule;
}
/**
 * Render a kinship descriptor to a localized term.
 *
 * @param descriptor the topology of the relationship
 * @param rules      rules/<locale>.json of the language wanted
 */
export declare function renderKinship(descriptor: KinshipDescriptor, rules: KinshipRules): string;
export {};
