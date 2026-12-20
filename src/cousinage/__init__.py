"""cousinage — how two people of a family tree are related, named in several languages.

:mod:`cousinage.topology` reads a graph of parents and spouses and describes
the relationship of two people as a locale-agnostic descriptor;
:mod:`cousinage.render` names a descriptor in a language, from the rules of
``rules/<locale>.json``.
"""

from cousinage.render import LOCALES, render, rules, validate
from cousinage.topology import Coordinate, KinGraph, kinship_descriptor, nearest_common_ancestor

__all__ = [
    "LOCALES",
    "Coordinate",
    "KinGraph",
    "kinship_descriptor",
    "nearest_common_ancestor",
    "render",
    "rules",
    "validate",
]
