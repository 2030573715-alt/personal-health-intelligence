import { describe, expect, it } from 'vitest'

import {
  LINE_MIN_COVERAGE,
  SLEEP_STAGES,
  chartKindFor,
  completeAxis,
  isSleepStage,
  sleepStack,
  stackCoverage,
  type SeriesPoint,
} from './trendCharts'

/** `count` consecutive days starting at `start`, so the span equals the count. */
function days(count: number, value: number | null = 60, start = '2026-01-01'): SeriesPoint[] {
  const base = Date.parse(`${start}T00:00:00Z`)
  return Array.from({ length: count }, (_, i) => ({
    date: new Date(base + i * 86_400_000).toISOString().slice(0, 10),
    value,
  }))
}

const at = (date: string, value: number | null): SeriesPoint => ({ date, value })

describe('which chart a metric gets', () => {
  it('gives a daily total a bar per day', () => {
    for (const metric of ['steps', 'active_energy', 'exercise_time', 'stand_hours', 'workout_count']) {
      expect(chartKindFor(metric, days(3))).toBe('bar')
    }
  })

  it('gives a night of sleep a bar, because the minutes add up across the night', () => {
    for (const metric of ['sleep_total', 'sleep_core', 'sleep_deep', 'sleep_rem', 'sleep_awake', 'sleep_inbed']) {
      expect(chartKindFor(metric, days(30, 400))).toBe('bar')
    }
  })

  it('gives a daily reading a line when most of the span was measured', () => {
    expect(chartKindFor('resting_heart_rate', days(90))).toBe('line')
    expect(chartKindFor('heart_rate', days(7))).toBe('line')
    expect(chartKindFor('environmental_audio', days(30))).toBe('line')
  })

  it('gives a reading that skips days dots, because a line would run through unmeasured days', () => {
    // 12 readings across 90 days: 13% of the span
    const sparse = days(90).filter((_, i) => i % 8 === 0)
    expect(chartKindFor('vo2max', sparse)).toBe('scatter')
    expect(chartKindFor('sleeping_breathing_disturbances', sparse)).toBe('scatter')
  })

  it('judges by how much of the span was measured, not by how many points there are', () => {
    // seven readings in seven days is a week of daily measurements: a line
    expect(chartKindFor('wrist_temperature', days(7))).toBe('line')
    // seven readings spread over a month is not
    const spread = days(30).filter((_, i) => i % 4 === 0)
    expect(chartKindFor('wrist_temperature', spread)).toBe('scatter')
  })

  it('switches to dots exactly below the coverage threshold', () => {
    // three of four days is 75%: still a line
    expect(chartKindFor('heart_rate', [at('2026-03-01', 1), at('2026-03-02', 1), at('2026-03-04', 1)])).toBe('line')
    // three of five days is 60%
    expect(chartKindFor('heart_rate', [at('2026-03-01', 1), at('2026-03-02', 1), at('2026-03-05', 1)])).toBe('scatter')
    expect(LINE_MIN_COVERAGE).toBe(0.75)
  })

  it('always draws HRV and oxygen as dots, however densely they were taken', () => {
    expect(chartKindFor('hrv_sdnn', days(90))).toBe('scatter')
    expect(chartKindFor('oxygen_saturation', days(7))).toBe('scatter')
  })

  it('gives a single reading one dot, not a line', () => {
    expect(chartKindFor('vo2max', [at('2026-03-01', 41)])).toBe('scatter')
  })

  it('counts only the points that carry a value', () => {
    const withNulls = [at('2026-03-01', 1), at('2026-03-02', null), at('2026-03-03', 2), at('2026-03-04', null), at('2026-03-05', 3)]
    // 3 of 5 days: 60%
    expect(chartKindFor('heart_rate', withNulls)).toBe('scatter')
    expect(chartKindFor('steps', withNulls)).toBe('bar')
  })

  it('gives no chart to a metric with nothing to draw', () => {
    expect(chartKindFor('workout_count', [])).toBeNull()
    expect(chartKindFor('sleep_inbed', [at('2026-03-01', null), at('2026-03-02', null)])).toBeNull()
  })

  it('does not trust a date it cannot read', () => {
    // a broken date is not a span, so the series is dots rather than a line
    expect(chartKindFor('heart_rate', [at('not-a-date', 1), at('2026-03-01', 2), at('2026-03-02', 3)])).toBe('scatter')
  })

  it('knows the sleep stages', () => {
    expect([...SLEEP_STAGES]).toEqual(['sleep_core', 'sleep_deep', 'sleep_rem'])
    expect(isSleepStage('sleep_deep')).toBe(true)
    expect(isSleepStage('sleep_total')).toBe(false)
  })
})

describe('a complete date axis', () => {
  it('fills the days the backend left out with nulls, never with zeros', () => {
    const axis = completeAxis([at('2026-03-01', 60), at('2026-03-04', 64)])
    expect(axis).toEqual([
      { date: '2026-03-01', value: 60 },
      { date: '2026-03-02', value: null },
      { date: '2026-03-03', value: null },
      { date: '2026-03-04', value: 64 },
    ])
    // the gap is a gap, not a measurement
    expect(axis.filter((p) => p.value === null)).toHaveLength(2)
    expect(axis.some((p) => p.value === 0)).toBe(false)
  })

  it('leaves a run with no gaps alone', () => {
    const run = days(4)
    expect(completeAxis(run)).toEqual(run)
  })

  it('sorts by date and keeps a null that was sent', () => {
    const axis = completeAxis([at('2026-03-03', 5), at('2026-03-01', null), at('2026-03-02', 3)])
    expect(axis.map((p) => p.date)).toEqual(['2026-03-01', '2026-03-02', '2026-03-03'])
    expect(axis.map((p) => p.value)).toEqual([null, 3, 5])
  })

  it('has nothing to build from an empty series', () => {
    expect(completeAxis([])).toEqual([])
    expect(completeAxis([at('2026-03-01', null)])).toEqual([{ date: '2026-03-01', value: null }])
  })

  it('refuses to build an axis from a date that cannot be read', () => {
    // a broken date would otherwise turn into 1970 and stretch the axis
    const broken = [at('not-a-date', 1), at('2026-03-01', 2)]
    expect(completeAxis(broken).map((p) => p.date)).toEqual(['2026-03-01', 'not-a-date'])
  })

  it('refuses to build an axis across an impossible span', () => {
    const far = [at('1990-01-01', 1), at('2026-03-01', 2)]
    // no 36-year axis: the points are returned as they came, sorted
    expect(completeAxis(far)).toHaveLength(2)
  })
})

describe('a sleep stack that does not pretend to be the whole night', () => {
  it('carries the part of the total the stages do not account for', () => {
    // total 450, stages 200 + 50 + 48.8 = 298.8 → 151.2 unclassified
    const rows = sleepStack(
      [at('2026-11-12', 450)],
      [[at('2026-11-12', 200)], [at('2026-11-12', 50)], [at('2026-11-12', 48.8)]],
    )
    expect(rows).toEqual([{ date: '2026-11-12', parts: [200, 50, 48.8], hasTotal: true, remainder: 151.2 }])
  })

  it('has no remainder at all on a night the stages do account for', () => {
    const rows = sleepStack(
      [at('2026-09-18', 332.4)],
      [[at('2026-09-18', 163.7)], [at('2026-09-18', 74.3)], [at('2026-09-18', 94.4)]],
    )
    expect(rows[0]?.remainder).toBeNull()
  })

  it('keeps a night whose stages add up to a thousandth of a minute more than the total', () => {
    // The backend rounds each night to three decimals, so a night the stages
    // account for can come back with the stages summing to 0.001 more than
    // the total (2026-09-19 and seventeen other nights in the current data).
    // That is rounding, not a contradiction: the night is kept, with no
    // remainder, rather than dropped as stages exceeding the total.
    const rows = sleepStack(
      [at('2026-09-19', 497.683)],
      [[at('2026-09-19', 245.567)], [at('2026-09-19', 78.35)], [at('2026-09-19', 173.767)]],
    )
    expect(rows).toHaveLength(1)
    expect(rows[0]?.hasTotal).toBe(true)
    expect(rows[0]?.remainder).toBeNull()
  })

  it('keeps a night whose stage was not measured whole: the missing stage is part of what was not classified', () => {
    // 2026-11-09 in the data: total 351.53, core 61.77, deep 19.08, no REM.
    // 351.53 - (61.77 + 19.08) = 270.68, which is that night's unclassified
    // sleep exactly. The night is not a stack with a hole in it.
    const rows = sleepStack(
      [at('2026-11-09', 351.53)],
      [[at('2026-11-09', 61.77)], [at('2026-11-09', 19.08)], []],
    )
    expect(rows[0]?.parts).toEqual([61.77, 19.08, null])
    expect(rows[0]?.remainder).toBeCloseTo(270.68, 6)
    // the stack still reaches the total, and the missing stage is no bar at all
    const measured = rows[0]?.parts.filter((v): v is number => v !== null) ?? []
    expect(measured.reduce((a, b) => a + b, 0) + (rows[0]?.remainder ?? 0)).toBeCloseTo(351.53, 6)
    expect(rows[0]?.parts.some((v) => v === 0)).toBe(false)
  })

  it('has no remainder when a stage is missing and the rest already exceeds the total', () => {
    const rows = sleepStack(
      [at('2026-03-01', 100)],
      [[at('2026-03-01', 70)], [at('2026-03-01', 60)], []],
    )
    expect(rows[0]?.remainder).toBeNull()
  })

  it('has no remainder on a night with no total', () => {
    const rows = sleepStack(
      [at('2026-03-01', 400), at('2026-03-02', null)],
      [
        [at('2026-03-01', 200), at('2026-03-02', 180)],
        [at('2026-03-01', 100), at('2026-03-02', 90)],
        [at('2026-03-01', 100), at('2026-03-02', 90)],
      ],
    )
    expect(rows.map((r) => r.remainder)).toEqual([null, null])
    expect(rows.map((r) => r.hasTotal)).toEqual([true, false])
  })

  it('does not invent a negative remainder when the stages exceed the total by more than rounding', () => {
    const rows = sleepStack(
      [at('2026-03-01', 100)],
      [[at('2026-03-01', 60)], [at('2026-03-01', 60)], [at('2026-03-01', 60)]],
    )
    expect(rows[0]?.remainder).toBeNull()
    expect(rows[0]?.hasTotal).toBe(true)
  })

  it('spans every night between the first and the last, gaps included', () => {
    const rows = sleepStack(
      [at('2026-03-01', 400), at('2026-03-04', 380)],
      [
        [at('2026-03-01', 200), at('2026-03-04', 190)],
        [at('2026-03-01', 100), at('2026-03-04', 90)],
        [at('2026-03-01', 100), at('2026-03-04', 90)],
      ],
    )
    expect(rows.map((r) => r.date)).toEqual(['2026-03-01', '2026-03-02', '2026-03-03', '2026-03-04'])
    expect(rows[1]?.parts).toEqual([null, null, null])
    expect(rows[1]?.remainder).toBeNull()
    expect(rows[1]?.hasTotal).toBe(false)
  })

  it('reports how often the stages fall short, for a caption', () => {
    const rows = sleepStack(
      [at('2026-03-01', 300), at('2026-03-02', 300), at('2026-03-03', 450)],
      [
        [at('2026-03-01', 100), at('2026-03-02', 100), at('2026-03-03', 100)],
        [at('2026-03-01', 100), at('2026-03-02', 100), at('2026-03-03', 100)],
        [at('2026-03-01', 100), at('2026-03-02', 100), at('2026-03-03', 98.8)],
      ],
    )
    const c = stackCoverage(rows)
    expect(c.nights).toBe(3)
    expect(c.withRemainder).toBe(1)
    expect(c.largest).toBeCloseTo(151.2, 6)
  })

  it('counts every night with a total, whether or not it has a gap', () => {
    // 2026-09-19: the stages sum to 0.001 more than the total. It is still a
    // night, and it is still counted.
    const rows = sleepStack(
      [at('2026-09-18', 332.4), at('2026-09-19', 497.683)],
      [
        [at('2026-09-18', 163.7), at('2026-09-19', 245.567)],
        [at('2026-09-18', 74.3), at('2026-09-19', 78.35)],
        [at('2026-09-18', 94.4), at('2026-09-19', 173.767)],
      ],
    )
    expect(stackCoverage(rows)).toEqual({ nights: 2, withRemainder: 0, largest: 0 })
  })

  it('reports nothing for a stack with no totals', () => {
    expect(stackCoverage([])).toEqual({ nights: 0, withRemainder: 0, largest: 0 })
  })
})
