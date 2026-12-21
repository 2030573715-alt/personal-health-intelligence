/* ══ What the record holds, arranged so each fact is stated once ═════════
   The record page drew the same facts in three places: the scoring summary,
   the profile card and the metric table. It also drew a date as if it were a
   timestamp, and listed devices in a way that hid five of the nine sources.

   These functions only group and label what the backend sent. No value is
   recomputed, no row is dropped, and nothing is filled in. */

import type { V3Coverage, V3CoverageItem, V3DeviceSource, V3Devices } from './api/v3'

/* ── data sources ───────────────────────────────────────────────────────── */

/** One source as the reader sees it: every row the backend returned for that
    name, summed, with the devices it came from named.

    The backend returns one row per (source, device, hardware), so a phone
    appears eighteen times: once for itself and once for each pair of
    headphones that reported through it. Listing rows would print the same
    phone eighteen times with "no hardware" beside it, and taking the first
    few rows would hide whole sources. Grouping keeps every record counted
    and every source visible. */
export interface SourceGroup {
  name: string
  kind: string
  records: number
  firstDate: string
  lastDate: string
  /** the hardware identifiers seen for this source, most records first */
  hardware: string[]
  /** the device names the backend returned for this source, most records
      first. This includes the source's own device. */
  devices: string[]
}

const KIND_LABELS: Record<string, string> = {
  watch: '手表',
  iphone: '手机',
  other: '其他',
}

export function kindLabel(kind: string): string {
  return KIND_LABELS[kind] ?? kind
}

/** Every source the backend knows, grouped by name and ordered by records.
    Nothing is filtered: a source with three records is still a source. */
export function groupSources(devices: V3Devices | null | undefined): SourceGroup[] {
  const rows = devices?.sources ?? []
  const byName = new Map<string, V3DeviceSource[]>()
  for (const row of rows) {
    const name = row.source_name?.trim() || '未命名来源'
    const list = byName.get(name)
    if (list) list.push(row)
    else byName.set(name, [row])
  }
  const groups: SourceGroup[] = []
  for (const [name, list] of byName) {
    const hardware = new Map<string, number>()
    const devicesSeen = new Map<string, number>()
    for (const row of list) {
      const hw = row.hardware?.trim()
      if (hw) hardware.set(hw, (hardware.get(hw) ?? 0) + row.record_count)
      const device = row.device_name?.trim()
      if (device) devicesSeen.set(device, (devicesSeen.get(device) ?? 0) + row.record_count)
    }
    groups.push({
      name,
      kind: list[0]?.kind ?? 'other',
      records: list.reduce((sum, row) => sum + row.record_count, 0),
      firstDate: list.map((row) => row.first_date).sort()[0] ?? '',
      lastDate: list.map((row) => row.last_date).sort().reverse()[0] ?? '',
      hardware: [...hardware].sort((a, b) => b[1] - a[1]).map(([hw]) => hw),
      devices: [...devicesSeen].sort((a, b) => b[1] - a[1]).map(([device]) => device),
    })
  }
  return groups.sort((a, b) => b.records - a.records)
}

/** The parts of a source a reader is shown: the hardware it reports under,
    and how many distinct device names the backend returned for it.

    The count is of device names, which is what the backend gives. Whether a
    name is an accessory or the source itself is not something the endpoint
    says, so it is not claimed here. */
export function sourceDetail(group: SourceGroup): string {
  const parts: string[] = []
  if (group.hardware.length) parts.push(group.hardware.join('、'))
  if (group.devices.length) parts.push(`${group.devices.length} 个设备`)
  return parts.join(' · ')
}

/* ── coverage ───────────────────────────────────────────────────────────── */

export interface CoverageSummary {
  asOf: string
  windowDays: number
  total: number
  sufficient: number
  /** the items that are sparse or short of their minimum, in backend order */
  limited: V3CoverageItem[]
}

/** What the coverage endpoint says, counted once. */
export function coverageSummary(coverage: V3Coverage | null | undefined): CoverageSummary | null {
  if (!coverage) return null
  const items = coverage.items ?? []
  return {
    asOf: coverage.as_of,
    windowDays: coverage.window_days,
    total: items.length,
    sufficient: items.filter((item) => item.sufficient).length,
    limited: items.filter((item) => item.sparse || !item.sufficient),
  }
}

/** Why an item is limited, in the backend's own terms. */
export function limitationOf(item: V3CoverageItem): string {
  if (!item.sufficient) return '数据不足，不评分、不作趋势结论'
  return '稀疏，但达到最低要求'
}

/* ── comparability ──────────────────────────────────────────────────────── */

/** The metrics whose history cannot be compared across the whole record, and
    why. The backend marks the rest as comparable, so they are not repeated. */
export function limitedComparability(devices: V3Devices | null | undefined) {
  return (devices?.comparability ?? []).filter((item) => item.status !== 'comparable')
}
