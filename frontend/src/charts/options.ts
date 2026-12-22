/* ══ Chart options ═══════════════════════════════════════════════════════
   Every chart on Trends is described by a plain option object built here,
   from data, without touching the DOM. That keeps the decisions that matter
   testable: what is drawn as a bar and what as a line, whether a gap is a
   break or a zero, what a tooltip prints, where a band comes from.

   What these options deliberately do not do:

   - A smooth line is drawn smooth. The values in `data` are the values from
     the backend; nothing is averaged, interpolated or filled in between.
     `smoothMonotone: 'x'` keeps the curve between neighbouring points, so it
     cannot climb above a reading the data does not contain.
   - A missing day is `null`. ECharts breaks a line at null and leaves a bar
     unlabelled; neither becomes a zero.
   - A band is drawn only from the bounds the backend computed, and only when
     it said they were sufficient. There is no band without one. */
import { formatMetricValue, formatNumber } from '../utils/format'
import { chartChrome } from '../chartTheme'
import type { ChartOption } from './echarts'
import { completeAxis, type SeriesPoint, type StackRow } from '../trendCharts'

/** A personal baseline the backend has already computed. `low`/`high` are
    its interquartile bounds and `center` its median; all three are null when
    the window had too few valid days, and then no band is drawn. */
export interface BaselineBand {
  center: number | null
  low: number | null
  high: number | null
  sufficient: boolean
  windowLabel: string
}

export const CHART_HEIGHT = 168

/* The plots' insets. The frame round a bar is placed in the chart's own
   pixels, and it needs to know where the plot starts and ends. */
export const BAR_PLOT = { left: 44, right: 10, top: 14, bottom: 24 } as const
export const STACK_PLOT = { left: 44, right: 10, top: 28, bottom: 24 } as const

/** Short date for an axis: the year is dropped, because every axis on the
    page covers one window and the full date is in the tooltip. */
function shortDate(date: string): string {
  return date.slice(5)
}

function axis(dates: string[], chrome: ReturnType<typeof chartChrome>) {
  return {
    type: 'category' as const,
    boundaryGap: true,
    data: dates,
    axisLine: { lineStyle: { color: chrome.grid } },
    axisTick: { show: false },
    axisLabel: { color: chrome.axis, fontSize: 10, hideOverlap: true, formatter: shortDate },
  }
}

/** How many decimals the tick labels need so that two neighbouring ticks do
    not print as the same number. A reading of 1.34 with a whole-number axis
    would be a chart where every tick says 1. */
function tickDigits(values: readonly (number | null)[]): number {
  const present = values.filter((v): v is number => v !== null && Number.isFinite(v))
  if (present.length === 0) return 0
  const span = Math.max(...present) - Math.min(...present)
  if (span < 2) return 2
  if (span < 20) return 1
  return 0
}

/** `fromZero` is for bars: a bar's length is the amount it stands for, so the
    axis has to start at zero or the lengths stop being comparable. Lines and
    dots show a level, where a zero baseline would squash the variation the
    chart exists to show. */
function valueAxis(values: readonly (number | null)[], chrome: ReturnType<typeof chartChrome>, fromZero: boolean) {
  const digits = tickDigits(values)
  return {
    type: 'value' as const,
    scale: !fromZero,
    splitNumber: 3,
    splitLine: { lineStyle: { color: chrome.grid } },
    axisLabel: { color: chrome.axis, fontSize: 10, formatter: (v: number) => formatNumber(v, digits) },
  }
}

function tooltip(
  chrome: ReturnType<typeof chartChrome>,
  formatter: (params: unknown) => string,
  /** a bar chart frames its column, so the pointer's line is not drawn. The
      pointer itself stays: it is what tells the tooltip which column is
      under the reader's hand. */
  pointerLine = true,
) {
  return {
    trigger: 'axis' as const,
    confine: true,
    backgroundColor: chrome.tooltip,
    borderColor: chrome.grid,
    borderWidth: 1,
    padding: [6, 9] as [number, number],
    textStyle: { color: chrome.text, fontSize: 11 },
    axisPointer: {
      type: 'line' as const,
      lineStyle: pointerLine
        ? { color: chrome.axis, width: 1, type: 'dashed' as const }
        : { opacity: 0 },
    },
    formatter,
  }
}

/* ECharts passes the triggered series as an array for an axis tooltip. */
interface AxisParam {
  axisValueLabel?: string
  axisValue?: string
  value?: unknown
  seriesName?: string
  dataIndex?: number
}

function asParams(input: unknown): AxisParam[] {
  if (Array.isArray(input)) return input as AxisParam[]
  return input ? [input as AxisParam] : []
}

/* ── A line, with the band behind it when there is one ─────────────────── */
export function lineOption(input: {
  points: readonly SeriesPoint[]
  label: string
  unit: string
  color: string
  band?: BaselineBand | null
}): ChartOption {
  const chrome = chartChrome()
  const axisPoints = completeAxis(input.points)
  /* the band is drawn only when the backend said its window had enough valid
     days, and only from the bounds it computed: never from an estimate of
     our own */
  const source = input.band
  const band = source && source.sufficient && source.low !== null && source.high !== null
    ? { low: source.low, high: source.high, windowLabel: source.windowLabel }
    : null
  const dates = axisPoints.map((p) => p.date)
  return {
    animation: false,
    grid: { left: 44, right: 10, top: 14, bottom: 24 },
    tooltip: tooltip(chrome, (raw) => {
      const [p] = asParams(raw)
      const date = p?.axisValue ?? ''
      const point = axisPoints.find((item) => item.date === date)
      const value = point?.value ?? null
      const lines = [`${date}`, `${input.label}　${formatMetricValue(value, input.unit, 2)}`]
      /* the bounds are printed at the precision the readings are, so a bound
         does not read as 69.8 when the backend computed 69.75 */
      if (band) lines.push(`个人基线 ${band.windowLabel}　${formatNumber(band.low, 2)}–${formatNumber(band.high, 2)}`)
      return lines.join('<br/>')
    }),
    xAxis: { ...axis(dates, chrome), boundaryGap: false },
    yAxis: valueAxis(axisPoints.map((p) => p.value), chrome, false),
    series: [
      {
        name: input.label,
        type: 'line',
        data: axisPoints.map((p) => p.value),
        /* a missing day is a break, never a point */
        connectNulls: false,
        smooth: true,
        smoothMonotone: 'x',
        showSymbol: false,
        symbolSize: 5,
        lineStyle: { color: input.color, width: 2 },
        itemStyle: { color: input.color },
        areaStyle: { color: input.color, opacity: 0.06 },
        markArea: band
          ? {
              silent: true,
              itemStyle: { color: chrome.band },
              data: [[{ yAxis: band.low }, { yAxis: band.high }]],
            }
          : undefined,
      },
    ],
  }
}

/* ── One bar per day ──────────────────────────────────────────────────── */
export function barOption(input: {
  points: readonly SeriesPoint[]
  label: string
  unit: string
  color: string
}): ChartOption {
  const chrome = chartChrome()
  const axisPoints = completeAxis(input.points)
  const dates = axisPoints.map((p) => p.date)
  return {
    animation: false,
    grid: BAR_PLOT,
    tooltip: tooltip(chrome, (raw) => {
      const [p] = asParams(raw)
      const date = p?.axisValue ?? ''
      const point = axisPoints.find((item) => item.date === date)
      return [`${date}`, `${input.label}　${formatMetricValue(point?.value ?? null, input.unit, 2)}`].join('<br/>')
    }, false),
    xAxis: axis(dates, chrome),
    /* a bar's length is the amount it stands for, so the axis starts at zero */
    yAxis: valueAxis(axisPoints.map((p) => p.value), chrome, true),
    series: [
      {
        name: input.label,
        type: 'bar',
        data: axisPoints.map((p) => p.value),
        barMaxWidth: 14,
        itemStyle: { color: input.color, borderRadius: [3, 3, 0, 0] },
      },
    ],
  }
}

/* ── Dots, with no line through them ──────────────────────────────────── */
export function scatterOption(input: {
  points: readonly SeriesPoint[]
  label: string
  unit: string
  color: string
}): ChartOption {
  const chrome = chartChrome()
  const axisPoints = completeAxis(input.points)
  const dates = axisPoints.map((p) => p.date)
  return {
    animation: false,
    grid: { left: 44, right: 10, top: 14, bottom: 24 },
    tooltip: tooltip(chrome, (raw) => {
      const [p] = asParams(raw)
      const date = p?.axisValue ?? ''
      const point = axisPoints.find((item) => item.date === date)
      return [`${date}`, `${input.label}　${formatMetricValue(point?.value ?? null, input.unit, 2)}`].join('<br/>')
    }),
    xAxis: { ...axis(dates, chrome), boundaryGap: false },
    yAxis: valueAxis(axisPoints.map((p) => p.value), chrome, false),
    series: [
      {
        name: input.label,
        type: 'scatter',
        data: axisPoints.map((p) => p.value),
        symbolSize: 6,
        itemStyle: { color: input.color, opacity: 0.85 },
      },
    ],
  }
}

/* ── The night's sleep, as parts of one bar ───────────────────────────── */
export const SLEEP_STAGE_LABELS = ['核心睡眠', '深睡', 'REM 睡眠', '未归类睡眠'] as const

/* the stack's own plot insets, so it can work out how wide one bar's slot is */
const STACK_GRID = STACK_PLOT

/** A hairline between the parts needs a bar wide enough to still show its
    colour afterwards. On a phone the 90 nights are about 3px each, and a 1px
    separator leaves slivers: the bars disappear. Below this slot width the
    parts are told apart by the legend and the tooltip instead. */
export const MIN_SLOT_FOR_SEPARATOR = 6

/** Whether the stack can afford a hairline between its parts, given how wide
    the chart is and how many nights it draws. */
export function stackSeparatorWidth(containerWidth: number, nights: number): number {
  if (!Number.isFinite(containerWidth) || containerWidth <= 0 || nights <= 0) return 0
  const plot = containerWidth - STACK_GRID.left - STACK_GRID.right
  return plot / nights >= MIN_SLOT_FOR_SEPARATOR ? 1 : 0
}

export function sleepStackOption(input: {
  rows: readonly StackRow[]
  colors: readonly string[]
  separator: string
  /** the width of the box the chart is drawn in, so the separator can be
      dropped when a bar would be too narrow to survive it */
  containerWidth: number
  /** the unit the rows are in. Minutes print one decimal, hours two: 153.2
      minutes is 2.55 hours, and rounding that to one decimal would throw
      away most of the reading. */
  unit?: 'min' | 'h'
}): ChartOption {
  const chrome = chartChrome()
  const dates = input.rows.map((r) => r.date)
  const separatorWidth = stackSeparatorWidth(input.containerWidth, input.rows.length)
  const unit = input.unit ?? 'min'
  const digits = unit === 'h' ? 2 : 1
  const unitText = unit === 'h' ? '小时' : '分钟'
  /* a part too small to see in the bar is not listed in the tooltip either */
  const invisible = unit === 'h' ? 0.05 / 60 : 0.05
  const series = SLEEP_STAGE_LABELS.map((name, index) => ({
    name,
    type: 'bar' as const,
    stack: 'night',
    /* a stage that was not measured is null: no bar, not a zero-height one */
    data: input.rows.map((row) => (index < 3 ? row.parts[index] ?? null : row.remainder)),
    barMaxWidth: 14,
    itemStyle: {
      color: input.colors[index] ?? input.colors[0],
      /* four steps of one hue cannot be told apart by colour alone, so the
         parts are separated by a hairline as well, where a bar is wide
         enough to still show its colour with one */
      borderColor: input.separator,
      borderWidth: separatorWidth,
    },
  }))
  return {
    animation: false,
    grid: STACK_GRID,
    legend: {
      top: 0,
      left: 0,
      itemWidth: 9,
      itemHeight: 9,
      itemGap: 10,
      icon: 'roundRect',
      textStyle: { color: chrome.text, fontSize: 10 },
    },
    tooltip: tooltip(chrome, (raw) => {
      const params = asParams(raw)
      const date = params[0]?.axisValue ?? ''
      const row = input.rows.find((item) => item.date === date)
      if (!row) return date
      const lines = [date]
      const values = [...row.parts, row.remainder]
      let total = 0
      let measured = false
      values.forEach((value, index) => {
        if (value === null) return
        measured = true
        total += value
        /* a night whose stages account for the whole total has no
           unclassified part. Printing "未归类睡眠 0 分钟" would list a
           segment that is not in the bar. */
        if (index === 3 && value <= invisible) return
        lines.push(`${SLEEP_STAGE_LABELS[index]}　${formatNumber(value, digits)} ${unitText}`)
      })
      if (!measured) lines.push('这一晚没有记录')
      else lines.push(`合计　${formatNumber(total, digits)} ${unitText}`)
      return lines.join('<br/>')
    }, false),
    xAxis: axis(dates, chrome),
    yAxis: valueAxis(
      input.rows.flatMap((r) => [...r.parts, r.remainder]),
      chrome,
      true,
    ),
    series,
  }
}

/* ── The four dimensions, on one 0–100 scale ──────────────────────────── */
export interface RadarDimension {
  key: string
  short: string
  score: number | null
  weight: number
  color: string
}

/** Every axis runs 0–100. A radar that auto-scales would make a weak
    dimension look as full as a strong one, which is the whole point of
    drawing it. A dimension with no score has no point on the radar. */
export function radarOption(input: { dimensions: readonly RadarDimension[]; name: string }): ChartOption {
  const chrome = chartChrome()
  const scored = input.dimensions.filter((d) => d.score !== null)
  return {
    animation: false,
    radar: {
      radius: '66%',
      center: ['50%', '54%'],
      splitNumber: 4,
      axisNameGap: 8,
      axisName: { color: chrome.text, fontSize: 11 },
      indicator: input.dimensions.map((d) => ({
        name: d.short,
        min: 0,
        max: 100,
        color: d.color,
      })),
      axisLine: { lineStyle: { color: chrome.grid } },
      splitLine: { lineStyle: { color: chrome.grid } },
      splitArea: { show: false },
    },
    tooltip: {
      trigger: 'item' as const,
      confine: true,
      backgroundColor: chrome.tooltip,
      borderColor: chrome.grid,
      borderWidth: 1,
      padding: [6, 9] as [number, number],
      textStyle: { color: chrome.text, fontSize: 11 },
      formatter: (raw: unknown) => {
        const p = (raw ?? {}) as AxisParam & { name?: string; value?: unknown }
        const values = Array.isArray(p.value) ? (p.value as Array<number | null>) : []
        return input.dimensions
          .map((d, i) => `${d.short}　${values[i] === null || values[i] === undefined ? '数据不足' : formatNumber(values[i] as number, 1)}`)
          .join('<br/>')
      },
    },
    series: [
      {
        name: input.name,
        type: 'radar',
        data: [
          {
            value: input.dimensions.map((d) => d.score),
            name: input.name,
            symbolSize: 5,
            lineStyle: { color: chrome.axis, width: 1.5 },
            itemStyle: { color: chrome.axis },
            areaStyle: { color: chrome.band, opacity: 1 },
          },
        ],
      },
    ],
    /* nothing to draw when no dimension has a score */
    ...(scored.length === 0 ? { graphic: [] } : {}),
  }
}
