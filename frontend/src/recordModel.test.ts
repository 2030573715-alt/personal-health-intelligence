import { describe, expect, it } from 'vitest'

import { coverageSummary, groupSources, kindLabel, limitationOf, limitedComparability, sourceDetail } from './recordModel'
import type { V3Coverage, V3Devices } from './api/v3'

/* The devices endpoint as the backend returns it for this record: 34 rows for
   nine sources, because a phone reports once for itself and once per pair of
   headphones that wrote through it. */
const devices: V3Devices = {
  watch_device_handover_note: 'S5 与 S11 作为同一来源组分析。',
  watch_transitions: [],
  comparability: [
    { metric: 'heart_rate', status: 'comparable', first_date: '2024-08-06', note: '同一来源组内可比。' },
    { metric: 'oxygen_saturation', status: 'partially_comparable', first_date: '2026-08-29', note: '血氧只在 2026-08-29 后有记录。' },
    { metric: 'wrist_temperature', status: 'partially_comparable', first_date: '2026-08-30', note: '腕温只有 S11 阶段数据。' },
  ],
  sources: [
    { source_name: 'yh的iWatch Series5', device_name: 'Apple Watch', hardware: 'Watch5,2', kind: 'watch', record_count: 824853, first_date: '2024-08-29', last_date: '2026-09-06' },
    { source_name: 'yh的iWatch Series5', device_name: null, hardware: null, kind: 'watch', record_count: 451420, first_date: '2024-08-29', last_date: '2026-09-06' },
    { source_name: 'yh的iPhone15pm', device_name: 'iPhone', hardware: 'iPhone16,2', kind: 'iphone', record_count: 316405, first_date: '2024-06-28', last_date: '2026-12-16' },
    { source_name: 'yh的iWatch Series11', device_name: 'Apple Watch', hardware: 'Watch7,18', kind: 'watch', record_count: 154392, first_date: '2026-08-11', last_date: '2026-12-16' },
    { source_name: 'iPhoneX', device_name: 'iPhone', hardware: 'iPhone10,3', kind: 'iphone', record_count: 88375, first_date: '2023-05-29', last_date: '2025-05-04' },
    { source_name: 'yh的iWatch Series11', device_name: null, hardware: null, kind: 'watch', record_count: 63352, first_date: '2026-08-27', last_date: '2026-12-16' },
    { source_name: '华为运动健康', device_name: null, hardware: null, kind: 'other', record_count: 23574, first_date: '2024-08-05', last_date: '2024-08-31' },
    { source_name: 'yh的iPhone15pm', device_name: 'AirPods 4 (ANC)', hardware: null, kind: 'iphone', record_count: 11048, first_date: '2026-03-21', last_date: '2026-12-16' },
    { source_name: 'yh的iPhone15pm', device_name: 'Baseus AirGo AS01', hardware: null, kind: 'iphone', record_count: 6431, first_date: '2024-12-21', last_date: '2026-08-11' },
    { source_name: 'yh的iPhone15pm', device_name: 'picun F6', hardware: null, kind: 'iphone', record_count: 3213, first_date: '2024-09-26', last_date: '2026-04-21' },
    { source_name: 'iPhoneX', device_name: 'EarPods', hardware: null, kind: 'iphone', record_count: 1274, first_date: '2023-06-08', last_date: '2024-09-16' },
    { source_name: 'yh的iPhone15pm', device_name: null, hardware: null, kind: 'iphone', record_count: 394, first_date: '2024-08-11', last_date: '2026-09-14' },
    { source_name: 'Keep', device_name: null, hardware: null, kind: 'other', record_count: 50, first_date: '2024-11-28', last_date: '2024-12-24' },
    { source_name: 'yh的iWatch Series5', device_name: 'Baseus AirGo AS01', hardware: null, kind: 'watch', record_count: 20, first_date: '2024-12-24', last_date: '2025-09-29' },
    { source_name: '血氧', device_name: 'Apple Watch', hardware: 'Watch7,18', kind: 'watch', record_count: 16, first_date: '2026-09-08', last_date: '2026-09-27' },
    { source_name: '健康', device_name: null, hardware: null, kind: 'other', record_count: 3, first_date: '2024-08-29', last_date: '2025-09-18' },
    { source_name: '健身', device_name: null, hardware: null, kind: 'other', record_count: 3, first_date: '2024-10-14', last_date: '2024-11-21' },
  ],
}

const coverage: V3Coverage = {
  as_of: '2026-12-16',
  window_days: 30,
  algorithm_version: '3.0.0',
  rule_version: 'factor-rules-3.0.0',
  items: [
    { metric: 'heart_rate', label: '心率', unit: 'count/min', is_core: true, sparse: false, first_date: '2024-08-06', latest_date: '2026-12-16', total_valid_days: 847, recent_valid_days: 30, recent_window_days: 30, recent_coverage_ratio: 1, minimum_valid_days: 15, sufficient: true },
    { metric: 'vo2max', label: '最大摄氧量', unit: 'mL/min·kg', is_core: true, sparse: true, first_date: '2024-10-13', latest_date: '2026-12-15', total_valid_days: 76, recent_valid_days: 5, recent_window_days: 30, recent_coverage_ratio: 0.17, minimum_valid_days: 20, sufficient: false },
    { metric: 'sleep_inbed', label: '卧床时间', unit: 'min', is_core: false, sparse: true, first_date: '2024-08-29', latest_date: '2026-08-29', total_valid_days: 708, recent_valid_days: 0, recent_window_days: 30, recent_coverage_ratio: 0, minimum_valid_days: 15, sufficient: false },
    { metric: 'oxygen_saturation', label: '血氧', unit: '%', is_core: false, sparse: true, first_date: '2026-08-29', latest_date: '2026-12-16', total_valid_days: 110, recent_valid_days: 30, recent_window_days: 30, recent_coverage_ratio: 1, minimum_valid_days: 20, sufficient: true },
  ],
}

describe('data sources, grouped by source', () => {
  it('keeps every source the backend knows, including the small ones', () => {
    const groups = groupSources(devices)
    expect(groups.map((g) => g.name)).toEqual([
      'yh的iWatch Series5', 'yh的iPhone15pm', 'yh的iWatch Series11', 'iPhoneX', '华为运动健康', 'Keep', '血氧', '健康', '健身',
    ])
    /* a source with three records is still a source */
    expect(groups.some((g) => g.name === '健身' && g.records === 3)).toBe(true)
  })

  it('counts every record, so nothing is lost by grouping', () => {
    const groups = groupSources(devices)
    const total = devices.sources.reduce((sum, row) => sum + row.record_count, 0)
    expect(groups.reduce((sum, g) => sum + g.records, 0)).toBe(total)
  })

  it('prints one phone once, not once per pair of headphones', () => {
    const groups = groupSources(devices)
    const phone = groups.filter((g) => g.name === 'yh的iPhone15pm')
    expect(phone).toHaveLength(1)
    /* its own records plus the accessories that wrote through it */
    expect(phone[0]?.records).toBe(316405 + 11048 + 6431 + 3213 + 394)
    expect(phone[0]?.hardware).toEqual(['iPhone16,2'])
    expect(phone[0]?.devices).toEqual(['iPhone', 'AirPods 4 (ANC)', 'Baseus AirGo AS01', 'picun F6'])
  })

  it('orders by records, largest first', () => {
    const records = groupSources(devices).map((g) => g.records)
    expect(records).toEqual([...records].sort((a, b) => b - a))
  })

  it('spans the whole record for a source, across its rows', () => {
    const watch = groupSources(devices).find((g) => g.name === 'yh的iWatch Series5')
    expect(watch?.firstDate).toBe('2024-08-29')
    expect(watch?.lastDate).toBe('2026-09-06')
  })

  it('names a source that has neither hardware nor accessories', () => {
    const keep = groupSources(devices).find((g) => g.name === 'Keep')
    expect(keep?.hardware).toEqual([])
    expect(keep?.devices).toEqual([])
    expect(sourceDetail(keep!)).toBe('')
  })

  it('counts the device names the backend returned, without calling them accessories', () => {
    const phone = groupSources(devices).find((g) => g.name === 'yh的iPhone15pm')
    expect(sourceDetail(phone!)).toBe('iPhone16,2 · 4 个设备')
  })

  it('is empty for a record with no sources', () => {
    expect(groupSources(null)).toEqual([])
    expect(groupSources({ ...devices, sources: [] })).toEqual([])
  })

  it('gives a nameless source a name rather than dropping it', () => {
    const rows = [{ ...devices.sources[0], source_name: null }]
    expect(groupSources({ ...devices, sources: rows })[0]?.name).toBe('未命名来源')
  })

  it('names each kind in Chinese', () => {
    expect(kindLabel('watch')).toBe('手表')
    expect(kindLabel('iphone')).toBe('手机')
    expect(kindLabel('other')).toBe('其他')
    /* a kind the backend adds later is shown as it is, not hidden */
    expect(kindLabel('tablet')).toBe('tablet')
  })
})

describe('coverage, counted once', () => {
  it('counts the sufficient items against the total', () => {
    const summary = coverageSummary(coverage)
    expect(summary?.total).toBe(4)
    expect(summary?.sufficient).toBe(2)
    expect(summary?.asOf).toBe('2026-12-16')
    expect(summary?.windowDays).toBe(30)
  })

  it('lists the items that are sparse or short, in backend order', () => {
    expect(coverageSummary(coverage)?.limited.map((i) => i.metric)).toEqual(['vo2max', 'sleep_inbed', 'oxygen_saturation'])
  })

  it('says why an item is limited, in the backend terms', () => {
    const limited = coverageSummary(coverage)!.limited
    expect(limitationOf(limited[0]!)).toBe('数据不足，不评分、不作趋势结论')
    /* sparse but still enough: not a shortfall */
    expect(limitationOf(limited[2]!)).toBe('稀疏，但达到最低要求')
  })

  it('has nothing to say without coverage', () => {
    expect(coverageSummary(null)).toBeNull()
  })
})

describe('comparability', () => {
  it('lists only the metrics that cannot be compared across the record', () => {
    expect(limitedComparability(devices).map((i) => i.metric)).toEqual(['oxygen_saturation', 'wrist_temperature'])
  })

  it('is empty without devices', () => {
    expect(limitedComparability(null)).toEqual([])
  })
})
