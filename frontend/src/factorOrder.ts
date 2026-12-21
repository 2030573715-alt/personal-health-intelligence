import type { V3Factor } from './api/v3'

/* The order the factors of a dimension are shown in, used by the detail
   panel's digest and by the factor cards under the ring so the two never
   disagree about which factors matter most.

   Scored factors first, heaviest first. Factors of equal weight keep the
   order the backend declares them in, so the list does not reshuffle when a
   score moves: Array.prototype.sort is stable and no other key is compared. */
export function orderedFactors(factors: readonly V3Factor[]): V3Factor[] {
  return [...factors].sort(
    (a, b) =>
      Number(b.included_in_dimension) - Number(a.included_in_dimension) ||
      b.weight - a.weight,
  )
}
