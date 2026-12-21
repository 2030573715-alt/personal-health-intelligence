import { describe, expect, it } from 'vitest'

import { OVERVIEW_GAP, PANEL_MAX, PANEL_MIN, RING_MAX, overviewLayout } from './healthLayout'

describe('overview layout', () => {
  it('gives the ring its full size and a panel beside it on a wide page', () => {
    const wide = overviewLayout(1200)
    expect(wide.sideBySide).toBe(true)
    expect(wide.ringWidth).toBe(RING_MAX)
    expect(wide.panelWidth).toBe(PANEL_MAX)
    expect(wide.shift).toBe(PANEL_MAX / 2)
  })

  it('fits ring, gap and panel inside the width at every size', () => {
    for (let width = 0; width <= 2400; width += 1) {
      const l = overviewLayout(width)
      expect(l.ringWidth).toBeGreaterThanOrEqual(0)
      expect(l.ringWidth).toBeLessThanOrEqual(Math.min(RING_MAX, width))
      expect(l.panelWidth).toBeLessThanOrEqual(width)
      expect(l.shift).toBeGreaterThanOrEqual(0)
      if (l.sideBySide) {
        expect(l.ringWidth + OVERVIEW_GAP + l.panelWidth).toBeLessThanOrEqual(width + 0.001)
        expect(l.panelWidth).toBeGreaterThanOrEqual(PANEL_MIN)
        expect(l.panelWidth).toBeLessThanOrEqual(PANEL_MAX)
      }
    }
  })

  it('slides the ring by exactly what centres it in the space the panel leaves', () => {
    for (let width = 724; width <= 2400; width += 37) {
      const l = overviewLayout(width)
      expect(l.sideBySide).toBe(true)
      const centre = width / 2 - l.shift
      const spaceLeft = width - l.panelWidth
      expect(centre).toBeCloseTo(spaceLeft / 2, 6)
      // the air on the ring's left equals the air between the ring and the panel
      const left = centre - l.ringWidth / 2
      const right = spaceLeft - centre - l.ringWidth / 2
      expect(left).toBeCloseTo(right, 6)
      expect(left).toBeGreaterThanOrEqual(0)
    }
  })

  it('stacks the panel under the ring when they would not both fit', () => {
    for (const width of [0, 320, 390, 600, 700, 723]) {
      const l = overviewLayout(width)
      expect(l.sideBySide).toBe(false)
      expect(l.shift).toBe(0)
      expect(l.panelWidth).toBe(width)
      expect(l.ringWidth).toBe(Math.min(RING_MAX, width))
    }
  })

  it('never jumps at the threshold between the two layouts', () => {
    // walk up through the width where the panel starts to fit: the ring keeps
    // its size, only the panel's place changes
    let last = overviewLayout(600)
    for (let width = 601; width <= 1200; width += 1) {
      const next = overviewLayout(width)
      expect(next.ringWidth).toBe(last.ringWidth)
      if (next.sideBySide && !last.sideBySide) {
        expect(next.panelWidth).toBe(PANEL_MIN)
        expect(next.ringWidth + OVERVIEW_GAP + PANEL_MIN).toBe(width)
      }
      last = next
    }
  })

  it('returns finite, non-negative sizes for nonsense input', () => {
    for (const width of [-100, Number.NaN, Number.POSITIVE_INFINITY, Number.NEGATIVE_INFINITY]) {
      const l = overviewLayout(width)
      expect(Number.isFinite(l.ringWidth)).toBe(true)
      expect(Number.isFinite(l.panelWidth)).toBe(true)
      expect(Number.isFinite(l.shift)).toBe(true)
      expect(l.ringWidth).toBeGreaterThanOrEqual(0)
      expect(l.panelWidth).toBeGreaterThanOrEqual(0)
      expect(l.shift).toBeGreaterThanOrEqual(0)
    }
  })
})
