# cousinage

How two people of a family tree are related, and the term naming it in
German, English, Spanish, French and Dutch.

The topology, in Python, reads a graph of parents and spouses and describes a
relationship as a descriptor with no language in it. A renderer, in Python or
in TypeScript, names that descriptor from the rules of a language. An
application can compute the descriptor on its server and name it on its client,
in the reader's language.

```python
from cousinage import KinGraph, kinship_descriptor, render

family = KinGraph()
family.add_parent("Leo", "Mia")
family.add_parent("Mia", "Gina")
family.add_parent("Ana", "Gina")
family.add_spouse("Mia", "Stan")

kinship_descriptor(family, "Ana", "Leo", subject_gender="F")
# {"kind": "pibling", "distance": 2, "gender": "F"}
render({"kind": "pibling", "distance": 2, "gender": "F"}, "fr")   # "tante"

d = kinship_descriptor(family, "Stan", "Leo", subject_gender="M")
# {"kind": "step", "core": {"kind": "ancestor", "generations": 1, "gender": "M"}, "gender": "M"}
render(d, "en")   # "stepfather"
```

```ts
import { renderKinship } from 'cousinage';
import fr from 'cousinage/rules/fr.json';

renderKinship({ kind: 'cousin', degree: 1, removal: 1, gender: 'F' }, fr);
// "cousine germaine (1 génération d'écart)"
```

## What it names

- The blood relations up to the nearest common ancestor: parents and
  children at any generation, siblings and half-siblings, aunts and uncles,
  nieces and nephews, cousins of any degree and removal.
- One step through a marriage: spouse, step-parents and step-children at any
  generation, in-laws (parents-, children-, siblings-in-law…).
- The maternal or paternal side of grandparents, aunts and uncles, cousins,
  when the genders of the people between are known, for the languages that
  name it. None of the five does yet.

A half-sibling is named only when both people have two recorded parents and
share exactly one. A relationship needing two steps through marriages (a
step-sibling, the parents of two spouses) has no descriptor.

The descriptor and its shapes: [contract/descriptor.md](contract/descriptor.md).
Adding a language: [docs/TRANSLATING.md](docs/TRANSLATING.md).

## Installation

```
pip install "cousinage @ git+https://github.com/olivierberten/cousinage"
npm install github:olivierberten/cousinage
```

The Python package has no dependency. The TypeScript build is committed in
`dist/`, so that the git dependency installs without building.

## Tests

`contract/golden.json` pins the term of every coordinate up to six
generations, every in-law and step relation, in every gender and locale: 1680
cases. Both renderers are held to it.

```
pytest                      # topology, Python renderer, rules
python scripts/golden.py    # the golden against the rules (--write rewrites it)
npm run build && npm test   # TypeScript renderer
```

## Licence

MIT.
