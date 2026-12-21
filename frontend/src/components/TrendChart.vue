<script setup lang="ts">
/* One chart: draws the option it is given, sizes itself to the box it is in,
   and lets go of the canvas when it leaves. It holds no data and decides
   nothing about what is drawn.

   It reports how wide it is, because some drawing decisions depend on that:
   a stack cannot afford a hairline between its parts when a bar is three
   pixels wide. The chart is the only thing that knows the width. */
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'

import { init, type ChartOption, type EChartsType } from '../charts/echarts'

const props = withDefaults(
  defineProps<{
    option: ChartOption
    label: string
    height?: number
  }>(),
  { height: 168 },
)
const emit = defineEmits<{ width: [px: number] }>()

const root = ref<HTMLDivElement | null>(null)
let chart: EChartsType | null = null
let observer: ResizeObserver | null = null
let lastWidth = 0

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
}

function measure(): void {
  if (!chart || !root.value) return
  const before = lastWidth
  const width = report()
  if (width === before || width === 0) return
  chart.resize()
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
  <div
    ref="root"
    class="trend-chart"
    role="img"
    :aria-label="props.label"
    :style="{ height: `${props.height}px` }"
  />
</template>

<style scoped>
.trend-chart {
  width: 100%;
  min-width: 0;
}
</style>
