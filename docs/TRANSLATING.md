# Translating cousinage

A language is one file, `src/cousinage/rules/<locale>.json`, added to
`LOCALES` in `src/cousinage/render.py` and to the tests' locales
(`ts/test/golden.test.ts`); then `python scripts/golden.py --write` freezes its
terms in the golden snapshot, to be read over.

## Kinship morphology

Kinship terms are *generated* from a topological descriptor (parent vs
grandparent, aunt at distance 2 vs 3, cousin of some degree and removal — see
`contract/descriptor.md`). The rules file holds what the generator uses. Most of it is ordinary gendered word lists:

```jsonc
"spouse": {                 // one entry per union status
  "married": { "M": "mari", "F": "épouse", "N": "conjoint" },
  "partner": { "M": "compagnon", "F": "compagne", "N": "compagnon/compagne" },
  "engaged": { "M": "fiancé", "F": "fiancée", "N": "fiancé/fiancée" },
  "former":  { "M": "ex-mari", "F": "ex-épouse", "N": "ex-conjoint" }
},
"sibling":     { "M": "frère", "F": "sœur", "N": "frère/sœur" },
"half_sibling":{ "M": "demi-frère", "F": "demi-sœur", "N": "demi-frère/demi-sœur" },
"twin":        { "M": "frère jumeau", "F": "sœur jumelle", "N": "jumeau/jumelle" },
"in_law":      { "pattern": "{term} par alliance" },  // {term} = the base relation
"foster": {                 // fostering names the direct link only
  "ancestor":   { "M": "père d'accueil", "F": "mère d'accueil", "N": "parent d'accueil" },
  "descendant": { "M": "fils accueilli", "F": "fille accueillie", "N": "enfant accueilli" },
  "sibling":    { "M": "frère d'accueil", "F": "sœur d'accueil", "N": "frère/sœur d'accueil" }
}
```

`adoptive` qualifies any blood relation that needs an adoption. It holds
gendered *patterns*: `pattern` for every kind, and optionally one per kind
(`ancestor`, `descendant`, `sibling`, `pibling`, `nibling`, `cousin`) where the
word changes. `{term}` is the relation's term; `{term_lc}` is the same with its
first letter in lower case, for languages that make a compound:

```jsonc
"adoptive": { "pattern": { "M": "{term} adoptif", "F": "{term} adoptive", "N": "{term} adoptif" } }
// English: adoptive father, but adopted son
"adoptive": { "pattern": { "N": "adoptive {term}" }, "descendant": { "N": "adopted {term}" } }
// German: Adoptiv + Vater = Adoptivvater
"adoptive": { "pattern": { "N": "Adoptiv{term_lc}" } }
```

A cousin's removal comes after the qualifier (*cousine germaine adoptive (1
génération d'écart)*).

`step` names the spouse of an ancestor (step-parent, step-grandparent…), a
descendant of a spouse (step-child…) and the child of a parent's spouse
(`sibling`, step-sibling). List the words your language has, keyed by
generation; a generation not listed is the ancestor or descendant term wrapped
in `pattern`:

```jsonc
"step": {
  "ancestor":   { "1": { "M": "beau-père", "F": "belle-mère", "N": "beau-parent" } },
  "descendant": { "1": { "M": "beau-fils", "F": "belle-fille", "N": "beau-fils/belle-fille" } },
  "sibling":    { "M": "quasi-frère", "F": "quasi-sœur", "N": "quasi-frère/quasi-sœur" },
  "pattern": "{term} par alliance"   // generation 2 = grand-père par alliance
}
```

English lists generation 1 (*stepfather*) and wraps the rest (`"step-{term}"`,
*step-grandfather*); German and Dutch list two generations, their compounds
(*Stiefgroßvater*, *stiefgrootvader*) not being a plain prefix of the term.

### Graded relations: a list of words plus one prefix

`ancestor`, `descendant`, `pibling` (aunt/uncle) and `nibling` (niece/nephew)
share one shape: a **`terms`** map keyed by *grade* — generation for
ancestor/descendant (1 = parent, 2 = grandparent…), distance for
pibling/nibling (2 = aunt/uncle, 3 = grand-aunt/uncle…) — and a single
**`prefix`** morpheme stacked once per grade *beyond the deepest word you list*:

```jsonc
"ancestor": {
  "terms": {
    "1": { "M": "père", "F": "mère", "N": "parent" },
    "2": { "M": "grand-père", "F": "grand-mère", "N": "grand-parent" }
  },
  "prefix": "arrière-"     // gen 3 = arrière- + grand-père, gen 4 = arrière-arrière-…
},
"pibling": {
  "terms": {
    "2": { "M": "oncle", "F": "tante", "N": "oncle/tante" },
    "3": { "M": "grand-oncle", "F": "grand-tante", "N": "grand-oncle/tante" }
  },
  "prefix": "arrière-"     // distance 4 = arrière- + grand-oncle
}
```

So you have two ways to name a grade, and you can mix them freely:

- **List the word** under `terms` — use this whenever the form is irregular.
- **Let the prefix build it** — for grades past your deepest listed word, the
  generator stacks `prefix` on that deepest word.

This is the key point for translators: **if your language is irregular, just
list more words.** You never have to express a rule.

**German (`de`)** — *Ur-* stacks regularly, so two words plus a prefix suffice;
cousins are named by degree (romance style):

```jsonc
"ancestor": {
  "terms": {
    "1": { "M": "Vater", "F": "Mutter", "N": "Elternteil" },
    "2": { "M": "Großvater", "F": "Großmutter", "N": "Großelternteil" }
  },
  "prefix": "Ur"          // Urgroßvater, Urur­großvater, …
}
```

**Dutch (`nl`)** — deep ancestors are *suppletive* (the prefix changes:
overgrootvader → betovergrootvader), so there is no regular morpheme. Just list
each grade explicitly; `prefix` only covers anything past your last word:

```jsonc
"ancestor": {
  "terms": {
    "1": { "M": "vader", "F": "moeder", "N": "ouder" },
    "2": { "M": "grootvader", "F": "grootmoeder", "N": "grootouder" },
    "3": { "M": "overgrootvader", "F": "overgrootmoeder", "N": "overgrootouder" },
    "4": { "M": "betovergrootvader", "F": "betovergrootmoeder", "N": "betovergrootouder" }
  },
  "prefix": "oud"         // gen 5 = oud + betovergrootvader; rarely reached
}
```

`validate` (`src/cousinage/render.py`) requires `terms` to list at least grade 1 for ancestor/descendant
and grade 2 for pibling/nibling, plus a string `prefix`. List as many more as
your language needs — extra grades are expected and not flagged.

### Cousins are the one place a rule, not a list, is used

Cousins span a degree × removal grid that is *regular* in most languages, so
listing every cell would be tedious; instead `cousin` has a **`style`** that
selects a small pattern:

- `"style": "romance"` (French) — gendered terms keyed by degree: *cousin
  germain* / *cousine germaine*, *cousin issu de germain* / *cousine issue de
  germain*, then a `degree_fallback` (*cousin·e au Nᵉ degré*), with an *(N
  générations d'écart)* suffix for removal. `degree_terms` values and
  `degree_fallback` are `{ "M": …, "F": …, "N": … }` objects, the same shape as
  every other gendered term. `removal_suffix`'s `{plural}` slot is filled with
  `removal_plural_suffix` once `removal` reaches `removal_plural_from`
  (French/Dutch *"s"*; German *"en"*, so *Generation* → *Generationen*), and is
  empty below that threshold:

  ```jsonc
  "cousin": {
    "style": "romance",
    "degree_terms": {
      "1": { "M": "cousin germain", "F": "cousine germaine", "N": "cousin germain/cousine germaine" }
    },
    "degree_fallback": { "M": "cousin au {degree_ordinal}e degré", "F": "cousine au {degree_ordinal}e degré", "N": "cousin·e au {degree_ordinal}e degré" },
    "removal_suffix": " ({removal} génération{plural} d'écart)",
    "removal_plural_from": 2,
    "removal_plural_suffix": "s"
  }
  ```
- `"style": "ordinal"` (English) — *first/second/… cousin*, with *once/twice
  removed*. English does not gender the cousin term, so this style is
  gender-neutral (no M/F/N).

Pick the closer style and fill its fields; `validate` checks the fields the
style requires. If no style fits your language, open an issue — adding a style
is a few lines in `ts/render.ts` and `src/cousinage/render.py`, and is the only
situation where translating touches code.
