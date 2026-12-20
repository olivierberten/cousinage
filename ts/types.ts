/**
 * The kinship descriptor: the topology of a relationship, with no language in
 * it, as cousinage's topology (src/cousinage/topology.py) describes it.
 * contract/descriptor.md documents each shape.
 */

export type Gender = 'M' | 'F' | null;

/**
 * Lineage side, relative to the other person ("subject is other's maternal X").
 * Present on grandparents/aunts/uncles/cousins when determinable; consumed only
 * by languages that lexicalise it (e.g. Swedish morfar/farfar). Most renderers
 * ignore it.
 */
export type KinshipSide = 'maternal' | 'paternal';

/** The status of a union. */
export type UnionStatus = 'married' | 'partner' | 'engaged' | 'former';

/** A sibling's birth, relative to the other person's. */
export type BirthOrder = 'twin' | 'older' | 'younger';

/**
 * A consanguineal (blood) relationship, the core that an in-law wraps.
 * `adoptive` is true when every path of the relationship needs an adoption;
 * `foster` marks fostering (a foster parent, child or sibling), which is no
 * filiation and names the direct link only.
 */
export type ConsanguinealDescriptor =
  | { kind: 'self' }
  | { kind: 'ancestor'; generations: number; gender: Gender; side?: KinshipSide; adoptive?: true; foster?: true } // 1=parent, 2=grandparent, 3=great-grandparent…
  | { kind: 'descendant'; generations: number; gender: Gender; adoptive?: true; foster?: true } // 1=child, 2=grandchild…
  | { kind: 'sibling'; gender: Gender; half: boolean; birth_order?: BirthOrder; adoptive?: true; foster?: true }
  | { kind: 'pibling'; distance: number; gender: Gender; side?: KinshipSide; adoptive?: true } // 2=aunt/uncle, 3=grand-aunt/uncle…
  | { kind: 'nibling'; distance: number; gender: Gender; adoptive?: true } // 2=niece/nephew, 3=grand-niece/nephew…
  | { kind: 'cousin'; degree: number; removal: number; gender: Gender; side?: KinshipSide; adoptive?: true };

/** The line a step relation runs along. */
export type StepCore =
  | { kind: 'ancestor'; generations: number; gender: Gender } // 1=step-parent, 2=step-grandparent…
  | { kind: 'descendant'; generations: number; gender: Gender } // 1=step-child, 2=step-grandchild…
  | { kind: 'sibling'; gender: Gender }; // the child of a parent's spouse

/**
 * A direct union, a consanguineal relationship, or a single affinal step from
 * one: a step relation through a line of descent (the spouse of an ancestor, a
 * descendant of the spouse) or between the children of two spouses, an in-law
 * otherwise.
 */
export type KinshipDescriptor =
  | ConsanguinealDescriptor
  | { kind: 'spouse'; status: UnionStatus; gender: Gender }
  | { kind: 'in_law'; core: ConsanguinealDescriptor; gender: Gender }
  | { kind: 'step'; core: StepCore; gender: Gender };

/** A term in its masculine, feminine and neutral forms. */
export interface GenderedLabels {
  M?: string;
  F?: string;
  N?: string;
}
