import { describe, expect, it } from 'vitest'

import { barOption, lineOption, radarOption, scatterOption, sleepStackOption, stackSeparatorWidth } from './options'
import type { SeriesPoint, StackRow } from '../trendCharts'

const at = (date: string, value: number | null): SeriesPoint => ({ date, value })

/* jsdom has no canvas, so a chart cannot be drawn in these tests. What is
   tested here is the option object: what it draws, from which values, and
   what it refuses to draw. */
function series(option: ReturnType<typeof lineOption>) {
  return option.series as Array<Record<string, unknown>>
}
function dataOf(option: ReturnType<typeof lineOption>) {
  return series(option)[0]?.data as Array<number | null>
}

describe('a line', () => {
  const points = [at('2026-03-01', 60), at('2026-03-02', 64), at('2026-03-04', 62)]

  it('draws the values the backend sent, with the missing day left as null', () => {
    const option = lineOption({ points, label: '静息心率', unit: 'count/min', color: '#e66b72' })
    expect(dataOf(option)).toEqual([60, 64, null, 62])
    expect((option.xAxis as { data: string[] }).data).toEqual(['2026-03-01', '2026-03-02', '2026-03-03', '2026-03-04'])
  })

  it('never fills a gap: no zero, and the line breaks there', () => {
    const option = lineOption({ points, label: '静息心率', unit: 'count/min', color: '#e66b72' })
    expect(dataOf(option)).not.toContain(0)
    expect(series(option)[0]?.connectNulls).toBe(false)
  })

  it('smooths the path without changing the values', () => {
    const option = lineOption({ points, label: '静息心率', unit: 'count/min', color: '#e66b72' })
    expect(series(option)[0]?.smooth).toBe(true)
    /* the curve is kept between neighbouring points, so it cannot climb above a
       reading the data does not contain */
    expect(series(option)[0]?.smoothMonotone).toBe('x')
    expect(dataOf(option).filter((v) => v !== null)).toEqual([60, 64, 62])
  })

  it('draws a band only from bounds the backend computed', () => {
    const withBand = lineOption({
      points, label: '静息心率', unit: 'count/min', color: '#e66b72',
      band: { center: 67, low: 64, high: 69.75, sufficient: true, windowLabel: '90 天' },
    })
    const area = series(withBand)[0]?.markArea as { data: Array<Array<{ yAxis: number }>> }
    expect(area.data[0]?.map((d) => d.yAxis)).toEqual([64, 69.75])
  })

  it('draws no band when the backend said the window had too few valid days', () => {
    const option = lineOption({
      points, label: '静息心率', unit: 'count/min', color: '#e66b72',
      band: { center: null, low: null, high: null, sufficient: false, windowLabel: '90 天' },
    })
    expect(series(option)[0]?.markArea).toBeUndefined()
  })

  it('draws no band when it was never given one', () => {
    const option = lineOption({ points, label: '静息心率', unit: 'count/min', color: '#e66b72' })
    expect(series(option)[0]?.markArea).toBeUndefined()
  })

  it('prints the real value in the tooltip, and the band when there is one', () => {
    const option = lineOption({
      points, label: '静息心率', unit: 'count/min', color: '#e66b72',
      band: { center: 67, low: 64, high: 69.75, sufficient: true, windowLabel: '90 天' },
    })
    const format = (option.tooltip as { formatter: (raw: unknown) => string }).formatter
    const onAValue = format([{ axisValue: '2026-03-02' }])
    expect(onAValue).toContain('2026-03-02')
    expect(onAValue).toContain('64 次/分')
    expect(onAValue).toContain('64–69.75')
    /* a day with no reading says so, rather than showing a number */
    expect(format([{ axisValue: '2026-03-03' }])).toContain('—')
  })
})

describe('a bar per day', () => {
  it('draws one bar per day, and no bar on a day without a value', () => {
    const option = barOption({
      points: [at('2026-03-01', 7000), at('2026-03-03', 9000)],
      label: '步数', unit: 'count', color: '#e99a43',
    })
    expect(dataOf(option)).toEqual([7000, null, 9000])
    expect(series(option)[0]?.type).toBe('bar')
  })

  it('measures bar height from zero, so lengths stay comparable', () => {
    const option = barOption({ points: [at('2026-03-01', 7000), at('2026-03-03', 9000)], label: '步数', unit: 'count', color: '#e99a43' })
    expect((option.yAxis as { scale: boolean }).scale).toBe(false)
  })

  it('does not let a small range be flattened to whole numbers', () => {
    const option = barOption({ points: [at('2026-03-01', 1.3), at('2026-03-03', 1.5)], label: '睡眠呼吸紊乱', unit: 'count', color: '#648edb' })
    const label = (option.yAxis as { axisLabel: { formatter: (v: number) => string } }).axisLabel.formatter
    expect(label(1.4)).toBe('1.4')
  })

  it('prints the real value in the tooltip', () => {
    const option = barOption({ points: [at('2026-03-01', 7000)], label: '步数', unit: 'count', color: '#e99a43' })
    const format = (option.tooltip as { formatter: (raw: unknown) => string }).formatter
    expect(format([{ axisValue: '2026-03-01' }])).toContain('7,000 次')
  })
})

describe('dots', () => {
  it('draws points and no line', () => {
    const option = scatterOption({
      points: [at('2026-03-01', 41), at('2026-03-05', 42)],
      label: '最大摄氧量', unit: 'mL/min·kg', color: '#45a879',
    })
    expect(series(option)[0]?.type).toBe('scatter')
    expect(dataOf(option)).toEqual([41, null, null, null, 42])
    expect(series(option)[0]?.lineStyle).toBeUndefined()
  })
})

describe('a separator the bars can survive', () => {
  /* a quarter of nights, as the 90-day window draws */
  const rows: StackRow[] = Array.from({ length: 90 }, (_, i) => ({
    date: new Date(Date.UTC(2026, 8, 18 + i)).toISOString().slice(0, 10),
    parts: [200, 60, 90],
    hasTotal: true,
    remainder: null,
  }))

  it('separates the parts when a bar has room for its colour', () => {
    // 90 nights in a 1070px plot: about 11px a bar
    expect(stackSeparatorWidth(1124, 90)).toBe(1)
  })

  it('drops the separator when a bar would be a sliver', () => {
    // 90 nights on a phone: about 3px a bar, and a 1px separator eats it
    expect(stackSeparatorWidth(358, 90)).toBe(0)
  })

  it('drops the separator for a width it cannot use', () => {
    expect(stackSeparatorWidth(0, 90)).toBe(0)
    expect(stackSeparatorWidth(-10, 90)).toBe(0)
    expect(stackSeparatorWidth(Number.NaN, 90)).toBe(0)
    expect(stackSeparatorWidth(1000, 0)).toBe(0)
  })

  it('draws no hairline on a stack too narrow to carry one', () => {
    const option = sleepStackOption({ rows, colors: ['#a', '#b', '#c', '#d'], separator: '#fff', containerWidth: 358 })
    for (const s of series(option)) {
      expect((s.itemStyle as { borderWidth: number }).borderWidth).toBe(0)
    }
  })
})

describe('the night as a stack', () => {
  const rows: StackRow[] = [
    // the stages account for the whole night: no unclassified part at all
    { date: '2026-11-11', parts: [200, 60, 90], hasTotal: true, remainder: null },
    { date: '2026-11-12', parts: [200, 50, 48.8], hasTotal: true, remainder: 151.2 },
    { date: '2026-11-13', parts: [null, null, null], hasTotal: false, remainder: null },
  ]

  it('stacks the three stages and the unclassified part, in that order', () => {
    const option = sleepStackOption({ rows, colors: ['#a', '#b', '#c', '#d'], separator: '#fff', containerWidth: 1124 })
    const names = series(option).map((s) => s.name)
    expect(names).toEqual(['核心睡眠', '深睡', 'REM 睡眠', '未归类睡眠'])
    expect(series(option).every((s) => s.stack === 'night')).toBe(true)
  })

  it('separates the parts with a hairline, because one hue cannot tell four steps apart', () => {
    const option = sleepStackOption({ rows, colors: ['#a', '#b', '#c', '#d'], separator: '#fff', containerWidth: 1124 })
    for (const s of series(option)) {
      const style = s.itemStyle as { borderColor: string; borderWidth: number }
      expect(style.borderColor).toBe('#fff')
      expect(style.borderWidth).toBe(1)
    }
  })

  it('measures the stack from zero', () => {
    const option = sleepStackOption({ rows, colors: ['#a', '#b', '#c', '#d'], separator: '#fff', containerWidth: 1124 })
    expect((option.yAxis as { scale: boolean }).scale).toBe(false)
  })

  it('leaves a stage that was not measured as no bar, and the night with no record empty', () => {
    const option = sleepStackOption({ rows, colors: ['#a', '#b', '#c', '#d'], separator: '#fff', containerWidth: 1124 })
    const [core, deep, rem, rest] = series(option).map((s) => s.data as Array<number | null>)
    expect(rem?.[0]).toBe(90)
    expect(rest?.[1]).toBe(151.2)
    /* the night with no record at all has no bar in any series */
    expect([core?.[2], deep?.[2], rem?.[2], rest?.[2]]).toEqual([null, null, null, null])
  })

  it('prints every part and the total in the tooltip', () => {
    const option = sleepStackOption({ rows, colors: ['#a', '#b', '#c', '#d'], separator: '#fff', containerWidth: 1124 })
    const format = (option.tooltip as { formatter: (raw: unknown) => string }).formatter
    const text = format([{ axisValue: '2026-11-12' }])
    expect(text).toContain('未归类睡眠')
    expect(text).toContain('151.2 分钟')
    expect(text).toContain('合计')
    expect(text).toContain('450 分钟')
    expect(format([{ axisValue: '2026-11-13' }])).toContain('这一晚没有记录')
  })

  it('lists no unclassified part on a night that has none', () => {
    const option = sleepStackOption({ rows, colors: ['#a', '#b', '#c', '#d'], separator: '#fff', containerWidth: 1124 })
    const format = (option.tooltip as { formatter: (raw: unknown) => string }).formatter
    // 2026-11-11: the stages add up to the total
    const text = format([{ axisValue: '2026-11-11' }])
    expect(text).not.toContain('未归类睡眠')
    expect(text).toContain('350 分钟')
  })

  it('names the unclassified part for what it is, not as a fourth stage', () => {
    const option = sleepStackOption({ rows, colors: ['#a', '#b', '#c', '#d'], separator: '#fff', containerWidth: 1124 })
    expect(series(option).map((s) => s.name)).toContain('未归类睡眠')
  })
})

describe('the four dimensions on one scale', () => {
  const dimensions = [
    { key: 'recovery', short: '恢复', score: 65.42, weight: 0.4, color: '#4d8ddb' },
    { key: 'exercise', short: '运动', score: 81.26, weight: 0.3, color: '#e99a43' },
    { key: 'behavior', short: '行为', score: 62.53, weight: 0.2, color: '#36a77a' },
    { key: 'stress', short: '压力', score: 59.39, weight: 0.1, color: '#9276d8' },
  ]

  it('gives every axis the same 0–100 scale', () => {
    const option = radarOption({ dimensions, name: '四维' })
    const indicator = (option.radar as { indicator: Array<{ name: string; min: number; max: number }> }).indicator
    expect(indicator.map((i) => [i.name, i.min, i.max])).toEqual([
      ['恢复', 0, 100], ['运动', 0, 100], ['行为', 0, 100], ['压力', 0, 100],
    ])
  })

  it('plots the scores the backend gave, unrescaled', () => {
    const option = radarOption({ dimensions, name: '四维' })
    const s = series(option)[0] as { data: Array<{ value: Array<number | null> }> }
    expect(s.data[0]?.value).toEqual([65.42, 81.26, 62.53, 59.39])
  })

  it('names each axis in that dimension’s own colour', () => {
    const option = radarOption({ dimensions, name: '四维' })
    const indicator = (option.radar as { indicator: Array<{ color: string }> }).indicator
    expect(indicator.map((i) => i.color)).toEqual(['#4d8ddb', '#e99a43', '#36a77a', '#9276d8'])
  })

  it('leaves a dimension without a score off the shape rather than at zero', () => {
    const option = radarOption({
      dimensions: dimensions.map((d) => (d.key === 'stress' ? { ...d, score: null } : d)),
      name: '四维',
    })
    const s = series(option)[0] as { data: Array<{ value: Array<number | null> }> }
    expect(s.data[0]?.value).toEqual([65.42, 81.26, 62.53, null])
    const format = (option.tooltip as { formatter: (raw: unknown) => string }).formatter
    expect(format({ value: [65.42, 81.26, 62.53, null] })).toContain('数据不足')
  })
})
