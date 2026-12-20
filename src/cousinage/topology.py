"""Kinship topology engine.

Pure, database-free logic that describes the genealogical relationship between
two people from a graph of primitive kinship edges (parent, child, spouse).

The graph is expressed with :class:`KinGraph`. Description proceeds in two
steps:

1. A *consanguineal coordinate* ``(up, down)`` is computed from the nearest
   common ancestor, where ``up`` is the number of generations from the subject
   up to that ancestor and ``down`` the number of generations down to the other
   person.
2. The coordinate — optionally wrapped by a single affinal step, as an in-law
   or as a step relation — is mapped to a structured, locale-agnostic
   descriptor: a tagged record carrying the kind of relationship, its
   generation/distance/degree/removal, and the subject's gender. Rendering a
   descriptor to an actual term is the responsibility of the presentation
   layer.

Relationships that cannot be expressed with the primitive generators are left
to the caller, which treats stored derived edges (e.g. an asserted "cousin"
without a known path) as opaque labelled links.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class KinGraph:
    """In-memory adjacency over primitive kinship generators.

    ``parents[x]`` is the set of x's parents, ``children[x]`` the set of x's
    children and ``spouses[x]`` the set of x's spouses. :meth:`add_parent` and
    :meth:`add_spouse` fill both directions at once.
    """

    parents: dict[str, set[str]] = field(default_factory=dict)
    children: dict[str, set[str]] = field(default_factory=dict)
    spouses: dict[str, set[str]] = field(default_factory=dict)

    def add_parent(self, child: str, parent: str) -> None:
        self.parents.setdefault(child, set()).add(parent)
        self.children.setdefault(parent, set()).add(child)

    def add_spouse(self, a: str, b: str) -> None:
        self.spouses.setdefault(a, set()).add(b)
        self.spouses.setdefault(b, set()).add(a)


# Maximum number of generations explored when searching for a common ancestor.
_MAX_GENERATIONS = 12


def _ancestor_distances(graph: KinGraph, start: str) -> dict[str, int]:
    """Map every ancestor of ``start`` (and ``start`` itself) to its generation
    distance, via a breadth-first walk up the parent edges."""
    distances: dict[str, int] = {start: 0}
    frontier = [start]
    depth = 0
    while frontier and depth < _MAX_GENERATIONS:
        depth += 1
        nxt: list[str] = []
        for node in frontier:
            for parent in graph.parents.get(node, ()):  # noqa: SIM118
                if parent not in distances:
                    distances[parent] = depth
                    nxt.append(parent)
        frontier = nxt
    return distances


@dataclass(frozen=True)
class Coordinate:
    """Consanguineal coordinate relative to a nearest common ancestor."""

    up: int
    down: int
    shared_ancestors: int


def _nearest(graph: KinGraph, a: str, b: str) -> tuple[Coordinate, str] | None:
    """Coordinate between ``a`` and ``b`` plus the chosen common ancestor node.

    The chosen ancestor is the first encountered at the minimal ``up + down``
    distance; ``shared_ancestors`` counts how many sit at that distance (used to
    tell full from half siblings). Returns ``None`` when no common ancestor is
    found within the explored depth.
    """
    da = _ancestor_distances(graph, a)
    db = _ancestor_distances(graph, b)
    common = set(da) & set(db)
    if not common:
        return None
    best_sum: int | None = None
    chosen: str | None = None
    count = 0
    for node in common:
        total = da[node] + db[node]
        if best_sum is None or total < best_sum:
            best_sum = total
            chosen = node
            count = 1
        elif total == best_sum:
            count += 1
    assert chosen is not None
    return Coordinate(up=da[chosen], down=db[chosen], shared_ancestors=count), chosen


def nearest_common_ancestor(graph: KinGraph, a: str, b: str) -> Coordinate | None:
    """Compute the consanguineal coordinate between ``a`` and ``b``.

    Returns the coordinate of the nearest common ancestor (the one minimising
    ``up + down``), or ``None`` when the two share no ancestor within the
    explored depth. ``shared_ancestors`` counts how many distinct ancestors sit
    at that minimal distance, which lets the caller distinguish full from half
    siblings.
    """
    result = _nearest(graph, a, b)
    return result[0] if result is not None else None


# ── Topological descriptor ──────────────────────────────────────────────────


def _is_half_sibling(graph: KinGraph, a: str, b: str) -> bool:
    """Whether siblings ``a`` and ``b`` are known to share exactly one parent.

    Half-blood is asserted only when both have two recorded parents and only
    one of them is shared: a sibling whose other parent is simply missing from
    the graph is no evidence of a half-sibling.
    """
    pa = graph.parents.get(a, set())
    pb = graph.parents.get(b, set())
    return len(pa) >= 2 and len(pb) >= 2 and len(pa & pb) == 1


def _consanguineal_descriptor(coord: Coordinate, gender: str | None, *, half: bool = False) -> dict:
    """Map a consanguineal coordinate to a structured descriptor.

    The descriptor is locale-agnostic: it carries the topology (kind plus
    generation/distance/degree/removal) and the subject's gender, leaving the
    rendering of an actual term to the presentation layer. ``half`` is used for
    siblings only (see :func:`_is_half_sibling`).
    """
    up, down = coord.up, coord.down
    if up == 0 and down == 0:
        return {"kind": "self"}
    if up == 0:
        return {"kind": "ancestor", "generations": down, "gender": gender}
    if down == 0:
        return {"kind": "descendant", "generations": up, "gender": gender}
    if up == 1 and down == 1:
        return {"kind": "sibling", "half": half, "gender": gender}
    if up == 1 or down == 1:
        distance = down if up == 1 else up
        kind = "pibling" if up == 1 else "nibling"
        return {"kind": kind, "distance": distance, "gender": gender}
    return {
        "kind": "cousin",
        "degree": min(up, down) - 1,
        "removal": abs(up - down),
        "gender": gender,
    }


def _side_from_hop(
    graph: KinGraph,
    person: str,
    ancestor: str,
    distance: int,
    genders: dict[str, str | None],
) -> str | None:
    """Maternal/paternal side from ``person``'s parent on the path to ``ancestor``.

    ``distance`` is how many generations ``ancestor`` sits above ``person``; the
    connecting parent is the one exactly one step closer to ``ancestor``. Returns
    ``None`` when that parent's gender is unknown or when more than one parent
    connects (e.g. consanguineous unions), since the side is then undefined.
    """
    hop_parents: set[str] = set()
    for parent in graph.parents.get(person, set()):
        if parent == ancestor:
            if distance == 1:
                hop_parents.add(parent)
        elif _ancestor_distances(graph, parent).get(ancestor) == distance - 1:
            hop_parents.add(parent)
    seen = {genders.get(p) for p in hop_parents}
    seen.discard(None)
    if len(seen) != 1:
        return None
    one = seen.pop()
    if one == "F":
        return "maternal"
    if one == "M":
        return "paternal"
    return None


def _resolve_side(
    graph: KinGraph,
    other: str,
    ancestor: str,
    coord: Coordinate,
    kind: str,
    genders: dict[str, str | None] | None,
) -> str | None:
    """Resolve the maternal/paternal side for kinds that lexicalise it.

    The qualifier describes the relation from the other person's perspective
    ("subject is other's maternal X"), so it depends on the gender of the
    *other's* parent on the path to the common ancestor. It applies to
    grandparents and deeper (``ancestor`` with ``down >= 2``), aunts/uncles
    (``pibling``) and cousins; every other kind has no side. Returns ``None``
    when no genders are supplied or the side cannot be determined.
    """
    if not genders:
        return None
    if (kind == "ancestor" and coord.down >= 2) or kind in ("pibling", "cousin"):
        return _side_from_hop(graph, other, ancestor, coord.down, genders)
    return None


def kinship_descriptor(
    graph: KinGraph,
    subject: str,
    other: str,
    *,
    subject_gender: str | None = None,
    genders: dict[str, str | None] | None = None,
) -> dict | None:
    """Describe how ``subject`` is related to ``other`` using primitive generators.

    Returns a structured, locale-agnostic descriptor, or ``None`` when no
    relationship can be derived from the primitive edges (the caller may then
    fall back to an opaque stored edge or to the connection resolver).

    Handled cases: identity, direct spouse, any consanguineal coordinate, and a
    single affinal step at either endpoint (spouse-of-relative or
    relative-of-spouse). That step yields a step descriptor when it runs
    through a line of descent — the spouse of an ancestor of the other person
    (step-parent, step-grandparent…) or a descendant of the other person's
    spouse (step-child, step-grandchild…) — and an in-law descriptor wrapping a
    consanguineal core otherwise. The ``gender`` carried by the descriptor is
    the subject's, since the term names the subject relative to the other
    person.

    When ``genders`` (a tag-id → gender map) is supplied, grandparents and
    deeper ancestors, aunts/uncles and cousins also carry a ``side`` of
    ``"maternal"`` or ``"paternal"`` where it can be determined. Languages that
    lexicalise the side (e.g. Swedish *morfar* vs *farfar*) can use it; the
    others ignore it. In-law relations carry no side.
    """
    if subject == other:
        return {"kind": "self"}

    # Direct spouse.
    if other in graph.spouses.get(subject, set()):
        return {"kind": "spouse", "gender": subject_gender}

    # Pure consanguinity.
    result = _nearest(graph, subject, other)
    if result is not None:
        coord, ancestor = result
        half = _is_half_sibling(graph, subject, other)
        descriptor = _consanguineal_descriptor(coord, subject_gender, half=half)
        side = _resolve_side(graph, other, ancestor, coord, descriptor["kind"], genders)
        if side is not None:
            descriptor["side"] = side
        return descriptor

    # One affinal step: subject is blood-related to a spouse of other. A
    # descendant of that spouse is other's step-descendant.
    for sp in graph.spouses.get(other, set()):
        c = nearest_common_ancestor(graph, subject, sp)
        if c is not None and not (c.up == 0 and c.down == 0):
            core = _consanguineal_descriptor(c, subject_gender, half=_is_half_sibling(graph, subject, sp))
            kind = "step" if c.down == 0 else "in_law"
            return {"kind": kind, "core": core, "gender": subject_gender}

    # One affinal step: a spouse of subject is blood-related to other. The
    # spouse of an ancestor of other is other's step-ancestor.
    for sp in graph.spouses.get(subject, set()):
        c = nearest_common_ancestor(graph, sp, other)
        if c is not None and not (c.up == 0 and c.down == 0):
            core = _consanguineal_descriptor(c, subject_gender, half=_is_half_sibling(graph, sp, other))
            kind = "step" if c.up == 0 else "in_law"
            return {"kind": kind, "core": core, "gender": subject_gender}

    return None
