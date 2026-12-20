"""Tests for the kinship topology engine (pure, no database).

The engine produces locale-agnostic descriptors; rendering descriptors to terms
is covered by test_render.py and ts/golden.test.ts, against the golden snapshot
of contract/golden.json.
"""

from datetime import date

import pytest

from cousinage.topology import (
    Coordinate,
    KinGraph,
    _consanguineal_descriptor,
    kinship_descriptor,
    kinship_descriptors,
    nearest_common_ancestor,
)


def _family() -> KinGraph:
    """A small family.

    GP (grandparent) — P1, P3 (children of GP)
    P1, P2 — David, Tom (full siblings)
    P3 — Jack
    So David/Tom are full siblings; David & Jack are first cousins; GP is the
    grandparent of David, Tom and Jack; P1 is the uncle of Jack.
    """
    g = KinGraph()
    for child in ("David", "Tom"):
        g.add_parent(child, "P1")
        g.add_parent(child, "P2")
    g.add_parent("Jack", "P3")
    g.add_parent("P1", "GP")
    g.add_parent("P3", "GP")
    return g


def test_self():
    g = KinGraph()
    assert kinship_descriptor(g, "X", "X") == {"kind": "self"}


def test_full_siblings():
    g = _family()
    assert kinship_descriptor(g, "Tom", "David", subject_gender="M") == {
        "kind": "sibling",
        "half": False,
        "gender": "M",
    }
    assert kinship_descriptor(g, "David", "Tom", subject_gender="F") == {
        "kind": "sibling",
        "half": False,
        "gender": "F",
    }


def test_half_sibling_single_shared_parent():
    g = KinGraph()
    for child, other_parent in (("X", "P2"), ("Y", "P3")):
        g.add_parent(child, "P1")
        g.add_parent(child, other_parent)
    assert kinship_descriptor(g, "X", "Y", subject_gender="F") == {"kind": "sibling", "half": True, "gender": "F"}
    assert kinship_descriptor(g, "X", "Y", subject_gender="M") == {"kind": "sibling", "half": True, "gender": "M"}


def test_sibling_with_a_parent_missing_is_not_half():
    # Only one parent recorded for one or both: nothing says the other differs.
    g = KinGraph()
    g.add_parent("X", "P1")
    g.add_parent("Y", "P1")
    assert kinship_descriptor(g, "X", "Y") == {"kind": "sibling", "half": False, "gender": None}
    g.add_parent("X", "P2")
    assert kinship_descriptor(g, "X", "Y") == {"kind": "sibling", "half": False, "gender": None}
    assert kinship_descriptor(g, "Y", "X") == {"kind": "sibling", "half": False, "gender": None}


def test_step_parent_and_step_child():
    # Stan married Mia, whose son Leo is not his: Stan is Leo's stepfather and
    # Leo his stepson, never father- or son-in-law.
    g = KinGraph()
    g.add_parent("Leo", "Mia")
    g.add_spouse("Mia", "Stan")
    assert kinship_descriptor(g, "Stan", "Leo", subject_gender="M") == {
        "kind": "step",
        "core": {"kind": "ancestor", "generations": 1, "gender": "M"},
        "gender": "M",
    }
    assert kinship_descriptor(g, "Leo", "Stan", subject_gender="M") == {
        "kind": "step",
        "core": {"kind": "descendant", "generations": 1, "gender": "M"},
        "gender": "M",
    }


def test_step_grandparent_and_step_grandchild():
    g = KinGraph()
    g.add_parent("Leo", "Mia")
    g.add_parent("Mia", "Gina")
    g.add_spouse("Gina", "Sam")
    assert kinship_descriptor(g, "Sam", "Leo", subject_gender="M") == {
        "kind": "step",
        "core": {"kind": "ancestor", "generations": 2, "gender": "M"},
        "gender": "M",
    }
    assert kinship_descriptor(g, "Leo", "Sam") == {
        "kind": "step",
        "core": {"kind": "descendant", "generations": 2, "gender": None},
        "gender": None,
    }


def test_step_parent_who_is_the_parent_is_the_parent():
    g = KinGraph()
    g.add_parent("Leo", "Mia")
    g.add_parent("Leo", "Stan")
    g.add_spouse("Mia", "Stan")
    assert kinship_descriptor(g, "Stan", "Leo", subject_gender="M") == {
        "kind": "ancestor",
        "generations": 1,
        "gender": "M",
    }


def test_parent_in_law_and_child_in_law_stay_in_laws():
    # Fred is the father of Mia, married to Stan: Fred is Stan's father-in-law
    # and Stan Fred's son-in-law.
    g = KinGraph()
    g.add_parent("Mia", "Fred")
    g.add_spouse("Mia", "Stan")
    assert kinship_descriptor(g, "Fred", "Stan", subject_gender="M") == {
        "kind": "in_law",
        "core": {"kind": "ancestor", "generations": 1, "gender": "M"},
        "gender": "M",
    }
    assert kinship_descriptor(g, "Stan", "Fred", subject_gender="M") == {
        "kind": "in_law",
        "core": {"kind": "descendant", "generations": 1, "gender": "M"},
        "gender": "M",
    }


def test_first_cousins():
    g = _family()
    assert kinship_descriptor(g, "David", "Jack", subject_gender="M") == {
        "kind": "cousin",
        "degree": 1,
        "removal": 0,
        "gender": "M",
    }
    assert kinship_descriptor(g, "Jack", "David") == {"kind": "cousin", "degree": 1, "removal": 0, "gender": None}


def test_lineal_parent_child():
    g = _family()
    assert kinship_descriptor(g, "P1", "David", subject_gender="F") == {
        "kind": "ancestor",
        "generations": 1,
        "gender": "F",
    }
    assert kinship_descriptor(g, "David", "P1", subject_gender="M") == {
        "kind": "descendant",
        "generations": 1,
        "gender": "M",
    }


def test_grandparent_grandchild():
    g = _family()
    assert kinship_descriptor(g, "GP", "Jack") == {"kind": "ancestor", "generations": 2, "gender": None}
    assert kinship_descriptor(g, "Jack", "GP", subject_gender="M") == {
        "kind": "descendant",
        "generations": 2,
        "gender": "M",
    }


def test_avuncular():
    g = _family()
    # P1 is sibling of P3 (both children of GP); Jack is child of P3.
    assert kinship_descriptor(g, "P1", "Jack", subject_gender="M") == {"kind": "pibling", "distance": 2, "gender": "M"}
    assert kinship_descriptor(g, "Jack", "P1", subject_gender="M") == {"kind": "nibling", "distance": 2, "gender": "M"}


def test_great_grandparent_ladder():
    g = KinGraph()
    g.add_parent("child", "parent")
    g.add_parent("parent", "grand")
    g.add_parent("grand", "great")
    coord = nearest_common_ancestor(g, "child", "great")
    assert coord == Coordinate(up=3, down=0, shared_ancestors=1)
    # child is 3 generations below great → child is the great-grandchild of great.
    assert kinship_descriptor(g, "child", "great", subject_gender="M") == {
        "kind": "descendant",
        "generations": 3,
        "gender": "M",
    }
    assert kinship_descriptor(g, "child", "great", subject_gender="F") == {
        "kind": "descendant",
        "generations": 3,
        "gender": "F",
    }
    # great is the great-grandparent of child.
    assert kinship_descriptor(g, "great", "child", subject_gender="M") == {
        "kind": "ancestor",
        "generations": 3,
        "gender": "M",
    }
    assert kinship_descriptor(g, "great", "child", subject_gender="F") == {
        "kind": "ancestor",
        "generations": 3,
        "gender": "F",
    }


def test_second_cousins_and_removal():
    # First cousins once removed: (2,3). Second cousins: (3,3).
    assert _consanguineal_descriptor(Coordinate(2, 3, 1), None) == {
        "kind": "cousin",
        "degree": 1,
        "removal": 1,
        "gender": None,
    }
    assert _consanguineal_descriptor(Coordinate(3, 3, 1), None) == {
        "kind": "cousin",
        "degree": 2,
        "removal": 0,
        "gender": None,
    }


def test_direct_spouse():
    g = KinGraph()
    g.add_spouse("A", "B")
    assert kinship_descriptor(g, "A", "B", subject_gender="F") == {"kind": "spouse", "status": "married", "gender": "F"}
    assert kinship_descriptor(g, "B", "A", subject_gender="M") == {"kind": "spouse", "status": "married", "gender": "M"}


def test_sibling_in_law_via_spouse_of_relative():
    # Wendy is married to David; Tom is David's brother → Wendy is Tom's
    # sister-in-law: an in-law wrapping a (full) sibling core.
    g = _family()
    g.add_spouse("David", "Wendy")
    assert kinship_descriptor(g, "Wendy", "Tom", subject_gender="F") == {
        "kind": "in_law",
        "core": {"kind": "sibling", "half": False, "gender": "F"},
        "gender": "F",
    }


def test_unrelated_returns_none():
    g = KinGraph()
    g.add_parent("A", "PA")
    g.add_parent("B", "PB")
    assert kinship_descriptor(g, "A", "B") is None


def test_nearest_common_ancestor_none_when_disjoint():
    g = KinGraph()
    g.add_parent("A", "PA")
    g.add_parent("B", "PB")
    assert nearest_common_ancestor(g, "A", "B") is None


def _sided_family() -> KinGraph:
    """Family with gendered parents, distinguishing maternal and paternal lines.

    Bob's mother is Maria, father Frank; the maternal grandparents are Greta and
    Hans, the paternal grandparents Paula and Pieter. Tom is Maria's brother
    (Bob's maternal uncle), Anna is Frank's sister (paternal aunt), and Carl is
    Tom's child (Bob's maternal cousin).
    """
    g = KinGraph()
    g.add_parent("Bob", "Maria")
    g.add_parent("Bob", "Frank")
    g.add_parent("Maria", "Greta")
    g.add_parent("Maria", "Hans")
    g.add_parent("Frank", "Paula")
    g.add_parent("Frank", "Pieter")
    g.add_parent("Tom", "Greta")
    g.add_parent("Tom", "Hans")
    g.add_parent("Anna", "Paula")
    g.add_parent("Anna", "Pieter")
    g.add_parent("Carl", "Tom")
    return g


_SIDED_GENDERS = {
    "Maria": "F",
    "Frank": "M",
    "Greta": "F",
    "Hans": "M",
    "Paula": "F",
    "Pieter": "M",
    "Tom": "M",
    "Anna": "F",
    "Carl": "M",
    "Bob": "M",
}


def test_side_maternal_and_paternal_grandparents():
    g = _sided_family()
    assert kinship_descriptor(g, "Greta", "Bob", subject_gender="F", genders=_SIDED_GENDERS) == {
        "kind": "ancestor",
        "generations": 2,
        "gender": "F",
        "side": "maternal",
    }
    assert kinship_descriptor(g, "Pieter", "Bob", subject_gender="M", genders=_SIDED_GENDERS) == {
        "kind": "ancestor",
        "generations": 2,
        "gender": "M",
        "side": "paternal",
    }


def test_side_maternal_uncle_and_paternal_aunt():
    g = _sided_family()
    assert kinship_descriptor(g, "Tom", "Bob", subject_gender="M", genders=_SIDED_GENDERS) == {
        "kind": "pibling",
        "distance": 2,
        "gender": "M",
        "side": "maternal",
    }
    assert kinship_descriptor(g, "Anna", "Bob", subject_gender="F", genders=_SIDED_GENDERS) == {
        "kind": "pibling",
        "distance": 2,
        "gender": "F",
        "side": "paternal",
    }


def test_side_maternal_cousin():
    g = _sided_family()
    assert kinship_descriptor(g, "Carl", "Bob", subject_gender="M", genders=_SIDED_GENDERS) == {
        "kind": "cousin",
        "degree": 1,
        "removal": 0,
        "gender": "M",
        "side": "maternal",
    }


def test_parent_has_no_side():
    g = _sided_family()
    # A direct parent is not lexicalised by side.
    assert kinship_descriptor(g, "Maria", "Bob", subject_gender="F", genders=_SIDED_GENDERS) == {
        "kind": "ancestor",
        "generations": 1,
        "gender": "F",
    }


def test_no_side_without_genders():
    g = _sided_family()
    # Without genders the descriptor carries no side.
    assert kinship_descriptor(g, "Greta", "Bob", subject_gender="F") == {
        "kind": "ancestor",
        "generations": 2,
        "gender": "F",
    }


def test_no_side_when_connecting_parent_gender_unknown():
    g = _sided_family()
    # Maria's gender unknown -> maternal/paternal cannot be determined.
    assert kinship_descriptor(g, "Greta", "Bob", subject_gender="F", genders={"Bob": "M"}) == {
        "kind": "ancestor",
        "generations": 2,
        "gender": "F",
    }


# ── Adoption, fostering, unions, birth order, several relationships ─────────


def _adoptive_family() -> KinGraph:
    """Ada is adopted by Paul, son of Gina; Paul's sister Rita has a son, Rob."""
    g = KinGraph()
    g.add_parent("Ada", "Paul", "adoptive")
    g.add_parent("Paul", "Gina")
    g.add_parent("Rita", "Gina")
    g.add_parent("Rob", "Rita")
    return g


def test_an_adoption_is_walked_and_marks_every_relationship_through_it():
    g = _adoptive_family()
    assert kinship_descriptor(g, "Paul", "Ada", subject_gender="M") == {
        "kind": "ancestor",
        "generations": 1,
        "gender": "M",
        "adoptive": True,
    }
    assert kinship_descriptor(g, "Ada", "Gina", subject_gender="F") == {
        "kind": "descendant",
        "generations": 2,
        "gender": "F",
        "adoptive": True,
    }
    assert kinship_descriptor(g, "Rob", "Ada") == {
        "kind": "cousin",
        "degree": 1,
        "removal": 0,
        "gender": None,
        "adoptive": True,
    }
    # Nothing between Paul and his sister needs the adoption.
    assert kinship_descriptor(g, "Rita", "Paul") == {"kind": "sibling", "half": False, "gender": None}


def test_a_birth_link_outranks_an_adoption_of_the_same_pair():
    g = KinGraph()
    g.add_parent("Ada", "Paul", "adoptive")
    g.add_parent("Ada", "Paul")
    g.add_parent("Bea", "Paul", "adoptive")
    assert kinship_descriptor(g, "Paul", "Ada") == {"kind": "ancestor", "generations": 1, "gender": None}
    assert kinship_descriptor(g, "Paul", "Bea")["adoptive"] is True


def test_a_sibling_by_birth_through_one_parent_is_no_adoptive_sibling():
    # Mia's husband Stan adopted her son Leo; Lou is their child by birth.
    g = KinGraph()
    g.add_parent("Leo", "Mia")
    g.add_parent("Leo", "Stan", "adoptive")
    g.add_parent("Lou", "Mia")
    g.add_parent("Lou", "Stan")
    assert kinship_descriptor(g, "Lou", "Leo") == {"kind": "sibling", "half": False, "gender": None}


def test_fostering_names_the_direct_link_only():
    g = KinGraph()
    g.add_parent("Fay", "Olga", "foster")
    g.add_parent("Olga", "Gina")
    g.add_parent("Ken", "Olga")
    assert kinship_descriptor(g, "Olga", "Fay", subject_gender="F") == {
        "kind": "ancestor",
        "generations": 1,
        "gender": "F",
        "foster": True,
    }
    assert kinship_descriptor(g, "Fay", "Olga") == {
        "kind": "descendant",
        "generations": 1,
        "gender": None,
        "foster": True,
    }
    assert kinship_descriptor(g, "Ken", "Fay", subject_gender="M") == {
        "kind": "sibling",
        "half": False,
        "gender": "M",
        "foster": True,
    }
    assert kinship_descriptor(g, "Gina", "Fay") is None


def test_union_statuses_and_only_marriage_or_partnership_make_in_laws():
    g = KinGraph()
    g.add_parent("Mia", "Fred")
    g.add_parent("Leo", "Mia")
    g.add_spouse("Mia", "Stan", "former")
    assert kinship_descriptor(g, "Stan", "Mia") == {"kind": "spouse", "status": "former", "gender": None}
    assert kinship_descriptor(g, "Fred", "Stan") is None
    assert kinship_descriptor(g, "Stan", "Leo") is None
    g.add_spouse("Mia", "Stan", "partner")
    assert kinship_descriptor(g, "Stan", "Mia")["status"] == "partner"
    assert kinship_descriptor(g, "Fred", "Stan")["kind"] == "in_law"
    assert kinship_descriptor(g, "Stan", "Leo")["kind"] == "step"
    # A weaker union of the same pair does not replace a stronger one.
    g.add_spouse("Mia", "Stan", "engaged")
    assert kinship_descriptor(g, "Stan", "Mia")["status"] == "partner"
    with pytest.raises(ValueError):
        g.add_spouse("Mia", "Stan", "divorced")


def test_engaged_names_the_fiance_only():
    g = KinGraph()
    g.add_parent("Mia", "Fred")
    g.add_spouse("Mia", "Stan", "engaged")
    assert kinship_descriptor(g, "Stan", "Mia", subject_gender="M") == {
        "kind": "spouse",
        "status": "engaged",
        "gender": "M",
    }
    assert kinship_descriptor(g, "Fred", "Stan") is None


def test_step_siblings_share_no_parent():
    # Mia's son Leo and Stan's daughter Sue, Mia and Stan being married.
    g = KinGraph()
    g.add_parent("Leo", "Mia")
    g.add_parent("Sue", "Stan")
    g.add_spouse("Mia", "Stan")
    assert kinship_descriptor(g, "Sue", "Leo", subject_gender="F") == {
        "kind": "step",
        "core": {"kind": "sibling", "gender": "F"},
        "gender": "F",
    }
    # Their child together is a half-sibling of both, never a step-sibling.
    g.add_parent("Ann", "Mia")
    g.add_parent("Ann", "Stan")
    g.add_parent("Leo", "Lars")
    assert kinship_descriptors(g, "Ann", "Leo") == [{"kind": "sibling", "half": True, "gender": None}]


def test_birth_order_and_twins():
    g = _family()
    g.set_birth("David", date(1980, 3, 1))
    g.set_birth("Tom", date(1980, 3, 2))
    assert kinship_descriptor(g, "Tom", "David", subject_gender="M") == {
        "kind": "sibling",
        "half": False,
        "gender": "M",
        "birth_order": "twin",
    }
    g.set_birth("Tom", date(1982, 1, 1))
    assert kinship_descriptor(g, "Tom", "David")["birth_order"] == "younger"
    assert kinship_descriptor(g, "David", "Tom")["birth_order"] == "older"


def test_every_relationship_nearest_first():
    # Tom married his first cousin Jill: her brother Jack is Tom's first cousin
    # and, nearer, his brother-in-law.
    g = _family()
    g.add_parent("Jill", "P3")
    g.add_spouse("Tom", "Jill")
    assert kinship_descriptors(g, "Jack", "Tom") == [
        {"kind": "in_law", "core": {"kind": "sibling", "half": False, "gender": None}, "gender": None},
        {"kind": "cousin", "degree": 1, "removal": 0, "gender": None},
    ]


def test_double_first_cousins_are_one_relationship():
    # Two brothers married two sisters.
    g = KinGraph()
    for child, parents in {"B1": ("GA", "GB"), "B2": ("GA", "GB"), "S1": ("GC", "GD"), "S2": ("GC", "GD")}.items():
        for parent in parents:
            g.add_parent(child, parent)
    for child, parents in {"X": ("B1", "S1"), "Y": ("B2", "S2")}.items():
        for parent in parents:
            g.add_parent(child, parent)
    assert kinship_descriptors(g, "X", "Y") == [{"kind": "cousin", "degree": 1, "removal": 0, "gender": None}]
    assert nearest_common_ancestor(g, "X", "Y") == Coordinate(up=2, down=2, shared_ancestors=4)


def test_a_relative_on_both_sides_has_both_relationships():
    # Pat descends from GP through both of her parents, at two distances.
    g = KinGraph()
    g.add_parent("A", "GP")
    g.add_parent("B", "GP")
    g.add_parent("C", "B")
    g.add_parent("Pat", "A")
    g.add_parent("Pat", "C")
    assert kinship_descriptors(g, "Pat", "GP") == [
        {"kind": "descendant", "generations": 2, "gender": None},
        {"kind": "descendant", "generations": 3, "gender": None},
    ]


def test_an_unknown_filiation_is_refused():
    with pytest.raises(ValueError):
        KinGraph().add_parent("A", "B", "step")
