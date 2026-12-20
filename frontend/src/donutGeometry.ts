/* ══ Score donut geometry ════════════════════════════════════════════════
   A flat ring of four slices, one a health dimension. Tap one and it comes
   forward, the others step back, and the figure in the middle rolls to that
   dimension's score. Tap it again, or the hole, and it settles back.

   ── DRAWN, NOT 3D ───────────────────────────────────────────────────────
   Plain SVG. A slice is an annular sector with rounded corners, drawn from
   its outline points; the outline is also what the spring geometry moves.

   ── SPRINGS ─────────────────────────────────────────────────────────────
   Each slice has a lift, a hover and a drop, integrated by hand so one rAF
   loop moves them all and only runs while something is moving. Lift is
   slightly under-damped, so a slice comes out a touch past its mark and
   settles, the way a thing picked up does.

   Ported from Bencho "Budget donut" (MIT, bencho.dev/licence): the outline
   maths and the spring constants are the same; the framework is Vue. */

export type Pt = [number, number]

export const W = 360 /* the drawing's width */
export const H = 320 /* and its height: a square-ish plot for a flat ring */
export const CX = W / 2
export const CY = H / 2
export const BIG = 118 /* outer radius */
export const HOLE = 62 /* hole as a percent of the outer radius */
export const HOLE_R = (BIG * HOLE) / 100
export const ROUND = 9 /* a slice's corners */
export const GAP = 5 /* air between two slices */
export const SWELL = 7 /* how far a picked slice grows outward */
export const POP = 12 /* and how far it slides out along its middle */
export const BACK = 3 /* how far the others step back while one is picked */
export const DROP = 22 /* px the slices fall from on first view */
export const FALL = 14 /* px the ring is thinner while a slice is still falling */

/* zeta 0.61: up a touch past, settles */
export const LIFT_K = 320
export const LIFT_C = 22
export const HOV_K = 500
export const HOV_C = 40
export const DROP_K = 260
export const DROP_C = 20

export interface Spring {
  x: number
  v: number
  to: number
}

export const settle = (s: Spring): boolean => Math.abs(s.x - s.to) < 0.001 && Math.abs(s.v) < 0.001

/** One step of a damped spring; returns true while it is still moving. */
export function stepSpring(s: Spring, k: number, c: number, dt: number): boolean {
  /* two half steps keep a stiff spring stable at 30fps */
  for (let n = 0; n < 2; n++) {
    const a = -k * (s.x - s.to) - c * s.v
    s.v += a * (dt / 2)
    s.x += s.v * (dt / 2)
  }
  if (settle(s)) {
    s.x = s.to
    s.v = 0
    return false
  }
  return true
}

/** The slices' angles in degrees, clockwise from the top, by share of weight. */
export function spansFor(weights: number[]): Array<[number, number]> {
  const total = weights.reduce((sum, w) => sum + Math.max(0, w), 0)
  let a = 0
  return weights.map((w) => {
    const s = a
    a += total > 0 ? (Math.max(0, w) / total) * 360 : 360 / Math.max(1, weights.length)
    return [s, a] as [number, number]
  })
}

export const rad = (a: number): number => ((a - 90) * Math.PI) / 180

/** A slice from above, clockwise. Each corner is a small circle touching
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

export function slicePath(pts: Pt[], ox: number, oy: number): string {
  return `M ${pts.map(([x, y]) => `${(ox + x).toFixed(2)} ${(oy + y).toFixed(2)}`).join(' L ')} Z`
}

/** Score → colour: red at 0, amber at 50, green at 100; deeper as it rises.
    A missing score gets the CSS token for an empty slice, never a fake hue. */
export function scoreColor(score: number | null): string {
  if (score === null || !Number.isFinite(score)) return 'var(--donut-empty)'
  const t = Math.min(1, Math.max(0, score / 100))
  const hue = t < 0.5 ? (48 * t) / 0.5 : 48 + (87 * (t - 0.5)) / 0.5
  const sat = 62 + 20 * t
  const light = 70 - 16 * t
  return `hsl(${hue.toFixed(1)} ${sat.toFixed(1)}% ${light.toFixed(1)}%)`
}
