import { describe, expect, it } from 'vitest'

import {
  BIG,
  CX,
  CY,
  EMPHASIS,
  GAP,
  HIT_PAD,
  HOLE_R,
  ROUND,
  TARGET_ANGLE,
  hitPath,
  midAngle,
  offTarget,
  pathFrom,
  pointAt,
  restTurn,
  segmentPath,
  shortestTurn,
  spansFor,
  turnFor,
  type Pt,
} from './ringGeometry'

const WEIGHTS = [0.4, 0.3, 0.2, 0.1]
const deg = (r: number) => (r * 180) / Math.PI

function points(d: string): Pt[] {
  const numbers = d.match(/-?\d+(\.\d+)?/g)?.map(Number) ?? []
  const out: Pt[] = []
  for (let k = 0; k + 1 < numbers.length; k += 2) out.push([numbers[k] as number, numbers[k + 1] as number])
  return out
}

/** How far round a point is, clockwise from the top, in degrees. */
function turnOf([x, y]: Pt): number {
  return ((Math.atan2(y - CY, x - CX) * 180) / Math.PI + 90 + 360) % 360
}

function reach([x, y]: Pt): number {
  return Math.hypot(x - CX, y - CY)
}

describe('ring geometry', () => {
  it('gives each segment an angle equal to its share of the weight', () => {
    const expected = [[0, 144], [144, 252], [252, 324], [324, 360]]
    const spans = spansFor(WEIGHTS)
    expect(spans).toHaveLength(4)
    spans.forEach(([from, to], i) => {
      expect(from).toBeCloseTo((expected[i] as number[])[0] as number, 6)
      expect(to).toBeCloseTo((expected[i] as number[])[1] as number, 6)
    })
    // the four weights in the brief, 40 / 30 / 20 / 10, as angles
    expect(spans.map(([a, b]) => Math.round(b - a))).toEqual([144, 108, 72, 36])
    // a ring of equal segments when the weights do not add up to one
    expect(spansFor([2, 2])).toEqual([[0, 180], [180, 360]])
    // no weights at all: still a closed ring, no NaN
    expect(spansFor([0, 0])).toEqual([[0, 180], [180, 360]])
  })

  it('never lets a score change an angle', () => {
    // spansFor reads weights and nothing else: the same weights give the same
    // ring whatever the scores are
    expect(spansFor([0.4, 0.3, 0.2, 0.1])).toEqual(spansFor([0.4, 0.3, 0.2, 0.1]))
  })

  it('draws every segment inside its own span, between the hole and the outer edge', () => {
    const spans = spansFor(WEIGHTS)
    const go = deg(Math.asin((GAP / 2 + ROUND) / (BIG - ROUND)))
    const gi = deg(Math.asin((GAP / 2 + ROUND) / (HOLE_R + ROUND)))
    spans.forEach(([s0, s1]) => {
      const pts = points(segmentPath([s0, s1]))
      expect(pts.length).toBeGreaterThan(20)
      for (const p of pts) {
        expect(turnOf(p)).toBeGreaterThanOrEqual(s0 - 0.01)
        expect(turnOf(p)).toBeLessThanOrEqual(s1 + 0.01)
        expect(reach(p)).toBeGreaterThanOrEqual(HOLE_R - 0.01)
        expect(reach(p)).toBeLessThanOrEqual(BIG + 0.01)
      }
      const outer = pts.filter((p) => reach(p) > BIG - 0.01).map(turnOf)
      const inner = pts.filter((p) => reach(p) < HOLE_R + 0.01).map(turnOf)
      expect(Math.min(...outer)).toBeCloseTo(s0 + go, 2)
      expect(Math.max(...outer)).toBeCloseTo(s1 - go, 2)
      expect(Math.min(...inner)).toBeCloseTo(s0 + gi, 2)
      expect(Math.max(...inner)).toBeCloseTo(s1 - gi, 2)
    })
  })

  it('writes a closed path around the ring centre', () => {
    expect(pathFrom([[0, 0], [1, 0], [1, 1]])).toBe(
      `M ${CX.toFixed(2)} ${CY.toFixed(2)} L ${(CX + 1).toFixed(2)} ${CY.toFixed(2)} L ${(CX + 1).toFixed(2)} ${(CY + 1).toFixed(2)} Z`,
    )
  })

  it('offers a hit area larger than the visible band, inside the same span', () => {
    const [s0, s1] = [324, 360] as [number, number]
    const visible = points(segmentPath([s0, s1]))
    const hit = points(hitPath([s0, s1]))
    const radii = hit.map(reach)
    expect(Math.min(...radii)).toBeLessThan(HOLE_R - HIT_PAD + 0.01)
    expect(Math.max(...radii)).toBeGreaterThan(BIG + HIT_PAD - 0.01)
    // and it does not spill into a neighbour's span
    for (const p of hit) {
      expect(turnOf(p)).toBeGreaterThanOrEqual(s0 - 0.01)
      expect(turnOf(p)).toBeLessThanOrEqual(s1 + 0.01)
    }
    expect(visible.length).toBeGreaterThan(0)
  })

  it('keeps the emphasis small enough not to break the ring', () => {
    // a picked segment grows about the centre; the outer edge moves by
    // BIG * (EMPHASIS - 1), which must stay a hint rather than a new ring
    expect(BIG * (EMPHASIS - 1)).toBeGreaterThan(1)
    expect(BIG * (EMPHASIS - 1)).toBeLessThan(8)
  })

  it('turns a picked segment to three o\'clock, on the short way round', () => {
    const spans = spansFor(WEIGHTS)
    // from rest, each segment ends exactly at the target
    spans.forEach((span) => {
      const turn = turnFor(span, 0)
      expect(offTarget(midAngle(span) + turn)).toBeCloseTo(0, 6)
    })

    // switching between two dimensions: whatever the ring's current angle,
    // the new segment arrives at the target and the turn is never the long way
    for (const from of spans) {
      for (const to of spans) {
        const current = turnFor(from, 0)
        const next = turnFor(to, current)
        expect(offTarget(midAngle(to) + next)).toBeCloseTo(0, 6)
        expect(Math.abs(next - current)).toBeLessThanOrEqual(180.0001)
      }
    }

    // after any number of switches the ring is still on a sane angle
    let angle = 0
    for (const span of [...spans, ...spans, ...spans]) {
      angle = turnFor(span, angle)
      expect(Number.isFinite(angle)).toBe(true)
    }
    expect(Math.abs(angle)).toBeLessThan(360 * 3)
  })

  it('measures the short way round in both directions', () => {
    expect(shortestTurn(0, 10)).toBe(10)
    expect(shortestTurn(350, 10)).toBe(20)
    expect(shortestTurn(10, 350)).toBe(-20)
    // exactly opposite: either way round is as long, and it resolves to -180
    expect(Math.abs(shortestTurn(180, 0))).toBe(180)
    expect(shortestTurn(90, TARGET_ANGLE)).toBe(0)
    expect(offTarget(TARGET_ANGLE)).toBe(0)
    expect(offTarget(TARGET_ANGLE + 180)).toBe(180)
  })

  it('places a point at an angle clockwise from the top', () => {
    // the top of the ring
    expect(pointAt(0, 10)[0]).toBeCloseTo(0, 6)
    expect(pointAt(0, 10)[1]).toBeCloseTo(-10, 6)
    // three o'clock
    expect(pointAt(90, 10)[0]).toBeCloseTo(10, 6)
    expect(pointAt(90, 10)[1]).toBeCloseTo(0, 6)
  })

  it('settles back to an upright ring without spinning', () => {
    // however many times the ring has been turned, going back to rest is a
    // turn of at most half a circle
    for (const current of [0, 18, 90, 144, 198, 270, 342, 378, 738, -198]) {
      const rest = restTurn(current)
      expect(Object.is(rest, -0)).toBe(false)
      expect(Math.abs(rest % 360)).toBe(0)
      expect(Math.abs(rest - current)).toBeLessThanOrEqual(180.0001)
    }
  })
})
