"""cousinage — how two people of a family tree are related, named in several languages.

:mod:`cousinage.topology` reads a graph of filiations, unions and days of
birth and describes the relationships of two people as a locale-agnostic descriptor;
:mod:`cousinage.render` names a descriptor in a language, from the rules of
``rules/<locale>.json``.
"""

from cousinage.render import LOCALES, render, rules, validate
from cousinage.topology import (
    FILIATIONS,
    UNION_STATUSES,
    Coordinate,
    KinGraph,
    kinship_descriptor,
    kinship_descriptors,
    nearest_common_ancestor,
)

__all__ = [
    "FILIATIONS",
    "LOCALES",
    "UNION_STATUSES",
    "Coordinate",
    "KinGraph",
    "kinship_descriptor",
    "kinship_descriptors",
    "nearest_common_ancestor",
    "render",
    "rules",
    "validate",
]
