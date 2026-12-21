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
import { hasBaselineWindow, type BaselineBand } from './api/baselines'
import { SLEEP_STAGES, chartKindFor, completeAxis, sleepStack, stackCoverage, type SeriesPoint } from './trendCharts'
import type { RadarDimension } from './charts/options'
import { dimensionColor } from './dimensionColors'
import { resolveColor } from './chartTheme'
import { formatNumber } from './utils/format'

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
  /** what the chart cannot show by itself */
  notes: string[]
}

export interface SleepCard {
  key: string
  kind: 'sleep'
  label: string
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
  notes: string[]
}

export interface RadarCard {
  key: string
  kind: 'radar'
  label: string
  dimensions: RadarDimension[]
  notes: string[]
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
  /** the cards that carry data */
  cards: TrendCard[]
  /** the cards with no data in this window, gathered at the end of the
      section rather than spread through the grid */
  emptyCards: UnavailableCard[]
}

function toneOf(card: V3LongevityCard): MetricCard['trendTone'] {
  if (card.trend_label === 'declining' || card.trend_label === 'out_of_baseline') return 'warn'
  if (card.trend_label === 'improving') return 'good'
  if (card.trend_label === 'fluctuating' || card.trend_label === 'insufficient_data') return 'soft'
  return 'neutral'
}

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

/** A note for a gap in the dates, so a break in a line is explained rather
    than left for the reader to guess at. */
function gapNote(points: readonly SeriesPoint[]): string | null {
  const missing = completeAxis(points).filter((p) => p.value === null).length
  return missing === 0 ? null : `有 ${missing} 天没有记录，图中断开，不补 0。`
}

/** Only a line carries a band, so only a line explains one. A bar chart or a
    scatter has no band to explain, and saying "no band was drawn" under it
    would be a sentence about something that was never going to be there.
    While the bands are still being fetched the answer is "not yet known", so
    a card says nothing about a band rather than announcing a gap that is
    about to be filled. */
function bandNote(band: BaselineBand | null, window: string, chart: MetricCard['chart'], pending: boolean): string | null {
  if (chart !== 'line') return null
  if (pending) return null
  if (band?.sufficient && band.low !== null && band.high !== null) {
    return `浅色带为个人基线四分位区间（${band.windowLabel}，${formatNumber(band.low, 2)}–${formatNumber(band.high, 2)}）。`
  }
  if (band && !band.sufficient) return `${band.windowLabel}有效天数不足，未画个人基线区间。`
  if (!hasBaselineWindow(window)) return '这个窗口没有对应的个人基线，未画区间。'
  return '未取得个人基线区间，未画。'
}

function toMetricCard(
  card: V3LongevityCard,
  band: BaselineBand | null,
  window: string,
  bandsPending: boolean,
): MetricCard | UnavailableCard {
  const chart = chartKindFor(card.metric, card.sparkline)
  if (chart === null) {
    return { key: card.metric, kind: 'unavailable', label: card.label, reason: '这个窗口里没有记录，不画图，也不补 0。' }
  }
  const notes: string[] = []
  const gap = gapNote(card.sparkline)
  if (gap) notes.push(gap)
  const bandLine = bandNote(band, window, chart, bandsPending)
  if (bandLine) notes.push(bandLine)
  if (!card.sufficient) notes.push('数据不足：不给出趋势结论。')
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
    notes,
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
  const rows = sleepStack(total.sparkline, SLEEP_STAGES.map((metric) => byMetric.get(metric)?.sparkline ?? []))
  const coverage = stackCoverage(rows)
  const notes: string[] = []
  if (coverage.withRemainder > 0) {
    notes.push(
      `${coverage.nights} 晚里有 ${coverage.withRemainder} 晚，核心、深睡、REM 合计少于总时长；` +
        `差值是设备未能归类的睡眠，单独画出，最多 ${formatNumber(coverage.largest, 2)} 分钟。`,
    )
  }
  const gap = gapNote(total.sparkline)
  if (gap) notes.push(gap)
  if (!total.sufficient) notes.push('数据不足：不给出趋势结论。')
  const dailyAverage = meanOf(total.sparkline)
  const dailyAverageReference = meanOf(referencePoints)
  return {
    key: 'sleep',
    kind: 'sleep',
    label: '日均睡眠时长',
    rows,
    dailyAverage,
    dailyAverageReference,
    dailyAverageChangePercent: percentChange(dailyAverage, dailyAverageReference),
    trendSummary: total.trend_summary,
    trendTone: toneOf(total),
    validDays: total.valid_days,
    calendarDays: total.calendar_days,
    coverageRatio: total.coverage_ratio,
    minimumValidDays: total.minimum_valid_days,
    sufficient: total.sufficient,
    notes,
  }
}

function toRadarCard(dimensions: readonly V3Dimension[]): RadarCard | UnavailableCard {
  if (dimensions.length === 0) {
    return { key: 'radar', kind: 'unavailable', label: '四维得分', reason: '还没有评分结果，不画图。' }
  }
  const notes = ['四个维度统一用 0–100 量尺，不自动缩放。']
  const missing = dimensions.filter((d) => d.score === null).map((d) => d.short_label)
  if (missing.length > 0) notes.push(`${missing.join('、')} 数据不足，未画在图上。`)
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
    notes,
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
  /** true while the bands are still being fetched, so a card does not
      announce a missing band that is on its way */
  bandsPending: boolean
  /** the window before this one's daily sleep totals, so the sleep card can
      compare the same statistic it shows */
  sleepReference: readonly SeriesPoint[]
}

/** Everything Trends shows, in the order it shows it. */
export function buildTrendSections(input: BuildInput): TrendSection[] {
  const sections: TrendSection[] = []
  const add = (cards: TrendCard[], emptyCards: UnavailableCard[]) => (card: TrendCard): void => {
    if (card.kind === 'unavailable') emptyCards.push(card)
    else cards.push(card)
  }

  const overview: TrendSection = { key: 'overview', label: '四维得分', cards: [], emptyCards: [] }
  add(overview.cards, overview.emptyCards)(toRadarCard(input.dimensions))
  sections.push(overview)

  for (const group of input.payload.groups) {
    const cards: TrendCard[] = []
    const emptyCards: UnavailableCard[] = []
    const addHere = add(cards, emptyCards)
    if (group.key === 'sleep') addHere(toSleepCard(group.cards, input.sleepReference))
    /* the routine factor belongs to the behaviour dimension */
    if (group.key === 'daily_activity') addHere(ROUTINE_CARD)
    for (const card of group.cards) {
      if (IN_SLEEP_CARD.has(card.metric)) continue
      addHere(toMetricCard(card, input.bands.get(card.metric) ?? null, input.window, input.bandsPending))
    }
    sections.push({ key: group.key, label: group.label, cards, emptyCards })
  }
  return sections
}
