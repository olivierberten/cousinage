#!/usr/bin/env python3
"""Render every case of the golden snapshot and compare it, or rewrite it.

The snapshot, ``contract/golden.json``, pins the term of every coordinate up to
six generations, every union status, adoptive and foster relation, twin,
in-law and step relation, in every gender and locale. It is a list of cases
``{"locale", "descriptor", "term"}``, which each renderer renders and compares.

Run from the repository root:

    python scripts/golden.py [--write]
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from cousinage.render import LOCALES, render, rules  # noqa: E402
from cousinage.topology import UNION_STATUSES  # noqa: E402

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


def descriptors() -> list[dict]:
    """Every descriptor the snapshot pins, in one locale."""
    out: list[dict] = []
    for gender in ("M", "F", None):
        out += [{"kind": "spouse", "status": status, "gender": gender} for status in UNION_STATUSES]
        for up in range(0, 7):
            for down in range(0, 7):
                if up == 0 and down == 0:
                    continue
                for half in (False, True):
                    out.append(from_coordinate(up, down, half, gender))
                if up <= 4 and down <= 4:
                    out.append({**from_coordinate(up, down, False, gender), "adoptive": True})
        for kind in ("ancestor", "descendant"):
            out.append({"kind": kind, "generations": 1, "gender": gender, "foster": True})
        out.append({"kind": "sibling", "half": False, "gender": gender, "foster": True})
        for half in (False, True):
            twin = {"kind": "sibling", "half": half, "gender": gender, "birth_order": "twin"}
            out += [twin, {**twin, "adoptive": True}]
        out.append({"kind": "sibling", "half": False, "gender": gender, "birth_order": "older"})
        for up, down in [(1, 1), (0, 1), (1, 0), (2, 2), (1, 2), (2, 1), (0, 2)]:
            core = from_coordinate(up, down, False, gender)
            out.append({"kind": "in_law", "core": core, "gender": gender})
            out.append({"kind": "in_law", "core": {**core, "adoptive": True}, "gender": gender})
        for line in ("ancestor", "descendant"):
            for generations in range(1, 5):
                core = {"kind": line, "generations": generations, "gender": gender}
                out.append({"kind": "step", "core": core, "gender": gender})
        out.append({"kind": "step", "core": {"kind": "sibling", "gender": gender}, "gender": gender})
    distinct: list[dict] = []
    for d in out:
        if d not in distinct:
            distinct.append(d)
    return distinct


def expected() -> list[dict]:
    """Every case of the snapshot, rendered from the rules as they stand."""
    return [{"locale": loc, "descriptor": d, "term": render(d, rules(loc))} for loc in LOCALES for d in descriptors()]


def _key(case: dict) -> str:
    return case["locale"] + " " + json.dumps(case["descriptor"], sort_keys=True)


def main() -> int:
    cases = expected()
    if "--write" in sys.argv:
        GOLDEN.write_text(json.dumps(cases, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"wrote {len(cases)} cases to {GOLDEN}")
        return 0
    now = {_key(c): c["term"] for c in cases}
    frozen = {_key(c): c["term"] for c in json.loads(GOLDEN.read_text(encoding="utf-8"))}
    wrong = [k for k in sorted(set(now) | set(frozen)) if now.get(k) != frozen.get(k)]
    for key in wrong[:20]:
        print(f"{key}: {now.get(key)!r} != golden {frozen.get(key)!r}")
    print(f"{len(cases)} cases, {len(wrong)} differing")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
