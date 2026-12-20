#!/usr/bin/env python3
"""Render every case of the golden snapshot and compare it, or rewrite it.

The snapshot, ``contract/golden.json``, pins the term of every coordinate up to
six generations, every in-law and step relation, in every gender and locale.
Its keys:

- ``spouse|<loc>|<gender>``
- ``consang|<loc>|<up>|<down>|<shared parents>|<gender>`` (``shared`` 1 = half)
- ``inlaw|<loc>|<up>|<down>|<gender>``
- ``step|<loc>|<ancestor or descendant>|<generations>|<gender>``

``<gender>`` is ``M``, ``F`` or ``_`` (unknown). Run from the repository root:

    python scripts/golden.py [--write]
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from cousinage.render import LOCALES, render, rules  # noqa: E402

GOLDEN = ROOT / "contract" / "golden.json"


def from_coordinate(up: int, down: int, half: bool, gender: str | None) -> dict:
    """The descriptor of a consanguineal coordinate, as the topology maps it."""
    if up == 0 and down == 0:
        return {"kind": "self"}
    if up == 0:
        return {"kind": "ancestor", "generations": down, "gender": gender}
    if down == 0:
        return {"kind": "descendant", "generations": up, "gender": gender}
    if up == 1 and down == 1:
        return {"kind": "sibling", "half": half, "gender": gender}
    if up == 1:
        return {"kind": "pibling", "distance": down, "gender": gender}
    if down == 1:
        return {"kind": "nibling", "distance": up, "gender": gender}
    return {"kind": "cousin", "degree": min(up, down) - 1, "removal": abs(up - down), "gender": gender}


def expected() -> dict[str, str]:
    """Every case of the snapshot, rendered from the rules as they stand."""
    out: dict[str, str] = {}
    for loc in LOCALES:
        r = rules(loc)
        for gender in ("M", "F", None):
            g = gender or "_"
            out[f"spouse|{loc}|{g}"] = render({"kind": "spouse", "gender": gender}, r)
            for up in range(0, 7):
                for down in range(0, 7):
                    for shared in (1, 2):
                        if up == 0 and down == 0:
                            continue
                        out[f"consang|{loc}|{up}|{down}|{shared}|{g}"] = render(
                            from_coordinate(up, down, shared == 1, gender), r
                        )
            for up, down in [(1, 1), (0, 1), (1, 0), (2, 2), (1, 2), (2, 1), (0, 2)]:
                core = from_coordinate(up, down, False, gender)
                out[f"inlaw|{loc}|{up}|{down}|{g}"] = render({"kind": "in_law", "core": core, "gender": gender}, r)
            for line in ("ancestor", "descendant"):
                for generations in range(1, 5):
                    core = {"kind": line, "generations": generations, "gender": gender}
                    out[f"step|{loc}|{line}|{generations}|{g}"] = render(
                        {"kind": "step", "core": core, "gender": gender}, r
                    )
    return out


def main() -> int:
    cases = expected()
    if "--write" in sys.argv:
        GOLDEN.write_text(json.dumps(cases, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"wrote {len(cases)} cases to {GOLDEN}")
        return 0
    golden = json.loads(GOLDEN.read_text(encoding="utf-8"))
    wrong = [k for k in sorted(set(cases) | set(golden)) if cases.get(k) != golden.get(k)]
    for key in wrong[:20]:
        print(f"{key}: {cases.get(key)!r} != golden {golden.get(key)!r}")
    print(f"{len(cases)} cases, {len(wrong)} differing")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
