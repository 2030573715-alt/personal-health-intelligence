import { describe, expect, it } from 'vitest'

import { buildHash, parseHash } from './router'
import { dimensionForMetric, DIMENSION_BY_CODE, isDimensionCode, normalizeWindow } from './constants'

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
