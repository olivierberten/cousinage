# Kinship descriptor contract

`kinship_descriptor` (`src/cousinage/topology.py`) returns a **descriptor**:
the *topology* of a kinship relation, with no language in it. A renderer names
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

{ "kind": "spouse", "gender": "M" }

// 1 = parent, 2 = grandparent, 3 = great-grandparent, …
{ "kind": "ancestor",   "generations": 2, "gender": "F" }
// 1 = child, 2 = grandchild, …
{ "kind": "descendant", "generations": 1, "gender": "M" }

{ "kind": "sibling", "gender": "F", "half": false }

// distance 2 = aunt/uncle, 3 = grand-aunt/uncle, 4 = great-grand-…
{ "kind": "pibling", "distance": 2, "gender": "M" }
{ "kind": "nibling", "distance": 2, "gender": "F" }

// degree 1 = first cousin; removal 1 = once removed
{ "kind": "cousin", "degree": 1, "removal": 0, "gender": null }

// a single affinal step wrapping a consanguineal core
{ "kind": "in_law", "gender": "M",
  "core": { "kind": "ancestor", "generations": 1, "gender": "M" } }

// a single affinal step through a line of descent: step-father, step-grandson…
{ "kind": "step", "gender": "M",
  "core": { "kind": "ancestor", "generations": 1, "gender": "M" } }
```

`in_law.core` is any consanguineal descriptor (everything above except `spouse`,
`in_law` and `step`). `step.core` is an `ancestor` or a `descendant`.

## Mapping from the consanguineal coordinate

The topology computes a coordinate `(up, down, shared_ancestors)` relative to the
nearest common ancestor, where `up` is the *subject's* distance to that ancestor
and `down` is the *other person's* distance. The descriptor is derived as:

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

A single affinal hop (spouse-of-relative or relative-of-spouse) wraps the
resulting consanguineal descriptor. It is a `step` when the hop runs through a
line of descent — the subject is the spouse of an ancestor of the other person
(`core` = that ancestor's coordinate: step-parent, step-grandparent…), or a
descendant of the other person's spouse (`core` = `descendant`: step-child,
step-grandchild…) — and an `in_law` otherwise (parent-in-law, child-in-law,
sibling-in-law…).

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
`nibling`, `spouse`, `in_law` and `step` never carry a side. Renderers that do not
lexicalise the side simply ignore the field.

## Rendering

`render(descriptor, "fr")` and `renderKinship(descriptor, fr)` return the
localized string. Neutral forms built from masculine + feminine are wrapped in Unicode
Bidi isolates (FSI/PDI) for RTL safety. The morphology rules live in
`src/cousinage/rules/<locale>.json`: the graded relations (ancestor, descendant,
pibling, nibling) use a `terms` map keyed by generation/distance plus a single
`prefix` morpheme stacked beyond the deepest listed term, so an irregular
language lists more words rather than expressing a rule. See `docs/TRANSLATING.md`
for the schema and for the one rule-based relation, `cousin`.
