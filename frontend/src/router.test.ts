import { beforeEach, describe, expect, it } from 'vitest'

import { buildHash, parseHash, replaceRoute, useRoute } from './router'
import { dimensionForMetric, DIMENSION_BY_CODE, isDimensionCode, normalizeWindow } from './constants'
import { isV3DimensionKey } from './v3Constants'

describe('hash router', () => {
  it('defaults an empty hash to the dashboard', () => {
    expect(parseHash('')).toEqual({ path: '/dashboard', query: {} })
    expect(parseHash('#/')).toEqual({ path: '/', query: {} })
  })

  it('parses route query and ignores trailing slashes', () => {
    expect(parseHash('#/trends/?metric=heart_rate&window=90')).toEqual({
      path: '/trends',
      query: { metric: 'heart_rate', window: '90' },
    })
  })

  it('builds hash links and drops empty query values', () => {
    expect(buildHash('/assessment/heart', { window: '30', metric: '', offset: 0 })).toBe(
      '#/assessment/heart?window=30&offset=0',
    )
    expect(buildHash('/dashboard')).toBe('#/dashboard')
    // a selection cleared by the ring must not leave a dangling key behind
    expect(buildHash('/dashboard', { dimension: null })).toBe('#/dashboard')
  })
})

/* the retired dimension pages: an old link or bookmark has to land on Now
   with that dimension picked, and Back must not walk back through it */
describe('retired dimension routes', () => {
  const open = (hash: string) => {
    window.history.replaceState(null, '', hash)
    window.dispatchEvent(new HashChangeEvent('hashchange'))
  }

  beforeEach(() => {
    window.history.replaceState(null, '', '#/dashboard')
    window.dispatchEvent(new HashChangeEvent('hashchange'))
  })

  it('rewrites a dimension page to Now with that dimension picked', () => {
    open('#/assessment/stress')
    expect(window.location.hash).toBe('#/dashboard?dimension=stress')
    expect(useRoute().value).toEqual({ path: '/dashboard', query: { dimension: 'stress' } })
  })

  it('keeps the other query values the old link carried', () => {
    open('#/assessment/exercise/?window=30')
    expect(window.location.hash).toBe('#/dashboard?window=30&dimension=exercise')
  })

  it('leaves an unknown dimension and every other address alone', () => {
    open('#/assessment/heart')
    expect(window.location.hash).toBe('#/assessment/heart')
    open('#/metric/hrv_sdnn?window=90')
    expect(window.location.hash).toBe('#/metric/hrv_sdnn?window=90')
  })
})

describe('replaceRoute', () => {
  it('changes the address without adding a history entry', () => {
    window.history.replaceState(null, '', '#/dashboard')
    const before = window.history.length
    replaceRoute('/dashboard', { dimension: 'behavior' })
    expect(window.location.hash).toBe('#/dashboard?dimension=behavior')
    expect(window.history.length).toBe(before)
    expect(useRoute().value.query.dimension).toBe('behavior')
  })
})

describe('phase 7 UI constants', () => {
  it('normalizes only supported trend windows', () => {
    expect(normalizeWindow('7')).toBe('7')
    expect(normalizeWindow('365')).toBe('365')
    expect(normalizeWindow('all')).toBe('30')
    expect(normalizeWindow(undefined)).toBe('30')
  })

  it('maps metrics to registered dimensions', () => {
    expect(isDimensionCode('heart')).toBe(true)
    expect(isDimensionCode('unknown')).toBe(false)
    expect(dimensionForMetric('steps')).toBe('activity')
    expect(dimensionForMetric('unknown')).toBeNull()
    expect(DIMENSION_BY_CODE.sleep.label).toBe('睡眠与恢复')
  })
})

describe('V3 dimension keys', () => {
  it('accepts the four scored dimensions and nothing else', () => {
    expect(isV3DimensionKey('recovery')).toBe(true)
    expect(isV3DimensionKey('exercise')).toBe(true)
    expect(isV3DimensionKey('behavior')).toBe(true)
    expect(isV3DimensionKey('stress')).toBe(true)
    // the V2 dimension names are not V3 dimensions
    expect(isV3DimensionKey('heart')).toBe(false)
    expect(isV3DimensionKey('')).toBe(false)
  })
})
