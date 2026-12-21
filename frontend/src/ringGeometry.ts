/* ══ Ring geometry ════════════════════════════════════════════════════════
   A flat ring of four segments, one a health dimension.

   The angle of a segment is that dimension's weight and nothing else: the
   ring says how much each dimension counts. A score never changes an angle.

   Everything here is static. A segment's path is built once from its weight;
   picking a dimension moves and turns the whole ring with a CSS transform, so
   no path is rebuilt while something animates.

   The outline maths (an annular sector with rounded corners, cut by a small
   gap) is ported from Bencho "Budget donut" (MIT, bencho.dev/licence). */

export type Pt = [number, number]

export const W = 360 /* the drawing's width */
export const H = 320 /* and its height */
export const CX = W / 2
export const CY = H / 2
export const BIG = 118 /* outer radius */
export const HOLE = 62 /* hole as a percent of the outer radius */
export const HOLE_R = (BIG * HOLE) / 100
export const ROUND = 9 /* a segment's corners */
export const GAP = 5 /* air between two segments */
export const HIT_PAD = 16 /* how far a hit area reaches past the visible band */
export const EMPHASIS = 1.04 /* the picked segment grows this much, about the centre */

/* the direction a picked segment is turned to: three o'clock */
export const TARGET_ANGLE = 90

/** The segments' angles in degrees, clockwise from the top, by share of weight. */
export function spansFor(weights: number[]): Array<[number, number]> {
  const total = weights.reduce((sum, w) => sum + Math.max(0, w), 0)
  let a = 0
  return weights.map((w) => {
    const s = a
    a += total > 0 ? (Math.max(0, w) / total) * 360 : 360 / Math.max(1, weights.length)
    return [s, a] as [number, number]
  })
}

export const midAngle = (span: [number, number]): number => (span[0] + span[1]) / 2

export const rad = (a: number): number => ((a - 90) * Math.PI) / 180

/** A segment from above, clockwise. Each corner is a small circle touching
    both the arc and the cut. */
export function outline(a0: number, a1: number, ri: number, ro: number, c: number): Pt[] {
  const off = GAP / 2 + c
  const out: Pt[] = []
  const bend = (x: number, y: number, rr: number, from: number, to: number, n: number) => {
    for (let k = 0; k <= n; k++) {
      const t = from + ((to - from) * k) / n
      out.push([x + rr * Math.cos(t), y + rr * Math.sin(t)])
    }
  }
  const A = rad(a0)
  const B = rad(a1)
  const Q = Math.PI / 2
  const go = Math.asin(Math.min(1, off / (ro - c)))
  const gi = Math.asin(Math.min(1, off / (ri + c)))
  const at = (t: number, rr: number): Pt => [rr * Math.cos(t), rr * Math.sin(t)]
  bend(...at(A + go, ro - c), c, A - Q, A + go, 6)
  bend(0, 0, ro, A + go, B - go, Math.ceil((a1 - a0) / 3))
  bend(...at(B - go, ro - c), c, B - go, B + Q, 6)
  bend(...at(B - gi, ri + c), c, B + Q, B - gi + Math.PI, 6)
  bend(0, 0, ri, B - gi, A + gi, Math.ceil((a1 - a0) / 3))
  bend(...at(A + gi, ri + c), c, A + gi - Math.PI, A - Q, 6)
  /* where two bends meet the point is there twice, which would cut the path */
  return out.filter((p, k) => {
    const q = out[(k + 1) % out.length]
    return Math.hypot(p[0] - q[0], p[1] - q[1]) > 1e-4
  })
}

export function pathFrom(pts: Pt[]): string {
  return `M ${pts.map(([x, y]) => `${(CX + x).toFixed(2)} ${(CY + y).toFixed(2)}`).join(' L ')} Z`
}

/** The visible segment. */
export function segmentPath(span: [number, number]): string {
  return pathFrom(outline(span[0], span[1], HOLE_R, BIG, ROUND))
}

/** The same segment with square ends, reaching past the visible band on both
    sides: what the pointer is offered is larger than what is drawn, so a
    narrow segment is not a narrow target. */
export function hitPath(span: [number, number]): string {
  return pathFrom(outline(span[0], span[1], Math.max(8, HOLE_R - HIT_PAD), BIG + HIT_PAD, 0))
}

/** Smallest signed turn from one angle to another, in degrees. */
export function shortestTurn(from: number, to: number): number {
  return ((((to - from) % 360) + 540) % 360) - 180
}

/** Where the ring has to be turned so that a segment faces three o'clock,
    given the angle it is at now. Turning from the current angle rather than
    from zero is what keeps a switch between two dimensions on the short way
    round, however many times the ring has already been turned. */
export function turnFor(span: [number, number], current: number): number {
  return current + shortestTurn(current, TARGET_ANGLE - midAngle(span))
}

/** How far an angle is from three o'clock, 0–180. */
export function offTarget(angle: number): number {
  return Math.abs(shortestTurn(TARGET_ANGLE, angle))
}

/** Back to rest: the nearest upright position, so the ring does not spin
    several times round after a run of picks. */
export function restTurn(current: number): number {
  const turns = Math.round(current / 360)
  /* not turns * 360 straight away: that is -0 for a negative half turn, and
     -0deg is a different string from 0deg */
  return turns === 0 ? 0 : turns * 360
}

/** A point at a radius and an angle (degrees clockwise from the top),
    relative to the ring's centre. Same convention as outline(): angle 0 is
    the top of the ring, 90 is three o'clock, and y grows downward. */
export function pointAt(angle: number, radius: number): Pt {
  const a = rad(angle)
  return [Math.cos(a) * radius, Math.sin(a) * radius]
}
