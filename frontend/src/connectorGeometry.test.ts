import { describe, expect, it } from 'vitest'

import { connectorNumbers, connectorPath } from './connectorGeometry'

describe('connector geometry', () => {
  it('starts on the segment and ends on the panel', () => {
    const n = connectorNumbers(connectorPath({ x: 412.5, y: 178 }, { x: 760, y: 200 }))
    expect(n).toHaveLength(8)
    expect(n[0]).toBeCloseTo(412.5, 6)
    expect(n[1]).toBeCloseTo(178, 6)
    expect(n[6]).toBeCloseTo(760, 6)
    expect(n[7]).toBeCloseTo(200, 6)
  })

  it('leaves both ends level, so the line does not kink at either end', () => {
    const n = connectorNumbers(connectorPath({ x: 100, y: 50 }, { x: 300, y: 90 }))
    // the first control point is level with the start, the second with the end
    expect(n[3]).toBeCloseTo(50, 6)
    expect(n[5]).toBeCloseTo(90, 6)
  })

  it('reaches half the way across at each end, whatever the distance', () => {
    for (const [a, b] of [[0, 10], [10, 400], [-50, 50], [100, 100.5]] as const) {
      const n = connectorNumbers(connectorPath({ x: a, y: 0 }, { x: b, y: 0 }))
      const reach = Math.abs(b - a) / 2
      expect(n[2]).toBeCloseTo(a + (b > a ? reach : -reach), 6)
      expect(n[4]).toBeCloseTo(b - (b > a ? reach : -reach), 6)
    }
  })

  it('stays between its two ends: it never doubles back over the ring', () => {
    const from = { x: 412, y: 178 }
    const to = { x: 760, y: 200 }
    const n = connectorNumbers(connectorPath(from, to))
    const xs = [n[0], n[2], n[4], n[6]] as number[]
    const ys = [n[1], n[3], n[5], n[7]] as number[]
    for (let k = 1; k < xs.length; k += 1) expect(xs[k]).toBeGreaterThanOrEqual(xs[k - 1] as number)
    // every control point lies inside the box the two ends make
    for (const x of xs) { expect(x).toBeGreaterThanOrEqual(from.x); expect(x).toBeLessThanOrEqual(to.x) }
    for (const y of ys) { expect(y).toBeGreaterThanOrEqual(from.y); expect(y).toBeLessThanOrEqual(to.y) }
  })

  it('is finite for a zero-length connector', () => {
    const n = connectorNumbers(connectorPath({ x: 5, y: 5 }, { x: 5, y: 5 }))
    expect(n).toHaveLength(8)
    expect(n.every((v) => Number.isFinite(v))).toBe(true)
  })
})
