const FSI = '\u2068';
const PDI = '\u2069';
/** Pick a gendered form, falling back to a Bidi-isolated "M/F" neutral. */
function pick(labels, gender, separator) {
    if (gender === 'M' && labels.M)
        return labels.M;
    if (gender === 'F' && labels.F)
        return labels.F;
    if (labels.N)
        return labels.N;
    if (labels.M && labels.F)
        return `${FSI}${labels.M}${PDI}${separator}${FSI}${labels.F}${PDI}`;
    return labels.M ?? labels.F ?? '';
}
/**
 * Resolve a graded relation. Uses an explicit form when the grade is listed;
 * otherwise stacks `prefix` on the deepest listed form below the grade.
 */
function gradedTerm(rule, grade, gender, sep) {
    const exact = rule.terms[String(grade)];
    if (exact)
        return pick(exact, gender, sep);
    const grades = Object.keys(rule.terms).map(Number);
    const below = grades.filter((g) => g < grade).sort((a, b) => a - b);
    const base = below.length ? below[below.length - 1] : Math.min(...grades);
    const steps = Math.max(grade - base, 0);
    return rule.prefix.repeat(steps) + pick(rule.terms[String(base)], gender, sep);
}
/** `term` with its first letter in lower case, for compounds (German Adoptiv + Vater). */
function lowerFirst(term) {
    const i = term.search(/\p{L}/u);
    return i < 0 ? term : term.slice(0, i) + term[i].toLowerCase() + term.slice(i + 1);
}
/** `term` qualified as adoptive, with the pattern of `kind` if listed, else the general one. */
function adoptive(term, kind, gender, rules) {
    const pattern = pick(rules.adoptive[kind] ?? rules.adoptive.pattern, gender, '');
    return pattern.replaceAll('{term_lc}', lowerFirst(term)).replaceAll('{term}', term);
}
function cousin(d, rules) {
    const rule = rules.cousin;
    const sep = rules.neutral_separator;
    const { degree, removal, gender } = d;
    if (rule.style === 'romance') {
        const exact = rule.degree_terms[String(degree)];
        let base = exact
            ? pick(exact, gender, sep)
            : pick(rule.degree_fallback, gender, sep).replaceAll('{degree_ordinal}', String(degree + 1));
        if (d.adoptive)
            base = adoptive(base, 'cousin', gender, rules);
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
function consanguineal(d, rules) {
    const sep = rules.neutral_separator;
    if (d.kind === 'self')
        return rules.self;
    if (d.kind === 'cousin')
        return cousin(d, rules);
    if ((d.kind === 'ancestor' || d.kind === 'descendant' || d.kind === 'sibling') && d.foster) {
        return pick(rules.foster[d.kind], d.gender, sep);
    }
    let term;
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
function step(core, rules) {
    if (core.kind === 'sibling')
        return pick(rules.step.sibling, core.gender, rules.neutral_separator);
    const listed = rules.step[core.kind][String(core.generations)];
    if (listed)
        return pick(listed, core.gender, rules.neutral_separator);
    return rules.step.pattern.replaceAll('{term}', consanguineal(core, rules));
}
/**
 * Render a kinship descriptor to a localized term.
 *
 * @param descriptor the topology of the relationship
 * @param rules      rules/<locale>.json of the language wanted
 */
export function renderKinship(descriptor, rules) {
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
