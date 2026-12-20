# Kinship descriptor contract

`kinship_descriptors` (`src/cousinage/topology.py`) returns the
**descriptors** of every relationship of two people, nearest first, and
`kinship_descriptor` the nearest: the *topology* of a kinship relation, with no
language in it. A renderer names
it — `render` in Python, `renderKinship` in TypeScript — from the rules of
`src/cousinage/rules/<locale>.json`. An application can thus compute the
descriptor on a server and name it in the reader's language on the client.

`tests/test_render.py` and `ts/test/golden.test.ts` render every case of
`golden.json` with each renderer; `scripts/golden.py --write` rewrites the
golden from the rules.

## Gender

`"M"`, `"F"`, or `null` (unknown / unspecified).

## Descriptor shapes

```jsonc
{ "kind": "self" }

// status: "married" | "partner" | "engaged" | "former"
{ "kind": "spouse", "status": "married", "gender": "M" }

// 1 = parent, 2 = grandparent, 3 = great-grandparent, …
{ "kind": "ancestor",   "generations": 2, "gender": "F" }
// 1 = child, 2 = grandchild, …
{ "kind": "descendant", "generations": 1, "gender": "M" }

// birth_order (optional): "twin" | "older" | "younger", the subject's
{ "kind": "sibling", "gender": "F", "half": false, "birth_order": "twin" }

// distance 2 = aunt/uncle, 3 = grand-aunt/uncle, 4 = great-grand-…
{ "kind": "pibling", "distance": 2, "gender": "M" }
{ "kind": "nibling", "distance": 2, "gender": "F" }

// degree 1 = first cousin; removal 1 = once removed
{ "kind": "cousin", "degree": 1, "removal": 0, "gender": null }

// a relation that needs an adoption: any consanguineal kind
{ "kind": "ancestor", "generations": 2, "gender": "F", "adoptive": true }

// fostering: a parent (generations 1), a child (generations 1) or a sibling
{ "kind": "ancestor", "generations": 1, "gender": "F", "foster": true }

// a single affinal step wrapping a consanguineal core
{ "kind": "in_law", "gender": "M",
  "core": { "kind": "ancestor", "generations": 1, "gender": "M" } }

// a single affinal step through a line of descent: step-father, step-grandson…
{ "kind": "step", "gender": "M",
  "core": { "kind": "ancestor", "generations": 1, "gender": "M" } }

// the child of a parent's spouse
{ "kind": "step", "gender": "F", "core": { "kind": "sibling", "gender": "F" } }
```

`in_law.core` is any consanguineal descriptor (everything above except `spouse`,
`in_law`, `step` and fostering), adoptive or not. `step.core` is an `ancestor`,
a `descendant` or a `sibling`, never adoptive: the step relation names the
marriage. `adoptive`, `foster` and `birth_order` are absent rather than false.

## Graph

`KinGraph.add_parent(child, parent, filiation)` takes a filiation of `"birth"`
(the default), `"adoptive"` or `"foster"`. An adoption is walked like a birth
link; a relationship is `adoptive` when every path that gives it needs one (a
child adopted by its mother's husband is a full sibling of their children). A
birth link outranks an adoption of the same pair. Fostering is never walked: it
names a foster parent, a foster child, and a foster sibling — a foster child of
a parent of the other person, or a child of a foster parent of the other
person, with no parent in common.

`KinGraph.add_spouse(a, b, status)` takes a status of `"married"` (the
default), `"partner"`, `"engaged"` or `"former"`; a pair keeps its strongest
union, in that order. Only a marriage or a partnership makes in-laws and step
relatives: an engagement or a former union names the two partners only.

`KinGraph.set_birth(person, day)` records a day of birth, known to the day.
Siblings whose days of birth are both known carry a `birth_order`, `"twin"`
when they are less than two days apart.

## Mapping from the consanguineal coordinate

The topology follows every line from each person up to a common ancestor that
passes through no other common ancestor: a grandparent reached through a
shared parent adds nothing, while a descent through two lines (pedigree
collapse) gives one relationship per line. Each line gives a coordinate
`(up, down, shared_ancestors)`, where `up` is the *subject's* distance to the
common ancestor and `down` is the *other person's* distance; common ancestors
at the same coordinate (a couple, the two couples of double cousins) make one
relationship. The descriptor is derived as:

| Condition                     | Descriptor                                                        |
| ----------------------------- | ----------------------------------------------------------------- |
| `up == 0 and down == 0`       | `self`                                                            |
| `up == 0`                     | `ancestor`, `generations = down`                                  |
| `down == 0`                   | `descendant`, `generations = up`                                  |
| `up == 1 and down == 1`       | `sibling`, `half` (below)                                         |
| `up == 1` (and `down > 1`)    | `pibling`, `distance = down`                                      |
| `down == 1` (and `up > 1`)    | `nibling`, `distance = up`                                        |
| otherwise                     | `cousin`, `degree = min(up,down) - 1`, `removal = abs(up - down)` |

`half` is true only when both siblings have two recorded parents and share
exactly one: a sibling whose other parent is not recorded is a full sibling.

A single affinal hop through a marriage or a partnership (spouse-of-relative
or relative-of-spouse) wraps the resulting consanguineal descriptor. It is a
`step` when the hop runs through a line of descent — the subject is the spouse
of an ancestor of the other person (`core` = that ancestor's coordinate:
step-parent, step-grandparent…), or a descendant of the other person's spouse
(`core` = `descendant`: step-child, step-grandchild…) — and an `in_law`
otherwise (parent-in-law, child-in-law, sibling-in-law…). A step relation is
left out when the subject is that very ancestor or descendant by blood. A
child of a spouse of a parent of the other person, with no parent in common,
is a step-sibling.

## Order

The descriptors of two people are distinct and ordered by the number of edges
they span: a spouse or a parent 1, a sibling or a grandparent 2, an in-law or
a step relation one more than its core, a cousin of degree *d* and removal *r*
2(*d* + 1) + *r*. At equal span the order is: union, blood, fostering,
alliance, step-sibling. So a first cousin whose sister one married is first a
brother-in-law (3), then a first cousin (4).

## Side (optional)

`ancestor` (when `generations >= 2`), `pibling` and `cousin` may carry an
optional `side` of `"maternal"` or `"paternal"`:

```jsonc
{ "kind": "ancestor", "generations": 2, "gender": "F", "side": "maternal" } // mormor
{ "kind": "pibling", "distance": 2, "gender": "M", "side": "paternal" }     // father's brother
```

The qualifier is relative to the *other* person — "subject is other's maternal
X" — so it is the gender of the other person's parent on the path to the common
ancestor (`F` → maternal, `M` → paternal). It is **absent** when undeterminable:
no gender on the connecting parent, or an ambiguous path (e.g. consanguineous
unions). A direct parent (`generations == 1`), `descendant`, `sibling`,
`nibling`, `spouse`, `in_law`, `step` and fostering never carry a side. Renderers that do not
lexicalise the side simply ignore the field; the same goes for a sibling's
`birth_order` other than `"twin"`.

## Rendering

`render(descriptor, "fr")` and `renderKinship(descriptor, fr)` return the
localized string. Neutral forms built from masculine + feminine are wrapped in Unicode
Bidi isolates (FSI/PDI) for RTL safety. The morphology rules live in
`src/cousinage/rules/<locale>.json`: the graded relations (ancestor, descendant,
pibling, nibling) use a `terms` map keyed by generation/distance plus a single
`prefix` morpheme stacked beyond the deepest listed term, so an irregular
language lists more words rather than expressing a rule. See `docs/TRANSLATING.md`
for the schema and for the one rule-based relation, `cousin`.
