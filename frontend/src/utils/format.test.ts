import { describe, expect, it } from 'vitest'

import {
  formatBytes,
  formatCount,
  formatDate,
  formatDateRange,
  formatDateTime,
  formatLatency,
  formatMetricValue,
  formatNumber,
  formatPercentRatio,
  formatSignedNumber,
  parseBackendDateTime,
  prettyJson,
  unitLabel,
} from './format'

describe('format helpers', () => {
  it('formats metric values with one shared unit vocabulary', () => {
    expect(unitLabel('count/min')).toBe('次/分')
    expect(unitLabel('unknown')).toBe('unknown')
    expect(formatMetricValue(75.3746, 'count/min')).toBe('75.37 次/分')
    expect(formatMetricValue(97.35, '%')).toBe('97.35%')
    expect(formatMetricValue(null, 'min')).toBe('—')
  })

  it('formats counts, signed numbers, ratios and latency', () => {
    expect(formatNumber(12345.678, 1)).toBe('12,345.7')
    expect(formatCount(1950277)).toBe('1,950,277')
    expect(formatSignedNumber(0.8738)).toBe('+0.87')
    expect(formatSignedNumber(-0.8738)).toBe('-0.87')
    expect(formatPercentRatio(1.0)).toBe('100%')
    expect(formatPercentRatio(0.9736, 1)).toBe('97.4%')
    expect(formatLatency(9459.3)).toBe('9.5 s')
    expect(formatLatency(531)).toBe('531 ms')
  })

  it('treats naive backend datetimes as UTC before display', () => {
    const parsed = parseBackendDateTime('2026-12-17T15:01:48.477247')
    expect(parsed?.toISOString()).toBe('2026-12-17T15:01:48.477Z')
    expect(parseBackendDateTime('2026-12-17T15:01:48Z')?.toISOString()).toBe('2026-12-17T15:01:48.000Z')
    expect(parseBackendDateTime('not a date')).toBeNull()
    expect(formatDateTime('2026-12-17T15:01:48')).toContain('2026')
  })

  it('formats dates, ranges, bytes and JSON without inventing values', () => {
    expect(formatDate('2026-12-16T12:00:00')).toBe('2026-12-16')
    expect(formatDate(null)).toBe('—')
    expect(formatDateRange('2026-11-17', '2026-12-16')).toBe('2026-11-17 — 2026-12-16')
    expect(formatBytes(879201496)).toBe('838.5 MB')
    expect(formatBytes(1048576)).toBe('1 MB')
    expect(prettyJson({ a: 1 })).toContain('"a": 1')
  })

  it('marks nulls as missing instead of zero', () => {
    expect(formatMetricValue(null, 'min', 2)).toBe('—')
    expect(formatPercentRatio(null)).toBe('—')
    expect(formatSignedNumber(undefined)).toBe('—')
  })
})
