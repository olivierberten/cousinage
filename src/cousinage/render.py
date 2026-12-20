"""Kinship term rendering.

Turns a descriptor of :mod:`cousinage.topology` into a localized, gendered term
with the morphology rules of ``rules/<locale>.json``. The TypeScript renderer
(``ts/render.ts``) reads the same rules and renders the same terms; both are
held to ``contract/golden.json``.

Neutral forms built by joining a masculine and a feminine form wrap each in
Unicode Bidi isolates (FSI U+2068 / PDI U+2069), so that mixed-direction
scripts do not reorder them.
"""

from __future__ import annotations

import json
from functools import cache
from importlib.resources import files
from typing import Any

from cousinage.topology import UNION_STATUSES

FSI, PDI = "\u2068", "\u2069"

#: The locales whose rules ship with the library.
LOCALES = ("de", "en", "es", "fr", "nl")

Rules = dict[str, Any]
Descriptor = dict[str, Any]


@cache
def rules(locale: str) -> Rules:
    """The morphology rules of ``locale``, one of :data:`LOCALES`."""
    if locale not in LOCALES:
        raise ValueError(f"no kinship rules for locale {locale!r}")
    return json.loads(files("cousinage").joinpath("rules", f"{locale}.json").read_text("utf-8"))


def _pick(labels: dict[str, str], gender: str | None, sep: str) -> str:
    if gender == "M" and labels.get("M"):
        return labels["M"]
    if gender == "F" and labels.get("F"):
        return labels["F"]
    if labels.get("N"):
        return labels["N"]
    if labels.get("M") and labels.get("F"):
        return f"{FSI}{labels['M']}{PDI}{sep}{FSI}{labels['F']}{PDI}"
    return labels.get("M") or labels.get("F") or ""


def _graded(rule: dict[str, Any], grade: int, gender: str | None, sep: str) -> str:
    """An explicit form when the grade is listed, else ``prefix`` stacked on the deepest one below."""
    terms = rule["terms"]
    if str(grade) in terms:
        return _pick(terms[str(grade)], gender, sep)
    grades = [int(g) for g in terms]
    below = sorted(g for g in grades if g < grade)
    base = below[-1] if below else min(grades)
    return rule["prefix"] * max(grade - base, 0) + _pick(terms[str(base)], gender, sep)


def _lower_first(term: str) -> str:
    """``term`` with its first letter in lower case, for compounds (German
    *Adoptiv* + *Vater* → *Adoptivvater*)."""
    for i, ch in enumerate(term):
        if ch.isalpha():
            return term[:i] + ch.lower() + term[i + 1 :]
    return term


def _adoptive(term: str, kind: str, gender: str | None, r: Rules) -> str:
    """``term`` qualified as adoptive, with the pattern of ``kind`` if the
    language lists one, else the general pattern."""
    rule = r["adoptive"]
    pattern = _pick(rule.get(kind) or rule["pattern"], gender, "")
    return pattern.replace("{term_lc}", _lower_first(term)).replace("{term}", term)


def _cousin(d: Descriptor, r: Rules) -> str:
    rule = r["cousin"]
    sep = r["neutral_separator"]
    degree, removal, gender = d["degree"], d["removal"], d["gender"]
    if rule["style"] == "romance":
        exact = rule["degree_terms"].get(str(degree))
        if exact:
            base = _pick(exact, gender, sep)
        else:
            base = _pick(rule["degree_fallback"], gender, sep).replace("{degree_ordinal}", str(degree + 1))
        if d.get("adoptive"):
            base = _adoptive(base, "cousin", gender, r)
        if removal:
            plural = rule["removal_plural_suffix"] if removal >= rule["removal_plural_from"] else ""
            base += rule["removal_suffix"].replace("{removal}", str(removal)).replace("{plural}", plural)
        return base
    # Ordinal systems (English "first cousin") are gender-neutral.
    ordinal = rule["ordinals"].get(str(degree)) or rule["ordinal_fallback"].replace("{degree}", str(degree))
    base = rule["pattern"].replace("{ordinal}", ordinal)
    if removal:
        removed = rule["removal_terms"].get(str(removal)) or rule["removal_fallback"].replace("{removal}", str(removal))
        base += " " + removed
    if d.get("adoptive"):
        base = _adoptive(base, "cousin", gender, r)
    return base


def _consanguineal(d: Descriptor, r: Rules) -> str:
    sep = r["neutral_separator"]
    kind = d["kind"]
    if kind == "self":
        return str(r["self"])
    if kind == "cousin":
        return _cousin(d, r)
    if d.get("foster"):
        return _pick(r["foster"][kind], d["gender"], sep)
    if kind in ("ancestor", "descendant"):
        term = _graded(r[kind], d["generations"], d["gender"], sep)
    elif kind == "sibling":
        if d.get("birth_order") == "twin":
            term = _pick(r["twin"], d["gender"], sep)
        else:
            term = _pick(r["half_sibling"] if d["half"] else r["sibling"], d["gender"], sep)
    elif kind in ("pibling", "nibling"):
        term = _graded(r[kind], d["distance"], d["gender"], sep)
    else:
        raise ValueError(f"not a consanguineal descriptor: {kind!r}")
    return _adoptive(term, kind, d["gender"], r) if d.get("adoptive") else term


def _step(core: Descriptor, r: Rules) -> str:
    if core["kind"] == "sibling":
        return _pick(r["step"]["sibling"], core["gender"], r["neutral_separator"])
    listed = r["step"][core["kind"]].get(str(core["generations"]))
    if listed:
        return _pick(listed, core["gender"], r["neutral_separator"])
    return str(r["step"]["pattern"]).replace("{term}", _consanguineal(core, r))


def render(descriptor: Descriptor, rules_or_locale: Rules | str) -> str:
    """The term naming ``descriptor``, with the given rules or those of a locale."""
    r = rules(rules_or_locale) if isinstance(rules_or_locale, str) else rules_or_locale
    kind = descriptor["kind"]
    if kind == "spouse":
        return _pick(r["spouse"][descriptor["status"]], descriptor["gender"], r["neutral_separator"])
    if kind == "in_law":
        return str(r["in_law"]["pattern"]).replace("{term}", _consanguineal(descriptor["core"], r))
    if kind == "step":
        return _step(descriptor["core"], r)
    return _consanguineal(descriptor, r)


# ── Validation ──────────────────────────────────────────────────────────────

_COUSIN_FIELDS = {
    "romance": {
        "style",
        "degree_terms",
        "degree_fallback",
        "removal_suffix",
        "removal_plural_from",
        "removal_plural_suffix",
    },
    "ordinal": {"style", "ordinals", "ordinal_fallback", "pattern", "removal_terms", "removal_fallback"},
}
#: The relations fostering names.
_FOSTERED = ("ancestor", "descendant", "sibling")
#: The keys of the adoptive rule: the general pattern, and one per kind.
_ADOPTIVE_KEYS = ("pattern", "ancestor", "descendant", "sibling", "pibling", "nibling", "cousin")
#: The grade each graded relation must list at least.
_GRADED = {"ancestor": 1, "descendant": 1, "pibling": 2, "nibling": 2}


def _gendered(value: object) -> bool:
    return isinstance(value, dict) and any(value.get(k) for k in ("M", "F", "N"))


def validate(r: Rules) -> list[str]:
    """The problems of a set of rules, empty when it is well formed.

    The depth of the graded relations is free: a language lists as many grades
    as it needs. Only their shape and the fields each cousin style reads are
    checked.
    """
    problems: list[str] = []
    for key in ("self", "neutral_separator"):
        if not isinstance(r.get(key), str):
            problems.append(f"{key} must be a string")
    for key in ("sibling", "half_sibling", "twin"):
        if not _gendered(r.get(key)):
            problems.append(f"{key} must have at least one of M/F/N")
    spouse = r.get("spouse", {})
    problems += [f"spouse.{s} must have at least one of M/F/N" for s in UNION_STATUSES if not _gendered(spouse.get(s))]
    foster = r.get("foster", {})
    problems += [f"foster.{k} must have at least one of M/F/N" for k in _FOSTERED if not _gendered(foster.get(k))]
    adoptive = r.get("adoptive", {})
    for key, pattern in adoptive.items():
        if key not in _ADOPTIVE_KEYS:
            problems.append(f"adoptive.{key} is not one of {list(_ADOPTIVE_KEYS)}")
        elif not _gendered(pattern) or not all("{term" in str(v) for v in pattern.values()):
            problems.append(f"adoptive.{key} must have M/F/N patterns containing '{{term}}' or '{{term_lc}}'")
    if "pattern" not in adoptive:
        problems.append("adoptive.pattern is missing")
    if "{term}" not in str(r.get("in_law", {}).get("pattern", "")):
        problems.append("in_law.pattern must contain '{term}'")
    step = r.get("step", {})
    if "{term}" not in str(step.get("pattern", "")):
        problems.append("step.pattern must contain '{term}'")
    if not _gendered(step.get("sibling")):
        problems.append("step.sibling must have at least one of M/F/N")
    for line in ("ancestor", "descendant"):
        forms = step.get(line)
        if not isinstance(forms, dict) or not all(g.isdigit() for g in forms):
            problems.append(f"step.{line} must be an object keyed by generation")
            continue
        problems += [f"step.{line}.{g} must have at least one of M/F/N" for g, f in forms.items() if not _gendered(f)]
    for rel, min_grade in _GRADED.items():
        node = r.get(rel, {})
        terms = node.get("terms")
        if not isinstance(terms, dict) or not terms:
            problems.append(f"{rel}.terms must be a non-empty object")
            continue
        if not isinstance(node.get("prefix"), str):
            problems.append(f"{rel}.prefix must be a string")
        if not all(g.isdigit() for g in terms):
            problems.append(f"{rel}.terms keys must be integers")
        elif str(min_grade) not in terms:
            problems.append(f"{rel}.terms must list grade {min_grade}")
        problems += [f"{rel}.terms.{g} must have at least one of M/F/N" for g, f in terms.items() if not _gendered(f)]
    cousin = r.get("cousin", {})
    style = cousin.get("style")
    if style not in _COUSIN_FIELDS:
        problems.append(f"cousin.style must be one of {sorted(_COUSIN_FIELDS)}, got {style!r}")
    else:
        problems += [f"cousin (style={style}) missing field: {f}" for f in sorted(_COUSIN_FIELDS[style] - set(cousin))]
        if style == "romance":
            degree_terms = cousin.get("degree_terms")
            if not isinstance(degree_terms, dict) or not degree_terms:
                problems.append("cousin.degree_terms must be a non-empty object")
            else:
                if not all(str(d).isdigit() for d in degree_terms):
                    problems.append("cousin.degree_terms keys must be integers")
                problems += [
                    f"cousin.degree_terms.{d} must have a M/F/N form"
                    for d, f in degree_terms.items()
                    if not _gendered(f)
                ]
            if not _gendered(cousin.get("degree_fallback")):
                problems.append("cousin.degree_fallback must have a M/F/N form")
    return problems
