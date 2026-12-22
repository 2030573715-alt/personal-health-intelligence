<script setup lang="ts">
/* One chart: draws the option it is given, sizes itself to the box it is in,
   and lets go of the canvas when it leaves. It holds no data and decides
   nothing about what is drawn.

   It reports how wide it is, because some drawing decisions depend on that:
   a stack cannot afford a hairline between its parts when a bar is three
   pixels wide. The chart is the only thing that knows the width.

   Given the plot's insets, it also frames the column under the pointer: a
   rounded box round the bar, and the rest of the plot stepped back toward the
   card's surface. That is a reading aid and draws no value of its own — the
   box is placed from the geometry the chart itself drew, so it cannot drift
   away from the bars it is framing. */
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'

import { init, type ChartOption, type EChartsType } from '../charts/echarts'

/** The plot's insets in the chart's own pixels, so a frame can be placed
    without asking the chart for its internal grid model. */
export interface PlotInset {
  left: number
  right: number
  top: number
  bottom: number
}

const props = withDefaults(
  defineProps<{
    option: ChartOption
    label: string
    height?: number
    /** set on bar charts: frames the column under the pointer */
    frame?: PlotInset | null
  }>(),
  { height: 168, frame: null },
)
const emit = defineEmits<{ width: [px: number] }>()

const root = ref<HTMLDivElement | null>(null)
const ring = ref<HTMLSpanElement | null>(null)
const dimLeft = ref<HTMLSpanElement | null>(null)
const dimRight = ref<HTMLSpanElement | null>(null)
let chart: EChartsType | null = null
let observer: ResizeObserver | null = null
let lastWidth = 0

/** How far the box stands off the bar, in px. */
const PAD = 3

/* What the frame needs to read from a chart: where its bars were drawn. ECharts
   types the model as private, so the few members read here are declared and
   the instance is narrowed to them once. Nothing else about the chart is
   reached into. */
interface DrawnPart {
  getBoundingRect(): { x: number; y: number; width: number; height: number }
  transform: unknown
  transformCoordToGlobal(x: number, y: number): number[]
}
interface SeriesLike {
  getData(): { count(): number; getItemGraphicEl(index: number): DrawnPart | null | undefined }
}
interface ModelLike {
  getSeriesCount(): number
  getSeriesByIndex(index: number): SeriesLike | undefined
}

function modelOf(instance: EChartsType): ModelLike {
  return (instance as unknown as { getModel(): ModelLike }).getModel()
}

function report(): number {
  const width = Math.round(root.value?.clientWidth ?? 0)
  if (width > 0 && width !== lastWidth) {
    lastWidth = width
    emit('width', width)
  }
  return width
}

function draw(): void {
  if (!chart) return
  /* the option is replaced whole rather than merged: a series that is no
     longer in the option must not stay on the chart */
  chart.setOption(props.option, { notMerge: true, lazyUpdate: false })
  clearFrame()
}

function measure(): void {
  if (!chart || !root.value) return
  const before = lastWidth
  const width = report()
  if (width === before || width === 0) return
  chart.resize()
  clearFrame()
}

/* ── the frame ──────────────────────────────────────────────────────────── */

function clearFrame(): void {
  for (const el of [ring.value, dimLeft.value, dimRight.value]) {
    if (el) el.style.opacity = '0'
  }
}

/** The bar, or the whole stack, drawn at the category nearest the pointer.
    Null when nothing was drawn there: a day with no record has no bar, so it
    has no frame either. */
function columnAt(px: number): { left: number; right: number; top: number; bottom: number } | null {
  if (!chart) return null
  const model = modelOf(chart)
  const first = model.getSeriesByIndex(0)
  if (!first) return null
  const count = first.getData().count()
  if (!count) return null

  let index = -1
  let nearest = Number.POSITIVE_INFINITY
  for (let i = 0; i < count; i += 1) {
    const centre = chart.convertToPixel({ xAxisIndex: 0 }, i)
    const distance = Math.abs(centre - px)
    if (distance < nearest) {
      nearest = distance
      index = i
    }
  }
  if (index < 0) return null

  /* the union of every part drawn at that index: one bar, or the four
     segments of one night */
  let left = Number.POSITIVE_INFINITY
  let right = Number.NEGATIVE_INFINITY
  let top = Number.POSITIVE_INFINITY
  let bottom = Number.NEGATIVE_INFINITY
  for (let s = 0; s < model.getSeriesCount(); s += 1) {
    const el = model.getSeriesByIndex(s)?.getData().getItemGraphicEl(index)
    if (!el) continue
    const box = el.getBoundingRect()
    const moved = Boolean(el.transform)
    const a = moved ? el.transformCoordToGlobal(box.x, box.y) : [box.x, box.y]
    const b = moved ? el.transformCoordToGlobal(box.x + box.width, box.y + box.height) : [box.x + box.width, box.y + box.height]
    left = Math.min(left, a[0])
    top = Math.min(top, a[1])
    right = Math.max(right, b[0])
    bottom = Math.max(bottom, b[1])
  }
  if (!Number.isFinite(left)) return null
  return { left, right, top, bottom }
}

function onMove(event: PointerEvent): void {
  if (!chart || !props.frame || !root.value) return
  const box = columnAt(event.clientX - root.value.getBoundingClientRect().left)
  if (!box) {
    clearFrame()
    return
  }
  const inset = props.frame
  const width = chart.getWidth()
  const height = chart.getHeight()
  const plot = { left: inset.left, right: width - inset.right, top: inset.top, bottom: height - inset.bottom }
  const place = (el: HTMLElement | null, x: number, y: number, w: number, h: number): void => {
    if (!el) return
    el.style.transform = `translate(${x.toFixed(1)}px, ${y.toFixed(1)}px)`
    el.style.width = `${Math.max(0, w).toFixed(1)}px`
    el.style.height = `${Math.max(0, h).toFixed(1)}px`
    el.style.opacity = '1'
  }
  place(ring.value, box.left - PAD, box.top - PAD, box.right - box.left + PAD * 2, box.bottom - box.top + PAD * 2)
  /* the rest of the plot steps back: a veil of the card's own surface over
     everything either side of the column */
  place(dimLeft.value, plot.left, plot.top, box.left - PAD - plot.left, plot.bottom - plot.top)
  place(dimRight.value, box.right + PAD, plot.top, plot.right - box.right - PAD, plot.bottom - plot.top)
}

onMounted(() => {
  if (!root.value) return
  chart = init(root.value, undefined, { renderer: 'canvas' })
  report()
  draw()
  if (typeof ResizeObserver !== 'undefined') {
    observer = new ResizeObserver(measure)
    observer.observe(root.value)
  }
})

watch(() => props.option, draw)

onBeforeUnmount(() => {
  observer?.disconnect()
  observer = null
  chart?.dispose()
  chart = null
})
</script>

<template>
  <!-- The frame's parts are siblings of the chart, not children: ECharts
       empties the element it is given when it initialises, so anything put
       inside it would be gone before the first frame. -->
  <div class="trend-chart-box" :style="{ height: `${props.height}px` }">
    <div
      ref="root"
      class="trend-chart"
      role="img"
      :aria-label="props.label"
      @pointermove="onMove"
      @pointerleave="clearFrame"
    ></div>
    <span v-if="props.frame" ref="dimLeft" class="bar-veil" aria-hidden="true"></span>
    <span v-if="props.frame" ref="dimRight" class="bar-veil" aria-hidden="true"></span>
    <span v-if="props.frame" ref="ring" class="bar-ring" aria-hidden="true"></span>
  </div>
</template>

<style scoped>
.trend-chart-box {
  position: relative;
  width: 100%;
  min-width: 0;
}

.trend-chart {
  width: 100%;
  height: 100%;
}

/* The frame's parts sit above the canvas and below ECharts' own tooltip,
   which carries a z-index far above these. */
.bar-ring,
.bar-veil {
  position: absolute;
  top: 0;
  left: 0;
  z-index: 1;
  pointer-events: none;
  opacity: 0;
  transition: opacity 160ms ease;
}

.bar-ring {
  box-sizing: border-box;
  border: 1.5px solid var(--color-text-secondary);
  border-radius: var(--radius-sm);
}

.bar-veil {
  background: color-mix(in srgb, var(--color-surface-solid) 62%, transparent);
}

@media (prefers-reduced-motion: reduce) {
  .bar-ring,
  .bar-veil {
    transition: none;
  }
}
</style>
