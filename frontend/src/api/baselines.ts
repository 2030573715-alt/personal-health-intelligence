/* ══ Personal baselines for the band behind a line ═══════════════════════
   The band on a heart-rate chart is the reader's own interquartile range for
   the window, which the backend computes. It is fetched per metric, once per
   window, and kept: a page with six charts does not ask for the same band
   twice, and a window that has already been seen does not ask again.

   A request that fails leaves the band out. A chart without a band is still
   a true chart; a chart with a band that was never computed is not. */
import { apiGet } from './client'
import type { HealthBaseline } from './types'

export interface BaselineBand {
  center: number | null
  low: number | null
  high: number | null
  sufficient: boolean
  windowLabel: string
}

interface BaselinesResponse {
  metric: string
  label: string
  unit: string
  items: HealthBaseline[]
}

/* The backend computes baselines for these windows only. A 7-day view has
   none of its own, so it draws no band rather than borrowing a longer
   window's band and implying it belongs to the 7 days. */
const BASELINE_WINDOWS = new Set(['30', '90', '365', 'all'])

const WINDOW_LABELS: Record<string, string> = {
  '30': '近 30 天',
  '90': '近 90 天',
  '365': '近 365 天',
  all: '全部历史',
}

/* window → metric → band. A rejection is cached too, as null, so a metric
   with no baselines is not requested again on every render. */
const cache = new Map<string, Map<string, BaselineBand | null>>()
const inflight = new Map<string, Promise<BaselineBand | null>>()

export function hasBaselineWindow(window: string): boolean {
  return BASELINE_WINDOWS.has(window)
}

function toBand(row: HealthBaseline): BaselineBand {
  return {
    center: row.center_value,
    low: row.dispersion_low,
    high: row.dispersion_high,
    sufficient: row.sufficient,
    windowLabel: WINDOW_LABELS[row.window] ?? row.window,
  }
}

/** The band for one metric in one window, or null when there is none to
    draw: no baseline for that window, too few valid days, or a request that
    failed. */
export async function fetchBaselineBand(metric: string, window: string): Promise<BaselineBand | null> {
  if (!hasBaselineWindow(window)) return null
  const byMetric = cache.get(window) ?? new Map<string, BaselineBand | null>()
  cache.set(window, byMetric)
  if (byMetric.has(metric)) return byMetric.get(metric) ?? null

  const key = `${window}:${metric}`
  const running = inflight.get(key)
  if (running) return running

  const request = apiGet<BaselinesResponse>(`/api/v1/metrics/${encodeURIComponent(metric)}/baselines`)
    .then((response) => {
      const row = response.items.find((item) => item.window === window)
      const band = row ? toBand(row) : null
      byMetric.set(metric, band)
      return band
    })
    .catch(() => {
      byMetric.set(metric, null)
      return null
    })
    .finally(() => {
      inflight.delete(key)
    })
  inflight.set(key, request)
  return request
}

/** Bands for many metrics in one window, resolved together. */
export function fetchBaselineBands(metrics: readonly string[], window: string): Promise<Array<BaselineBand | null>> {
  return Promise.all(metrics.map((metric) => fetchBaselineBand(metric, window)))
}

export function resetBaselineCache(): void {
  cache.clear()
  inflight.clear()
}
