"""Kinship topology engine.

Pure, database-free logic that describes the genealogical relationships between
two people from a graph of primitive kinship edges: filiations (by birth, by
adoption, fostering), unions (marriage, partnership, engagement, former union)
and days of birth.

The graph is expressed with :class:`KinGraph`. Description proceeds in two
steps:

1. A *consanguineal coordinate* ``(up, down)`` is computed for every line to a
   common ancestor, where ``up`` is the number of generations from the subject
   up to that ancestor and ``down`` the number of generations down to the other
   person. Adoption is a filiation: an adoptive link is walked like a birth
   link, and a relationship that needs one is marked ``adoptive``.
2. Each coordinate — optionally wrapped by a single affinal step, as an in-law
   or as a step relation — is mapped to a structured, locale-agnostic
   descriptor: a tagged record carrying the kind of relationship, its
   generation/distance/degree/removal, and the subject's gender. Direct unions,
   fostering and step-siblings add descriptors of their own. Rendering a
   descriptor to an actual term is the responsibility of the presentation
   layer.

Relationships that cannot be expressed with the primitive generators are left
to the caller, which treats stored derived edges (e.g. an asserted "cousin"
without a known path) as opaque labelled links.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

#: How a child is attached to a parent. Fostering is no filiation: it names
#: the direct link only and is never walked.
FILIATIONS = ("birth", "adoptive", "foster")

#: The status of a union, strongest first. Only a marriage or a partnership
#: makes in-laws and step-relatives; an engagement or a former union names the
#: two partners only.
UNION_STATUSES = ("married", "partner", "engaged", "former")
_AFFINAL_STATUSES = frozenset({"married", "partner"})

#: Days of birth less than this many days apart make twins.
TWIN_DAYS = 2


@dataclass
class KinGraph:
    """In-memory adjacency over primitive kinship generators.

    ``parents[x]`` is the set of x's parents by birth or adoption and
    ``children[x]`` the set of x's children; ``adoptive`` holds the
    ``(child, parent)`` pairs that are adoptions. ``foster_parents`` and
    ``foster_children`` hold fostering, apart. ``unions[x]`` maps each partner
    of x to the status of their union, and ``spouses[x]`` holds the partners of
    a marriage or partnership. ``births[x]`` is x's day of birth, when known to
    the day. The ``add_*`` methods fill both directions at once.
    """

    parents: dict[str, set[str]] = field(default_factory=dict)
    children: dict[str, set[str]] = field(default_factory=dict)
    adoptive: set[tuple[str, str]] = field(default_factory=set)
    foster_parents: dict[str, set[str]] = field(default_factory=dict)
    foster_children: dict[str, set[str]] = field(default_factory=dict)
    spouses: dict[str, set[str]] = field(default_factory=dict)
    unions: dict[str, dict[str, str]] = field(default_factory=dict)
    births: dict[str, date] = field(default_factory=dict)

    def add_parent(self, child: str, parent: str, filiation: str = "birth") -> None:
        """Record ``parent`` as a parent of ``child`` by ``filiation``.

        A birth link outranks an adoption of the same pair, whichever is added
        first.
        """
        if filiation not in FILIATIONS:
            raise ValueError(f"unknown filiation {filiation!r}")
        if filiation == "foster":
            self.foster_parents.setdefault(child, set()).add(parent)
            self.foster_children.setdefault(parent, set()).add(child)
            return
        known = parent in self.parents.get(child, set())
        if filiation == "birth":
            self.adoptive.discard((child, parent))
        elif not known:
            self.adoptive.add((child, parent))
        self.parents.setdefault(child, set()).add(parent)
        self.children.setdefault(parent, set()).add(child)

    def add_spouse(self, a: str, b: str, status: str = "married") -> None:
        """Record a union of ``a`` and ``b``.

        When a pair has several unions (an engagement, then a marriage), the
        strongest status of :data:`UNION_STATUSES` is kept.
        """
        if status not in UNION_STATUSES:
            raise ValueError(f"unknown union status {status!r}")
        current = self.unions.get(a, {}).get(b)
        if current is not None and UNION_STATUSES.index(current) <= UNION_STATUSES.index(status):
            return
        self.unions.setdefault(a, {})[b] = status
        self.unions.setdefault(b, {})[a] = status
        if status in _AFFINAL_STATUSES:
            self.spouses.setdefault(a, set()).add(b)
            self.spouses.setdefault(b, set()).add(a)

    def set_birth(self, person: str, day: date) -> None:
        """Record ``person``'s day of birth (only a date known to the day)."""
        self.births[person] = day


# Maximum number of generations explored when searching for a common ancestor.
_MAX_GENERATIONS = 12


def _ancestry(graph: KinGraph, start: str) -> dict[str, tuple[int, bool]]:
    """Map every ancestor of ``start`` (and ``start`` itself) to its generation
    distance and to whether a path of that length runs through birth links
    only, via a breadth-first walk up the parent edges."""
    found: dict[str, tuple[int, bool]] = {start: (0, True)}
    frontier = [start]
    depth = 0
    while frontier and depth < _MAX_GENERATIONS:
        depth += 1
        layer: dict[str, bool] = {}
        for node in frontier:
            node_by_birth = found[node][1]
            for parent in graph.parents.get(node, ()):  # noqa: SIM118
                if parent in found:
                    continue
                by_birth = node_by_birth and (node, parent) not in graph.adoptive
                layer[parent] = layer.get(parent, False) or by_birth
        for parent, by_birth in layer.items():
            found[parent] = (depth, by_birth)
        frontier = sorted(layer)
    return found


def _ancestor_distances(graph: KinGraph, start: str) -> dict[str, int]:
    """Map every ancestor of ``start`` (and ``start`` itself) to its generation distance."""
    return {node: distance for node, (distance, _) in _ancestry(graph, start).items()}


@dataclass(frozen=True)
class Coordinate:
    """Consanguineal coordinate relative to a nearest common ancestor."""

    up: int
    down: int
    shared_ancestors: int


@dataclass(frozen=True)
class _Link:
    """One consanguineal relationship: a coordinate, one of the common
    ancestors that give it, and whether every path to them needs an adoption."""

    coord: Coordinate
    ancestor: str
    adoptive: bool


def _paths_to(graph: KinGraph, start: str, targets: set[str]) -> dict[str, dict[int, bool]]:
    """Every length of a path up from ``start`` to each of ``targets`` that
    passes through no other target, each with whether a path of that length
    runs through birth links only."""
    found: dict[str, dict[int, bool]] = {}
    layer: dict[str, bool] = {start: True}
    depth = 0
    while layer:
        nxt: dict[str, bool] = {}
        for node, by_birth in layer.items():
            if node in targets:
                lengths = found.setdefault(node, {})
                lengths[depth] = lengths.get(depth, False) or by_birth
                continue
            if depth == _MAX_GENERATIONS:
                continue
            for parent in graph.parents.get(node, ()):  # noqa: SIM118
                step = by_birth and (node, parent) not in graph.adoptive
                nxt[parent] = nxt.get(parent, False) or step
        layer = nxt
        depth += 1
    return found


def _links(graph: KinGraph, a: str, b: str) -> list[_Link]:
    """Every consanguineal relationship between ``a`` and ``b``, nearest first.

    A relationship runs up from each person to a common ancestor along a path
    that passes through no other common ancestor, so a grandparent shared
    through a shared parent adds nothing, while a descent through two lines
    (pedigree collapse) gives one relationship per line. Common ancestors at the
    same coordinate (a couple, or the two couples of double cousins) make one
    relationship, whose ``shared_ancestors`` counts them; it is ``adoptive``
    unless one of them is reached through birth links on both sides.
    """
    common = set(_ancestry(graph, a)) & set(_ancestry(graph, b))
    if not common:
        return []
    from_a = _paths_to(graph, a, common)
    from_b = _paths_to(graph, b, common)
    groups: dict[tuple[int, int], list[tuple[str, bool]]] = {}
    for c in sorted(set(from_a) & set(from_b)):
        for up, a_birth in from_a[c].items():
            for down, b_birth in from_b[c].items():
                groups.setdefault((up, down), []).append((c, a_birth and b_birth))
    links = [
        _Link(
            coord=Coordinate(up=up, down=down, shared_ancestors=len(group)),
            ancestor=group[0][0],
            adoptive=not any(by_birth for _, by_birth in group),
        )
        for (up, down), group in groups.items()
    ]
    return sorted(links, key=lambda link: (link.coord.up + link.coord.down, link.coord.up))


def nearest_common_ancestor(graph: KinGraph, a: str, b: str) -> Coordinate | None:
    """Compute the consanguineal coordinate between ``a`` and ``b``.

    Returns the coordinate of the nearest common ancestor (the one minimising
    ``up + down``), or ``None`` when the two share no ancestor within the
    explored depth. ``shared_ancestors`` counts how many distinct ancestors sit
    at that coordinate, which lets the caller distinguish full from half
    siblings.
    """
    links = _links(graph, a, b)
    return links[0].coord if links else None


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


def _birth_order(graph: KinGraph, subject: str, other: str) -> str | None:
    """``"twin"``, ``"older"`` or ``"younger"`` (the subject's), or ``None``
    when either day of birth is unknown."""
    a = graph.births.get(subject)
    b = graph.births.get(other)
    if a is None or b is None:
        return None
    if abs((a - b).days) < TWIN_DAYS:
        return "twin"
    return "older" if a < b else "younger"


def _blood(
    graph: KinGraph,
    subject: str,
    other: str,
    gender: str | None,
    genders: dict[str, str | None] | None,
) -> list[dict]:
    """The consanguineal descriptors of ``subject`` relative to ``other``."""
    out: list[dict] = []
    for link in _links(graph, subject, other):
        descriptor = _consanguineal_descriptor(link.coord, gender, half=_is_half_sibling(graph, subject, other))
        if descriptor["kind"] == "self":
            continue
        if link.adoptive:
            descriptor["adoptive"] = True
        if descriptor["kind"] == "sibling":
            order = _birth_order(graph, subject, other)
            if order is not None:
                descriptor["birth_order"] = order
        side = _resolve_side(graph, other, link.ancestor, link.coord, descriptor["kind"], genders)
        if side is not None:
            descriptor["side"] = side
        out.append(descriptor)
    return out


def _foster(graph: KinGraph, subject: str, other: str, gender: str | None) -> list[dict]:
    """Fostering: foster parent, foster child, or foster sibling — a foster
    child of a parent of the other, or a child of a foster parent of the other,
    with no parent in common."""
    out: list[dict] = []
    if subject in graph.foster_parents.get(other, set()):
        out.append({"kind": "ancestor", "generations": 1, "gender": gender, "foster": True})
    if other in graph.foster_parents.get(subject, set()):
        out.append({"kind": "descendant", "generations": 1, "gender": gender, "foster": True})
    if graph.parents.get(subject, set()) & graph.parents.get(other, set()):
        return out
    s_foster = graph.foster_parents.get(subject, set())
    o_foster = graph.foster_parents.get(other, set())
    s_all = s_foster | graph.parents.get(subject, set())
    o_all = o_foster | graph.parents.get(other, set())
    if (s_foster & o_all) or (o_foster & s_all):
        out.append({"kind": "sibling", "half": False, "gender": gender, "foster": True})
    return out


def _affinal(
    graph: KinGraph,
    subject: str,
    other: str,
    gender: str | None,
) -> list[dict]:
    """A single affinal step, through a marriage or a partnership.

    The subject is blood-related to a spouse of the other (a descendant of that
    spouse is the other's step-descendant), or a spouse of the subject is
    blood-related to the other (the spouse of an ancestor of the other is the
    other's step-ancestor); every other such relative is an in-law. A step
    relation is left out when the subject is that very ancestor or descendant
    of the other by blood: the spouse of a mother who is the father is no
    step-father.
    """
    out: list[dict] = []
    lineal = {(d["kind"], d.get("generations")) for d in _blood(graph, subject, other, gender, None)}

    def wrap(core: dict, step: bool) -> None:
        core.pop("birth_order", None)
        if step:
            if (core["kind"], core["generations"]) in lineal:
                return
            core.pop("adoptive", None)
            out.append({"kind": "step", "core": core, "gender": gender})
        else:
            out.append({"kind": "in_law", "core": core, "gender": gender})

    for sp in sorted(graph.spouses.get(other, ())):
        for core in _blood(graph, subject, sp, gender, None):
            wrap(core, core["kind"] == "descendant")
    for sp in sorted(graph.spouses.get(subject, ())):
        for core in _blood(graph, sp, other, gender, None):
            wrap(core, core["kind"] == "ancestor")
    return out


def _step_sibling(graph: KinGraph, subject: str, other: str, gender: str | None) -> list[dict]:
    """A step-sibling: a child of a spouse of a parent of the other, with no
    parent in common."""
    s_parents = graph.parents.get(subject, set())
    o_parents = graph.parents.get(other, set())
    if s_parents & o_parents:
        return []
    for parent in o_parents:
        if graph.spouses.get(parent, set()) & s_parents:
            return [{"kind": "step", "core": {"kind": "sibling", "gender": gender}, "gender": gender}]
    return []


def _closeness(descriptor: dict) -> int:
    """The number of edges a descriptor spans, to order relationships."""
    kind = descriptor["kind"]
    if kind == "spouse":
        return 1
    if kind in ("in_law", "step"):
        return 1 + _closeness(descriptor["core"])
    if kind in ("ancestor", "descendant"):
        return int(descriptor["generations"])
    if kind == "sibling":
        return 2
    if kind in ("pibling", "nibling"):
        return 1 + int(descriptor["distance"])
    if kind == "cousin":
        return 2 * (int(descriptor["degree"]) + 1) + int(descriptor["removal"])
    return 0


def kinship_descriptors(
    graph: KinGraph,
    subject: str,
    other: str,
    *,
    subject_gender: str | None = None,
    genders: dict[str, str | None] | None = None,
) -> list[dict]:
    """Describe every way ``subject`` is related to ``other``, nearest first.

    Returns structured, locale-agnostic descriptors, distinct from one another,
    ordered by the number of edges they span (blood before fostering before
    alliance when equal); empty when no relationship can be derived from the
    primitive edges (the caller may then fall back to an opaque stored edge or
    to the connection resolver).

    Handled cases:

    - identity, and a direct union with its status;
    - every consanguineal coordinate through a minimal common ancestor, marked
      ``adoptive`` when it needs an adoption, with the siblings' birth order
      when both days of birth are known;
    - fostering (foster parent, child or sibling);
    - a single affinal step at either endpoint through a marriage or a
      partnership: a step relation through a line of descent — the spouse of an
      ancestor of the other person (step-parent, step-grandparent…) or a
      descendant of the other person's spouse (step-child, step-grandchild…) —
      and an in-law wrapping a consanguineal core otherwise;
    - a step-sibling, the child of a spouse of a parent.

    The ``gender`` carried by a descriptor is the subject's, since the term
    names the subject relative to the other person. When ``genders`` (an id →
    gender map) is supplied, grandparents and deeper ancestors, aunts/uncles
    and cousins also carry a ``side`` of ``"maternal"`` or ``"paternal"`` where
    it can be determined. Languages that lexicalise the side (e.g. Swedish
    *morfar* vs *farfar*) can use it; the others ignore it. In-law relations
    carry no side.
    """
    if subject == other:
        return [{"kind": "self"}]
    found: list[dict] = []
    status = graph.unions.get(subject, {}).get(other)
    if status is not None:
        found.append({"kind": "spouse", "status": status, "gender": subject_gender})
    found += _blood(graph, subject, other, subject_gender, genders)
    found += _foster(graph, subject, other, subject_gender)
    found += _affinal(graph, subject, other, subject_gender)
    found += _step_sibling(graph, subject, other, subject_gender)
    distinct: list[dict] = []
    for descriptor in found:
        if descriptor not in distinct:
            distinct.append(descriptor)
    return sorted(distinct, key=_closeness)


def kinship_descriptor(
    graph: KinGraph,
    subject: str,
    other: str,
    *,
    subject_gender: str | None = None,
    genders: dict[str, str | None] | None = None,
) -> dict | None:
    """The nearest relationship of ``subject`` to ``other``, the first of
    :func:`kinship_descriptors`, or ``None`` when there is none."""
    found = kinship_descriptors(graph, subject, other, subject_gender=subject_gender, genders=genders)
    return found[0] if found else None
