const UNIT_TEXT: Record<string, string> = {
  'count/min': '次/分',
  count: '次',
  min: '分钟',
  h: '小时',
  kcal: '千卡',
  km: '公里',
  'km/h': '公里/小时',
  ms: '毫秒',
  '%': '%',
  '°C': '°C',
  'mL/min·kg': 'mL/min·kg',
  dBASPL: 'dB SPL',
}

export function unitLabel(unit: string | null | undefined): string {
  if (!unit) return ''
  return UNIT_TEXT[unit] ?? unit
}

export function formatNumber(value: number | null | undefined, maximumFractionDigits = 2): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return '—'
  return value.toLocaleString('zh-CN', { maximumFractionDigits })
}

export function formatCount(value: number | null | undefined): string {
  return formatNumber(value, 0)
}

export function formatMetricValue(
  value: number | null | undefined,
  unit?: string | null,
  maximumFractionDigits = 2,
): string {
  const number = formatNumber(value, maximumFractionDigits)
  const label = unitLabel(unit)
  if (number === '—' || !label) return number
  return ['%', '°C'].includes(label) ? `${number}${label}` : `${number} ${label}`
}

export function formatSignedNumber(value: number | null | undefined, digits = 2): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return '—'
  const formatted = formatNumber(value, digits)
  return value > 0 ? `+${formatted}` : formatted
}

export function formatPercentRatio(
  ratio: number | null | undefined,
  maximumFractionDigits = 0,
): string {
  if (ratio === null || ratio === undefined || !Number.isFinite(ratio)) return '—'
  return `${formatNumber(ratio * 100, maximumFractionDigits)}%`
}

export function formatDate(value: string | null | undefined): string {
  if (!value) return '—'
  return value.slice(0, 10)
}

export function formatDateRange(start: string | null | undefined, end: string | null | undefined): string {
  if (!start || !end) return '—'
  return `${formatDate(start)} — ${formatDate(end)}`
}

/**
 * Backend stores UTC. API datetimes may omit a timezone suffix, so treat a
 * naive timestamp as UTC before converting to the browser's local time.
 */
export function parseBackendDateTime(value: string | null | undefined): Date | null {
  if (!value) return null
  const trimmed = value.trim()
  if (!trimmed) return null
  const hasZone = /(?:Z|[+-]\d{2}:?\d{2})$/i.test(trimmed)
  const date = new Date(hasZone ? trimmed : `${trimmed}Z`)
  return Number.isNaN(date.getTime()) ? null : date
}

export function formatDateTime(value: string | null | undefined): string {
  const date = parseBackendDateTime(value)
  if (!date) return '—'
  return date.toLocaleString('zh-CN', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  })
}

export function formatBytes(value: number | null | undefined): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return '—'
  if (value < 1024) return `${value} B`
  const units = ['KB', 'MB', 'GB', 'TB']
  let size = value
  let unit = 'B'
  for (const next of units) {
    if (size < 1024) break
    size /= 1024
    unit = next
  }
  return `${formatNumber(size, 1)} ${unit}`
}

export function formatLatency(value: number | null | undefined): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return '—'
  if (value < 1000) return `${Math.round(value)} ms`
  return `${formatNumber(value / 1000, 1)} s`
}

export function prettyJson(value: unknown): string {
  try {
    return JSON.stringify(value, null, 2)
  } catch {
    return String(value)
  }
}
