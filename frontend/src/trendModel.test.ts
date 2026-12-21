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
    bandsPending: false,
    sleepReference: [],
    ...over,
  })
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

  it('says which dimension has no score rather than plotting it at zero', () => {
    const sections = build({ dimensions: DIMENSIONS.map((d) => (d.dimension_key === 'stress' ? { ...d, score: null } : d)) })
    const radar = sections[0]?.cards[0]
    expect(radar?.kind === 'radar' && radar.notes.join('')).toContain('压力 数据不足')
  })

  it('has nothing to draw when there is no assessment', () => {
    const sections = build({ dimensions: [] })
    expect(sections[0]?.cards).toHaveLength(0)
    expect(sections[0]?.emptyCards[0]?.kind).toBe('unavailable')
  })
})

describe('a metric card', () => {
  it('shows one figure: the current period, with the previous one labelled apart', () => {
    const metric = build()[1]?.cards[0] as MetricCard
    expect(metric.current).toBe(67)
    expect(metric.reference).toBe(60)
    expect(metric.changePercent).toBe(11.67)
  })

  it('explains a gap in the dates', () => {
    const sections = build({
      payload: payload([{ key: 'heart_recovery', label: '心率与恢复', cards: [card({
        metric: 'resting_heart_rate',
        sparkline: [{ date: '2026-03-01', value: 66 }, { date: '2026-03-04', value: 68 }],
        valid_days: 2, calendar_days: 4, coverage_ratio: 0.5,
      })] }]),
    })
    const metric = sections[1]?.cards[0] as MetricCard
    expect(metric.notes.join('')).toContain('有 2 天没有记录')
    expect(metric.notes.join('')).toContain('不补 0')
  })

  it('says where the band came from', () => {
    const sections = build({ bands: new Map([['resting_heart_rate', BAND]]) })
    const metric = sections[1]?.cards[0] as MetricCard
    expect(metric.band).toBe(BAND)
    expect(metric.notes.join('')).toContain('个人基线四分位区间')
    expect(metric.notes.join('')).toContain('64–69.75')
  })

  it('says so when the backend had too few valid days for a band', () => {
    const sections = build({ bands: new Map([['resting_heart_rate', { ...BAND, center: null, low: null, high: null, sufficient: false }]]) })
    const metric = sections[1]?.cards[0] as MetricCard
    expect(metric.notes.join('')).toContain('有效天数不足')
  })

  it('says so when the window has no baseline of its own', () => {
    const metric = build({ window: '7' })[1]?.cards[0] as MetricCard
    expect(metric.notes.join('')).toContain('这个窗口没有对应的个人基线')
  })

  it('says nothing about a band while the bands are still on their way', () => {
    const metric = build({ bandsPending: true })[1]?.cards[0] as MetricCard
    expect(metric.notes.join('')).not.toContain('个人基线')
  })

  it('says nothing about a band on a chart that never carries one', () => {
    // steps are bars: there is no band to explain, or to apologise for
    const sections = build({
      payload: payload([{ key: 'daily_activity', label: '日常活动', cards: [card({ metric: 'steps', category: 'daily_activity', unit: 'count' })] }]),
      bands: new Map([['steps', BAND]]),
    })
    const steps = sections[1]?.cards.find((c) => c.key === 'steps') as MetricCard
    expect(steps.chart).toBe('bar')
    expect(steps.notes.join('')).not.toContain('个人基线')
  })

  it('draws no card at all for a metric with no points', () => {
    const sections = build({
      payload: payload([{ key: 'exercise_fitness', label: '运动与体能', cards: [card({
        metric: 'workout_count', sparkline: [], current_value: null, reference_value: null,
        difference: null, difference_percent: null, trend_label: 'insufficient_data',
        trend_summary: '数据不足，不作趋势判断', sufficient: false, valid_days: 0, coverage_ratio: 0,
      })] }]),
    })
    expect(sections[1]?.cards).toHaveLength(0)
    const only = sections[1]?.emptyCards[0] as UnavailableCard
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
    const cards = sections[1]?.cards ?? []
    const keys = cards.map((c) => c.key)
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
    /* the three nights average 390; the backend's median is 390 too here, so
       a card that showed the median would look the same — the difference is
       shown by the next test */
    expect(sleep.dailyAverage).toBe(390)
  })

  it('averages the days it has, and leaves out the days it has not', () => {
    const sleep = build({
      payload: payload([{ ...sleepGroup, cards: [card({
        metric: 'sleep_total', category: 'sleep', unit: 'min',
        sparkline: [{ date: '2026-11-10', value: 360 }, { date: '2026-11-12', value: 420 }],
      })] }]),
    })[1]?.cards[0] as SleepCard
    /* one night of the two has no record; it is not a night of zero sleep */
    expect(sleep.dailyAverage).toBe(390)
  })

  it('compares with the window before, measured the same way', () => {
    const sleep = build({
      payload: payload([{ ...sleepGroup, cards: [card({
        metric: 'sleep_total', category: 'sleep', unit: 'min',
        sparkline: [{ date: '2026-11-10', value: 360 }, { date: '2026-11-11', value: 420 }],
      })] }]),
      sleepReference: [{ date: '2026-11-03', value: 300 }, { date: '2026-11-04', value: 340 }],
    })[1]?.cards[0] as SleepCard
    expect(sleep.dailyAverage).toBe(390)
    expect(sleep.dailyAverageReference).toBe(320)
    expect(sleep.dailyAverageChangePercent).toBeCloseTo(21.875, 6)
  })

  it('has no comparison when there is no window before to compare with', () => {
    const sleep = build({ payload: payload([sleepGroup]) })[1]?.cards[0] as SleepCard
    expect(sleep.dailyAverageReference).toBeNull()
    expect(sleep.dailyAverageChangePercent).toBeNull()
  })

  it('says how often the stages fall short of the total, and by how much', () => {
    const sleep = build({ payload: payload([sleepGroup]) })[1]?.cards[0] as SleepCard
    expect(sleep.notes.join('')).toContain('1 晚里有 1 晚')
    expect(sleep.notes.join('')).toContain('未能归类')
    expect(sleep.notes.join('')).toContain('151.2')
  })

  it('draws nothing when the window has no sleep at all', () => {
    const sections = build({ payload: payload([{ key: 'sleep', label: '睡眠', cards: [card({ metric: 'sleep_total', category: 'sleep', unit: 'min', sparkline: [] })] }]) })
    expect(sections[1]?.cards).toHaveLength(0)
    expect(sections[1]?.emptyCards[0]?.kind).toBe('unavailable')
  })
})

describe('the routine card', () => {
  it('is an empty state that says why there is no heatmap', () => {
    expect(ROUTINE_CARD.kind).toBe('unavailable')
    expect(ROUTINE_CARD.reason).toContain('没有逐日序列')
  })

  it('sits with the behaviour metrics, among the ones with no data', () => {
    const sections = build({
      payload: payload([{ key: 'daily_activity', label: '日常活动', cards: [card({ metric: 'stand_hours', category: 'daily_activity', unit: 'h' })] }]),
    })
    expect(sections[1]?.cards.map((c) => c.key)).toEqual(['stand_hours'])
    expect(sections[1]?.emptyCards.map((c) => c.key)).toEqual(['routine'])
  })
})

describe('the cards with no data', () => {
  it('are gathered at the end of their section, not spread through the grid', () => {
    const sections = build({
      payload: payload([{ key: 'exercise_fitness', label: '运动与体能', cards: [
        card({ metric: 'exercise_time', category: 'exercise_fitness', unit: 'min' }),
        card({ metric: 'workout_count', category: 'exercise_fitness', unit: 'count', sparkline: [], current_value: null, reference_value: null, difference: null, difference_percent: null, trend_label: 'insufficient_data', trend_summary: '数据不足，不作趋势判断', sufficient: false, valid_days: 0, coverage_ratio: 0 }),
      ] }]),
    })
    expect(sections[1]?.cards.map((c) => c.key)).toEqual(['exercise_time'])
    expect(sections[1]?.emptyCards.map((c) => c.key)).toEqual(['workout_count'])
  })

  it('are gathered even when the section has nothing else', () => {
    const sections = build({
      payload: payload([{ key: 'exercise_fitness', label: '运动与体能', cards: [
        card({ metric: 'workout_count', category: 'exercise_fitness', unit: 'count', sparkline: [], current_value: null, reference_value: null, difference: null, difference_percent: null, trend_label: 'insufficient_data', trend_summary: '数据不足，不作趋势判断', sufficient: false, valid_days: 0, coverage_ratio: 0 }),
      ] }]),
    })
    expect(sections[1]?.cards).toHaveLength(0)
    expect(sections[1]?.emptyCards).toHaveLength(1)
  })
})
