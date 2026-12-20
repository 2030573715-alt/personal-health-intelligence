import { describe, expect, it } from 'vitest'

import {
  BIG,
  DROP_C,
  DROP_K,
  GAP,
  HOLE_R,
  LIFT_C,
  LIFT_K,
  ROUND,
  outline,
  scoreColor,
  slicePath,
  spansFor,
  stepSpring,
  type Pt,
  type Spring,
} from './donutGeometry'

const WEIGHTS = [0.4, 0.3, 0.2, 0.1]
const deg = (r: number) => (r * 180) / Math.PI

/** How far round a point is, clockwise from the top, in degrees. */
function turn([x, y]: Pt): number {
  return ((Math.atan2(y, x) * 180) / Math.PI + 90 + 360) % 360
}

function reach([x, y]: Pt): number {
  return Math.hypot(x, y)
}

describe('donut geometry', () => {
  it('gives each slice an angle equal to its share of the weight', () => {
    const expected = [[0, 144], [144, 252], [252, 324], [324, 360]]
    const spans = spansFor(WEIGHTS)
    expect(spans).toHaveLength(4)
    spans.forEach(([from, to], i) => {
      expect(from).toBeCloseTo((expected[i] as number[])[0] as number, 6)
      expect(to).toBeCloseTo((expected[i] as number[])[1] as number, 6)
    })
    // a ring of equal slices when the weights do not add up to one
    expect(spansFor([2, 2])).toEqual([
      [0, 180],
      [180, 360],
    ])
    // no weights at all: still a closed ring, no NaN
    expect(spansFor([0, 0])).toEqual([
      [0, 180],
      [180, 360],
    ])
  })

  it('draws every slice inside its own span, between the hole and the outer edge', () => {
    const spans = spansFor(WEIGHTS)
    const go = deg(Math.asin((GAP / 2 + ROUND) / (BIG - ROUND)))
    const gi = deg(Math.asin((GAP / 2 + ROUND) / (HOLE_R + ROUND)))
    spans.forEach(([s0, s1]) => {
      const pts = outline(s0, s1, HOLE_R, BIG, ROUND)
      expect(pts.length).toBeGreaterThan(20)
      for (const p of pts) {
        expect(turn(p)).toBeGreaterThanOrEqual(s0 - 0.01)
        expect(turn(p)).toBeLessThanOrEqual(s1 + 0.01)
        expect(reach(p)).toBeGreaterThanOrEqual(HOLE_R - 0.01)
        expect(reach(p)).toBeLessThanOrEqual(BIG + 0.01)
      }
      const outer = pts.filter((p) => reach(p) > BIG - 0.01).map(turn)
      const inner = pts.filter((p) => reach(p) < HOLE_R + 0.01).map(turn)
      expect(Math.min(...outer)).toBeCloseTo(s0 + go, 2)
      expect(Math.max(...outer)).toBeCloseTo(s1 - go, 2)
      expect(Math.min(...inner)).toBeCloseTo(s0 + gi, 2)
      expect(Math.max(...inner)).toBeCloseTo(s1 - gi, 2)
    })
  })

  it('writes a closed path at the given centre', () => {
    const d = slicePath(
      [
        [0, 0],
        [1, 0],
        [1, 1],
      ],
      10,
      20,
    )
    expect(d).toBe('M 10.00 20.00 L 11.00 20.00 L 11.00 21.00 Z')
  })

  it('colours by score from red through amber to green, and never fakes a missing one', () => {
    const hue = (score: number) => Number(scoreColor(score).match(/hsl\(([\d.]+)/)?.[1])
    expect(hue(0)).toBeCloseTo(0, 1)
    expect(hue(50)).toBeCloseTo(48, 1)
    expect(hue(100)).toBeCloseTo(135, 1)
    expect(hue(80)).toBeGreaterThan(hue(60))
    expect(scoreColor(null)).toBe('var(--donut-empty)')
    expect(scoreColor(Number.NaN)).toBe('var(--donut-empty)')
    // out of range is clamped, not extrapolated
    expect(scoreColor(140)).toBe(scoreColor(100))
    expect(scoreColor(-20)).toBe(scoreColor(0))
  })

  it('lets a lifted slice go a touch past its mark and settle on it', () => {
    const lift: Spring = { x: 0, v: 0, to: 1 }
    let peak = 0
    let frames = 0
    while (stepSpring(lift, LIFT_K, LIFT_C, 1 / 60) && frames < 600) {
      peak = Math.max(peak, lift.x)
      frames += 1
    }
    expect(frames).toBeLessThan(600)
    expect(peak).toBeGreaterThan(1.01)
    expect(peak).toBeLessThan(1.25)
    expect(lift.x).toBe(1)
    expect(lift.v).toBe(0)
  })

  it('survives a long frame without blowing up', () => {
    const drop: Spring = { x: 1, v: 0, to: 0 }
    stepSpring(drop, DROP_K, DROP_C, 1 / 30)
    expect(Number.isFinite(drop.x)).toBe(true)
    expect(Math.abs(drop.x)).toBeLessThan(2)
  })
})
