/* ══ What Trends shows ═══════════════════════════════════════════════════
   The page is a set of cards, and this file decides what each card is: which
   chart, from which data, with which caption. It is plain data, so the
   decisions can be read in one place and tested without a browser.

   The rules it follows:

   - A metric is shown only if the backend returned points for it. Nothing is
     added to fill a gap in the grid, and nothing without data gets a chart.
   - The sleep stages are one card, not five. A night's sleep is one bar split
     into parts, and that bar already stands as tall as the total: a separate
     card for the total would repeat the same figure and the same shape.
   - The four dimensions are one radar, drawn on one 0–100 scale.
   - Every card shows one figure: the current period's median. The previous
     period's median is a different number and is labelled as such; the
     percentage between them is a third, and the card keeps it to those.
   - A caption says what the picture cannot: a gap in the dates, a band that
     came from a different window, stages that do not add up to the night. */
import type { V3Dimension, V3Longevity, V3LongevityCard } from './api/v3'
import type { BaselineBand } from './api/baselines'
import { SLEEP_STAGES, chartKindFor, sleepStack, type SeriesPoint } from './trendCharts'
import type { RadarDimension } from './charts/options'
import { dimensionColor } from './dimensionColors'
import { resolveColor } from './chartTheme'

export type CardKind = 'metric' | 'sleep' | 'radar' | 'unavailable'

export interface MetricCard {
  key: string
  kind: 'metric'
  metric: string
  label: string
  unit: string
  chart: 'bar' | 'line' | 'scatter'
  points: SeriesPoint[]
  /** the current period's median: the one figure the card shows */
  current: number | null
  /** the previous period's median, when the backend had one to compare with */
  reference: number | null
  changePercent: number | null
  trendSummary: string
  trendTone: 'warn' | 'good' | 'soft' | 'neutral'
  validDays: number
  calendarDays: number
  coverageRatio: number
  minimumValidDays: number
  sufficient: boolean
  band: BaselineBand | null
}

export interface SleepCard {
  key: string
  kind: 'sleep'
  label: string
  /** every value on this card is in hours, not minutes: a night of sleep
      read as "389 分钟" is a number to work out, and "6.49 小时" is not */
  unit: 'h'
  /** one row per night, in hours */
  rows: ReturnType<typeof sleepStack>
  /** the average sleep per day: the mean of the nights' totals in this
      window. The other cards show a median; a night's sleep is read as how
      much there was on an average day, so the mean is the figure that
      answers the question the reader is asking. */
  dailyAverage: number | null
  /** the same mean over the window before this one */
  dailyAverageReference: number | null
  /** the change between the two means */
  dailyAverageChangePercent: number | null
  trendSummary: string
  trendTone: MetricCard['trendTone']
  validDays: number
  calendarDays: number
  coverageRatio: number
  minimumValidDays: number
  sufficient: boolean
}

export interface RadarCard {
  key: string
  kind: 'radar'
  label: string
  dimensions: RadarDimension[]
}

export interface UnavailableCard {
  key: string
  kind: 'unavailable'
  label: string
  /** what is missing, in the reader's terms */
  reason: string
}

export type TrendCard = MetricCard | SleepCard | RadarCard | UnavailableCard

export interface TrendSection {
  key: string
  label: string
  /** every card of the section, with or without data, in the backend's order */
  cards: TrendCard[]
}

function toneOf(card: V3LongevityCard): MetricCard['trendTone'] {
  if (card.trend_label === 'declining' || card.trend_label === 'out_of_baseline') return 'warn'
  if (card.trend_label === 'improving') return 'good'
  if (card.trend_label === 'fluctuating' || card.trend_label === 'insufficient_data') return 'soft'
  return 'neutral'
}

/** A night's sleep is shown in hours. */
export const MINUTES_PER_HOUR = 60

/** The mean of the days that have a value. A day without a record is left
    out rather than counted as a zero. */
function meanOf(points: readonly SeriesPoint[]): number | null {
  const values = points.map((p) => p.value).filter((v): v is number => v !== null && Number.isFinite(v))
  if (!values.length) return null
  return values.reduce((sum, value) => sum + value, 0) / values.length
}

/** The change between two figures, as a percentage of the earlier one. */
function percentChange(current: number | null, reference: number | null): number | null {
  if (current === null || reference === null || reference === 0) return null
  return ((current - reference) / reference) * 100
}

function toMetricCard(card: V3LongevityCard, band: BaselineBand | null): MetricCard | UnavailableCard {
  const chart = chartKindFor(card.metric, card.sparkline)
  if (chart === null) {
    return { key: card.metric, kind: 'unavailable', label: card.label, reason: '这个窗口里没有记录，不画图，也不补 0。' }
  }
  return {
    key: card.metric,
    kind: 'metric',
    metric: card.metric,
    label: card.label,
    unit: card.unit,
    chart,
    points: card.sparkline,
    current: card.current_value,
    reference: card.reference_value,
    changePercent: card.difference_percent,
    trendSummary: card.trend_summary,
    trendTone: toneOf(card),
    validDays: card.valid_days,
    calendarDays: card.calendar_days,
    coverageRatio: card.coverage_ratio,
    minimumValidDays: card.minimum_valid_days,
    sufficient: card.sufficient,
    band,
  }
}

function toSleepCard(
  cards: readonly V3LongevityCard[],
  referencePoints: readonly SeriesPoint[],
): SleepCard | UnavailableCard {
  const byMetric = new Map(cards.map((c) => [c.metric, c]))
  const total = byMetric.get('sleep_total')
  if (!total || total.sparkline.length === 0) {
    return { key: 'sleep', kind: 'unavailable', label: '睡眠总时长', reason: '这个窗口里没有睡眠记录，不画图，也不补 0。' }
  }
  /* the backend stores minutes; the card reads in hours */
  const minutes = sleepStack(total.sparkline, SLEEP_STAGES.map((metric) => byMetric.get(metric)?.sparkline ?? []))
  const rows = minutes.map((row) => ({
    date: row.date,
    hasTotal: row.hasTotal,
    parts: row.parts.map((part) => (part === null ? null : part / MINUTES_PER_HOUR)),
    remainder: row.remainder === null ? null : row.remainder / MINUTES_PER_HOUR,
  }))
  const dailyAverage = meanOf(total.sparkline)
  const dailyAverageReference = meanOf(referencePoints)
  return {
    key: 'sleep',
    kind: 'sleep',
    label: '日均睡眠时长',
    unit: 'h',
    rows,
    dailyAverage: dailyAverage === null ? null : dailyAverage / MINUTES_PER_HOUR,
    dailyAverageReference: dailyAverageReference === null ? null : dailyAverageReference / MINUTES_PER_HOUR,
    dailyAverageChangePercent: percentChange(dailyAverage, dailyAverageReference),
    trendSummary: total.trend_summary,
    trendTone: toneOf(total),
    validDays: total.valid_days,
    calendarDays: total.calendar_days,
    coverageRatio: total.coverage_ratio,
    minimumValidDays: total.minimum_valid_days,
    sufficient: total.sufficient,
  }
}

function toRadarCard(dimensions: readonly V3Dimension[]): RadarCard | UnavailableCard {
  if (dimensions.length === 0) {
    return { key: 'radar', kind: 'unavailable', label: '四维得分', reason: '还没有评分结果，不画图。' }
  }
  return {
    key: 'radar',
    kind: 'radar',
    label: '四维得分',
    dimensions: dimensions.map((d) => ({
      key: d.dimension_key,
      short: d.short_label,
      score: d.score,
      weight: d.weight,
      /* a canvas cannot paint `var(--…)`, so the token is resolved here */
      color: resolveColor(dimensionColor(d.dimension_key)),
    })),
  }
}

/** The routine card, which has no series of its own: the factor behind it is
    computed from the sleep segments rather than stored as a daily metric, and
    the backend gives only the period's deviation plus two medians. There is
    nothing to draw a heatmap from, so there is no heatmap. */
export const ROUTINE_CARD: UnavailableCard = {
  key: 'routine',
  kind: 'unavailable',
  label: '作息规律',
  reason: '作息规律性由后端从睡眠段计算，只给出当前周期的偏离值，没有逐日序列，因此不画热力图。',
}

/* The metrics the sleep card already draws. A card for any of them would
   repeat its figure: the stack reaches the total, and each stage is a part of
   it. */
const IN_SLEEP_CARD = new Set<string>(['sleep_total', ...SLEEP_STAGES])

export interface BuildInput {
  payload: V3Longevity
  window: string
  dimensions: readonly V3Dimension[]
  bands: ReadonlyMap<string, BaselineBand | null>
  /** the window before this one's daily sleep totals, so the sleep card can
      compare the same statistic it shows */
  sleepReference: readonly SeriesPoint[]
}

/** Everything Trends shows, in the order it shows it. */
export function buildTrendSections(input: BuildInput): TrendSection[] {
  const sections: TrendSection[] = [
    { key: 'overview', label: '四维得分', cards: [toRadarCard(input.dimensions)] },
  ]
  for (const group of input.payload.groups) {
    const cards: TrendCard[] = []
    if (group.key === 'sleep') cards.push(toSleepCard(group.cards, input.sleepReference))
    /* the routine factor belongs to the behaviour dimension */
    if (group.key === 'daily_activity') cards.push(ROUTINE_CARD)
    for (const card of group.cards) {
      if (IN_SLEEP_CARD.has(card.metric)) continue
      cards.push(toMetricCard(card, input.bands.get(card.metric) ?? null))
    }
    sections.push({ key: group.key, label: group.label, cards })
  }
  return sections
}
