import { describe, expect, it } from 'vitest'

import { ROUTINE_CARD, buildTrendSections, type BuildInput, type MetricCard, type SleepCard, type UnavailableCard } from './trendModel'
import type { V3Dimension, V3Longevity, V3LongevityCard } from './api/v3'
import type { BaselineBand } from './api/baselines'

function card(over: Partial<V3LongevityCard> & { metric: string }): V3LongevityCard {
  return {
    label: over.metric, unit: 'count/min', unit_label: over.unit ?? 'count/min', is_core: true, sparse: false,
    category: 'heart_recovery', category_label: '心率与恢复',
    current_value: 67, reference_value: 60, difference: 7, difference_percent: 11.67,
    trend_label: 'declining', trend_summary: '较上一周期走弱',
    sparkline: [
      { date: '2026-03-01', value: 66 }, { date: '2026-03-02', value: 68 }, { date: '2026-03-03', value: 67 },
    ],
    coverage_ratio: 1, valid_days: 3, calendar_days: 3, minimum_valid_days: 2, sample_count: 3,
    sufficient: true, period_start: '2026-03-01', period_end: '2026-03-03', ...over,
  }
}

function dimension(over: Partial<V3Dimension> = {}): V3Dimension {
  return {
    dimension_key: 'recovery', label: '基础生命体征与恢复', short_label: '恢复', description: '',
    weight: 0.4, score: 65.42, rating: '一般', status: 'sufficient', factor_weight_coverage: 0.75,
    data_coverage: 0.99, valid_factor_count: 5, missing_factor_count: 0, summary: '', ...over,
  }
}

const DIMENSIONS: V3Dimension[] = [
  dimension(),
  dimension({ dimension_key: 'exercise', short_label: '运动', weight: 0.3, score: 81.26 }),
  dimension({ dimension_key: 'behavior', short_label: '行为', weight: 0.2, score: 62.53 }),
  dimension({ dimension_key: 'stress', short_label: '压力', weight: 0.1, score: 59.39 }),
]

const BAND: BaselineBand = { center: 67, low: 64, high: 69.75, sufficient: true, windowLabel: '近 90 天' }

function payload(groups: V3Longevity['groups']): V3Longevity {
  return {
    window: '90', evaluation_date: '2026-12-16', algorithm_version: '3.0.0', rule_version: 'factor-rules-3.0.0',
    groups, annual_trends: [], annual_notes: [], device_note: '',
  }
}

function build(over: Partial<BuildInput> = {}) {
  return buildTrendSections({
    payload: payload([
      { key: 'heart_recovery', label: '心率与恢复', cards: [card({ metric: 'resting_heart_rate' })] },
    ]),
    window: '90',
    dimensions: DIMENSIONS,
    bands: new Map<string, BaselineBand | null>(),
    sleepReference: [],
    ...over,
  })
}

/* a metric the backend returned no points for */
const NO_POINTS = {
  sparkline: [], current_value: null, reference_value: null, difference: null, difference_percent: null,
  trend_label: 'insufficient_data', trend_summary: '数据不足，不作趋势判断', sufficient: false,
  valid_days: 0, coverage_ratio: 0,
}

describe('the radar card', () => {
  it('is the first thing on the page', () => {
    expect(build()[0]?.key).toBe('overview')
    expect(build()[0]?.cards[0]?.kind).toBe('radar')
  })

  it('carries the four dimensions with the scores the backend gave', () => {
    const radar = build()[0]?.cards[0]
    expect(radar?.kind === 'radar' && radar.dimensions.map((d) => [d.short, d.score])).toEqual([
      ['恢复', 65.42], ['运动', 81.26], ['行为', 62.53], ['压力', 59.39],
    ])
  })

  it('leaves a dimension with no score off the shape rather than plotting it at zero', () => {
    const sections = build({ dimensions: DIMENSIONS.map((d) => (d.dimension_key === 'stress' ? { ...d, score: null } : d)) })
    const radar = sections[0]?.cards[0]
    expect(radar?.kind === 'radar' && radar.dimensions.map((d) => [d.short, d.score])).toEqual([
      ['恢复', 65.42], ['运动', 81.26], ['行为', 62.53], ['压力', null],
    ])
  })

  it('has nothing to draw when there is no assessment', () => {
    expect(build({ dimensions: [] })[0]?.cards[0]?.kind).toBe('unavailable')
  })
})

describe('a metric card', () => {
  it('shows one figure: the current period, with the previous one labelled apart', () => {
    const metric = build()[1]?.cards[0] as MetricCard
    expect(metric.current).toBe(67)
    expect(metric.reference).toBe(60)
    expect(metric.changePercent).toBe(11.67)
  })

  it('carries the band the backend computed, and none when it had none', () => {
    const withBand = build({ bands: new Map([['resting_heart_rate', BAND]]) })[1]?.cards[0] as MetricCard
    expect(withBand.band).toBe(BAND)
    const without = build()[1]?.cards[0] as MetricCard
    expect(without.band).toBeNull()
  })

  it('writes no sentence on the card', () => {
    const metric = build({ bands: new Map([['resting_heart_rate', BAND]]) })[1]?.cards[0]
    expect(Object.keys(metric ?? {})).not.toContain('notes')
  })

  it('draws no chart for a metric with no points, and says why', () => {
    const sections = build({
      payload: payload([{ key: 'exercise_fitness', label: '运动与体能', cards: [card({ metric: 'workout_count', ...NO_POINTS })] }]),
    })
    const only = sections[1]?.cards[0] as UnavailableCard
    expect(only.kind).toBe('unavailable')
    expect(only.reason).toContain('不补 0')
  })
})

describe('the sleep card', () => {
  const sleepGroup = {
    key: 'sleep', label: '睡眠',
    cards: [
      card({ metric: 'sleep_total', category: 'sleep', unit: 'min', current_value: 450, sparkline: [{ date: '2026-11-12', value: 450 }] }),
      card({ metric: 'sleep_core', category: 'sleep', unit: 'min', sparkline: [{ date: '2026-11-12', value: 200 }] }),
      card({ metric: 'sleep_deep', category: 'sleep', unit: 'min', sparkline: [{ date: '2026-11-12', value: 50 }] }),
      card({ metric: 'sleep_rem', category: 'sleep', unit: 'min', sparkline: [{ date: '2026-11-12', value: 48.8 }] }),
      card({ metric: 'sleep_awake', category: 'sleep', unit: 'min', sparkline: [{ date: '2026-11-12', value: 7 }] }),
    ],
  }

  it('is one card for the night, not a card per stage', () => {
    const sections = build({ payload: payload([sleepGroup]) })
    const keys = (sections[1]?.cards ?? []).map((c) => c.key)
    expect(keys).toEqual(['sleep', 'sleep_awake'])
    expect(keys).not.toContain('sleep_core')
    expect(keys).not.toContain('sleep_total')
  })

  it('shows the average sleep per day, not the median the backend sent', () => {
    const sleep = build({
      payload: payload([{ ...sleepGroup, cards: [card({
        metric: 'sleep_total', category: 'sleep', unit: 'min', current_value: 401.5085,
        sparkline: [{ date: '2026-11-10', value: 360 }, { date: '2026-11-11', value: 420 }, { date: '2026-11-12', value: 390 }],
      })] }]),
    })[1]?.cards[0] as SleepCard
    expect(sleep.dailyAverage).toBe(6.5)
  })

  it('averages the days it has, and leaves out the days it has not', () => {
    const sleep = build({
      payload: payload([{ ...sleepGroup, cards: [card({
        metric: 'sleep_total', category: 'sleep', unit: 'min',
        sparkline: [{ date: '2026-11-10', value: 360 }, { date: '2026-11-12', value: 420 }],
      })] }]),
    })[1]?.cards[0] as SleepCard
    /* one night of the two has no record; it is not a night of zero sleep */
    expect(sleep.dailyAverage).toBe(6.5)
  })

  it('compares with the window before, measured the same way', () => {
    const sleep = build({
      payload: payload([{ ...sleepGroup, cards: [card({
        metric: 'sleep_total', category: 'sleep', unit: 'min',
        sparkline: [{ date: '2026-11-10', value: 360 }, { date: '2026-11-11', value: 420 }],
      })] }]),
      sleepReference: [{ date: '2026-11-03', value: 300 }, { date: '2026-11-04', value: 340 }],
    })[1]?.cards[0] as SleepCard
    expect(sleep.dailyAverage).toBe(6.5)
    expect(sleep.dailyAverageReference).toBeCloseTo(5.333333, 6)
    expect(sleep.dailyAverageChangePercent).toBeCloseTo(21.875, 6)
  })

  it('has no comparison when there is no window before to compare with', () => {
    const sleep = build({ payload: payload([sleepGroup]) })[1]?.cards[0] as SleepCard
    expect(sleep.dailyAverageReference).toBeNull()
    expect(sleep.dailyAverageChangePercent).toBeNull()
  })

  it('is in hours everywhere, the bars included', () => {
    const sleep = build({ payload: payload([sleepGroup]) })[1]?.cards[0] as SleepCard
    expect(sleep.unit).toBe('h')
    /* 450 minutes is 7.5 hours; the stack still reaches the night's total */
    expect(sleep.rows[0]?.parts).toEqual([200 / 60, 50 / 60, 48.8 / 60])
    expect(sleep.rows[0]?.remainder).toBeCloseTo(151.2 / 60, 10)
  })

  it('keeps a night with no unclassified part without one', () => {
    const sleep = build({
      payload: payload([{ ...sleepGroup, cards: [
        card({ metric: 'sleep_total', category: 'sleep', unit: 'min', sparkline: [{ date: '2026-11-12', value: 300 }] }),
        card({ metric: 'sleep_core', category: 'sleep', unit: 'min', sparkline: [{ date: '2026-11-12', value: 200 }] }),
        card({ metric: 'sleep_deep', category: 'sleep', unit: 'min', sparkline: [{ date: '2026-11-12', value: 60 }] }),
        card({ metric: 'sleep_rem', category: 'sleep', unit: 'min', sparkline: [{ date: '2026-11-12', value: 40 }] }),
      ] }]),
    })[1]?.cards[0] as SleepCard
    expect(sleep.rows[0]?.remainder).toBeNull()
  })

  it('draws nothing when the window has no sleep at all', () => {
    const sections = build({ payload: payload([{ key: 'sleep', label: '睡眠', cards: [card({ metric: 'sleep_total', category: 'sleep', unit: 'min', sparkline: [] })] }]) })
    expect(sections[1]?.cards[0]?.kind).toBe('unavailable')
  })
})

describe('the routine card', () => {
  it('is an empty state that says why there is no heatmap', () => {
    expect(ROUTINE_CARD.kind).toBe('unavailable')
    expect(ROUTINE_CARD.reason).toContain('没有逐日序列')
  })

  it('sits with the behaviour metrics, in the backend order', () => {
    const sections = build({
      payload: payload([{ key: 'daily_activity', label: '日常活动', cards: [card({ metric: 'stand_hours', category: 'daily_activity', unit: 'h' })] }]),
    })
    expect(sections[1]?.cards.map((c) => c.key)).toEqual(['routine', 'stand_hours'])
  })
})

describe('the cards of a section', () => {
  it('are one list, with or without data, in the order the backend sent them', () => {
    const sections = build({
      payload: payload([{ key: 'exercise_fitness', label: '运动与体能', cards: [
        card({ metric: 'exercise_time', category: 'exercise_fitness', unit: 'min' }),
        card({ metric: 'workout_count', category: 'exercise_fitness', unit: 'count', ...NO_POINTS }),
      ] }]),
    })
    expect(sections[1]?.cards.map((c) => c.key)).toEqual(['exercise_time', 'workout_count'])
    expect(sections[1]?.cards[1]?.kind).toBe('unavailable')
  })

  it('is the backend order, so a section with no data still has its cards', () => {
    const sections = build({
      payload: payload([{ key: 'exercise_fitness', label: '运动与体能', cards: [
        card({ metric: 'workout_count', category: 'exercise_fitness', unit: 'count', ...NO_POINTS }),
      ] }]),
    })
    expect(sections[1]?.cards).toHaveLength(1)
  })
})
