/* ══ Which chart a metric gets ═══════════════════════════════════════════
   One decision per metric, made from what the data is, not from what would
   look nice. The rule is the same for every metric:

     a daily total that adds up across a day   → bars, one per day
     a daily reading that is a level           → a line when most of the days
                                                 between the first and last
                                                 reading were measured, dots
                                                 when they were not

   Nothing here invents data. A metric with no points gets no chart kind at
   all, and a gap in the dates is a gap in the chart, never a zero.

   Why "daily total" and "daily reading" are told apart by hand: the backend
   stores both in the same shape (`{date, value}`), and the only place that
   knows which is which is the metric registry. Listing them here keeps the
   distinction in the one file that also decides how they are drawn. */

export type ChartKind = 'bar' | 'line' | 'scatter'

export interface SeriesPoint {
  date: string
  value: number | null
}

/* Metrics whose daily value is a sum over the day: a bar per day is the
   honest shape, because the height is the amount that day added up to. */
const DAILY_TOTALS = new Set([
  'steps',
  'active_energy',
  'exercise_time',
  'stand_hours',
  'workout_count',
  'workout_duration',
  'workout_distance',
  'sleep_total',
  'sleep_core',
  'sleep_deep',
  'sleep_rem',
  'sleep_awake',
  'sleep_inbed',
])

/* Two readings are always drawn as dots, however densely they were taken.
   Both are quantities a person reads off a watch at moments rather than
   something that accumulates through the day, and a curve through them
   would suggest a continuity between readings that nobody measured. The
   guidance asks for the same shape for both. */
const ALWAYS_DOTS = new Set(['hrv_sdnn', 'oxygen_saturation'])

/* How much of the span a line needs before drawing one is honest. Below it,
   a line would run through days that have no reading. */
export const LINE_MIN_COVERAGE = 0.75

/* The sleep stages, in the order they are stacked from the bottom. They are
   all minutes per night, so they can share one axis. */
export const SLEEP_STAGES = ['sleep_core', 'sleep_deep', 'sleep_rem'] as const
export type SleepStage = (typeof SLEEP_STAGES)[number]

const DAY = 86_400_000

function parseDate(date: string): number {
  const [y, m, d] = date.split('-').map(Number)
  return Date.UTC(y ?? 1970, (m ?? 1) - 1, d ?? 1)
}

function formatDate(ms: number): string {
  return new Date(ms).toISOString().slice(0, 10)
}

function usablePoints(points: readonly SeriesPoint[]): SeriesPoint[] {
  return points.filter((p) => p.value === null || Number.isFinite(p.value))
}

function sortByDate(points: readonly SeriesPoint[]): SeriesPoint[] {
  return points.slice().sort((a, b) => a.date.localeCompare(b.date))
}

/** The chart a metric's own series is drawn with, or null when it has none. */
export function chartKindFor(metric: string, points: readonly SeriesPoint[]): ChartKind | null {
  const withValue = usablePoints(points).filter((p) => p.value !== null)
  if (withValue.length === 0) return null
  if (DAILY_TOTALS.has(metric)) return 'bar'
  if (ALWAYS_DOTS.has(metric)) return 'scatter'
  const dates = withValue.map((p) => parseDate(p.date))
  /* a span cannot be established from a date that cannot be read, so the
     series is not claimed to be continuous */
  if (dates.some((ms) => !Number.isFinite(ms))) return 'scatter'
  /* a single reading says nothing about a trend: one dot, not a line */
  if (dates.length < 2) return 'scatter'
  const span = (Math.max(...dates) - Math.min(...dates)) / DAY + 1
  return withValue.length / span >= LINE_MIN_COVERAGE ? 'line' : 'scatter'
}

/** Whether a metric's series is one of the sleep stages. */
export function isSleepStage(metric: string): metric is SleepStage {
  return (SLEEP_STAGES as readonly string[]).includes(metric)
}

/* ── A complete date axis ─────────────────────────────────────────────────
   The backend omits a day it has no value for rather than sending null. A
   chart that plots the points as they arrive therefore draws a straight line
   across a week that has no data, which reads as a measurement nobody made.

   Filling the axis turns every missing day into an explicit null, which
   ECharts renders as a break. Nothing is filled in: a null stays a null.

   A date the browser cannot read, or a span of years, is a data error rather
   than a chart: the points are returned as they came, sorted, so the caller
   draws what there is instead of an axis built on a 1970 or a three-decade
   range. */
export function completeAxis(points: readonly SeriesPoint[]): SeriesPoint[] {
  const usable = usablePoints(points)
  if (usable.length === 0) return []
  const valueByDate = new Map<string, number | null>()
  for (const p of usable) valueByDate.set(p.date, p.value)
  const dates = [...valueByDate.keys()].sort()
  const first = parseDate(dates[0] as string)
  const last = parseDate(dates[dates.length - 1] as string)
  /* NaN fails every comparison, so a broken date would slip past the span
     check below and the loop would then run zero times: an empty chart for a
     series that has data. Check for it here. */
  if (!Number.isFinite(first) || !Number.isFinite(last)) return sortByDate(usable)
  if (last - first > 366 * 5 * DAY) return sortByDate(usable)
  const out: SeriesPoint[] = []
  for (let ms = first; ms <= last; ms += DAY) {
    const date = formatDate(ms)
    out.push({ date, value: valueByDate.get(date) ?? null })
  }
  return out
}

/* ── A stack that does not pretend to be the whole ────────────────────────
   The sleep stages are parts of the night's sleep, but not all of it: the
   backend also counts unclassified sleep in the total. On 25 of the 88
   nights in the current data the three stages add up to less than the total,
   by up to 151 minutes.

   A stack that simply stops at the top of its last part would read as "this
   is the whole night". So the difference is carried as its own part, named
   for what it is, and a night with no total has no remainder either.

   A stage can also be missing on a night that has a total. That is not a
   night with a hole in it: across every such night in the data, the total
   minus the stages that were measured equals the unclassified sleep exactly
   (23 of 23). The night is whole and its unmeasured stage is simply part of
   what the watch did not classify, so the stack still reaches the total and
   the missing stage is drawn as nothing rather than as a zero.

   The backend stores each night's minutes rounded to three decimals, so a
   night whose stages account for the whole total can come back with the
   stages adding up to a thousandth of a minute more than the total (18 of
   the 90 nights in the current data, the largest by 0.001). That is
   rounding, not a contradiction: the night has no unclassified part, and it
   is kept. Only a difference too large to be rounding is treated as stages
   exceeding the total, and then no remainder is drawn rather than a negative
   one. */

/** Below this, a difference between the total and the sum of the stages is
    the backend's three-decimal rounding rather than unclassified sleep. */
export const REMAINDER_EPSILON = 0.01

export interface StackRow {
  date: string
  /** the three stages, null where the stage was not measured that night.
      Null is drawn as no bar at all, never as a zero-height one. */
  parts: Array<number | null>
  /** whether the backend has a total for this night */
  hasTotal: boolean
  /** total minus the stages that were measured. Null when there is no total,
      when the night is within rounding of its total, or when the stages add
      up to more than it by more than rounding. */
  remainder: number | null
}

export function sleepStack(
  total: readonly SeriesPoint[],
  stages: ReadonlyArray<readonly SeriesPoint[]>,
): StackRow[] {
  const axis = completeAxis(total)
  const byDate = stages.map((series) => new Map(completeAxis(series).map((p) => [p.date, p.value])))
  return axis.map(({ date, value: totalValue }) => {
    const parts = byDate.map((map) => map.get(date) ?? null)
    const measured = parts.filter((v): v is number => v !== null)
    if (totalValue === null) return { date, parts, hasTotal: false, remainder: null }
    const sum = measured.reduce((a, b) => a + b, 0)
    const difference = totalValue - sum
    /* only a difference larger than rounding is unclassified sleep; anything
       smaller, in either direction, is a night with no unclassified part */
    const remainder = difference > REMAINDER_EPSILON ? difference : null
    return { date, parts, hasTotal: true, remainder }
  })
}

/** How many nights the stages do not account for, and the largest gap. For a
    caption, so the reader is told rather than left to infer it. */
export function stackCoverage(rows: readonly StackRow[]): { nights: number; withRemainder: number; largest: number } {
  let nights = 0
  let withRemainder = 0
  let largest = 0
  for (const row of rows) {
    /* a night with no total at all is not a night this caption can speak
       about; a night within rounding of its total has no gap */
    if (!row.hasTotal) continue
    nights += 1
    if (row.remainder !== null) {
      withRemainder += 1
      largest = Math.max(largest, row.remainder)
    }
  }
  return { nights, withRemainder, largest }
}
