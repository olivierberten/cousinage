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
function cousin(rule, degree, removal, gender, sep) {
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
function consanguineal(d, rules) {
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
function step(core, rules) {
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
