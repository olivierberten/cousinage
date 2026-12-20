"""The Python renderer against the golden snapshot, and the shipped rules."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

from cousinage.render import FSI, LOCALES, PDI, render, rules, validate

ROOT = Path(__file__).resolve().parent.parent

_spec = importlib.util.spec_from_file_location("golden_script", ROOT / "scripts" / "golden.py")
assert _spec and _spec.loader
golden_script = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(golden_script)


def test_every_golden_case_renders_to_its_term():
    golden = json.loads((ROOT / "contract" / "golden.json").read_text(encoding="utf-8"))
    assert [c for c in golden if render(c["descriptor"], c["locale"]) != c["term"]] == []
    assert golden == golden_script.expected()


@pytest.mark.parametrize("locale", LOCALES)
def test_the_shipped_rules_are_well_formed(locale):
    assert validate(rules(locale)) == []


def test_validate_names_what_is_missing():
    broken = dict(rules("fr"))
    broken["step"] = {"ancestor": {}, "descendant": {}, "pattern": "beau-"}
    del broken["cousin"]
    assert validate(broken) == [
        "step.pattern must contain '{term}'",
        "step.sibling must have at least one of M/F/N",
        "cousin.style must be one of ['ordinal', 'romance'], got None",
    ]


def test_a_locale_without_rules_is_refused():
    with pytest.raises(ValueError):
        rules("xx")


def test_render_by_locale_or_by_rules():
    grandmother = {"kind": "ancestor", "generations": 2, "gender": "F"}
    assert render(grandmother, "fr") == "grand-mère"
    assert render(grandmother, rules("en")) == "grandmother"


def test_every_placeholder_of_a_neutral_form_is_filled():
    # Dutch writes the neutral distant cousin with the degree twice.
    cousin = {"kind": "cousin", "degree": 4, "removal": 0, "gender": None}
    assert render(cousin, "nl") == "neef in de 5e graad/nicht in de 5e graad"


def test_a_missing_neutral_form_joins_both_forms_isolated():
    assert render(
        {"kind": "sibling", "half": False, "gender": None}, {**rules("en"), "sibling": {"M": "b", "F": "s"}}
    ) == (f"{FSI}b{PDI}/{FSI}s{PDI}")


def test_step_and_in_law_apart():
    core = {"kind": "ancestor", "generations": 1, "gender": "M"}
    assert render({"kind": "step", "core": core, "gender": "M"}, "en") == "stepfather"
    assert render({"kind": "in_law", "core": core, "gender": "M"}, "en") == "father-in-law"
    grand = {"kind": "ancestor", "generations": 2, "gender": "F"}
    assert render({"kind": "step", "core": grand, "gender": "F"}, "en") == "step-grandmother"
