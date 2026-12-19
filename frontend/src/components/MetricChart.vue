<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import * as echarts from 'echarts'
import type { EChartsOption, EChartsType } from 'echarts'

import { formatMetricValue, formatNumber } from '../utils/format'

export interface MetricChartPoint {
  date: string
  value: number | null
}

const props = withDefaults(
  defineProps<{
    points: MetricChartPoint[]
    label: string
    unit: string
    referenceValue?: number | null
    baselineCenter?: number | null
    baselineLow?: number | null
    baselineHigh?: number | null
    deviceMarkers?: Array<{ date: string; label: string }>
    height?: number
  }>(),
  { referenceValue: null, baselineCenter: null, baselineLow: null, baselineHigh: null, deviceMarkers: () => [], height: 320 },
)

const chartRoot = ref<HTMLDivElement | null>(null)
let chart: EChartsType | null = null
let resizeObserver: ResizeObserver | null = null

function markLines(): Array<Record<string, unknown>> {
  const items: Array<Record<string, unknown>> = []
  if (props.referenceValue !== null) {
    items.push({
      yAxis: props.referenceValue,
      name: '参考周期中位数',
      lineStyle: { color: '#d39c37', type: 'dashed', width: 1.5 },
      label: { formatter: '参考周期', position: 'insideEndTop', color: '#936718', fontSize: 10 },
    })
  }
  if (props.baselineCenter !== null) {
    items.push({
      yAxis: props.baselineCenter,
      name: '个人基线中心',
      lineStyle: { color: '#6f64c9', type: 'dotted', width: 1.5 },
      label: { formatter: '基线中心', position: 'insideEndTop', color: '#564da6', fontSize: 10 },
    })
  }
  for (const marker of props.deviceMarkers ?? []) {
    items.push({
      xAxis: marker.date,
      name: marker.label,
      lineStyle: { color: '#8b5cf6', type: 'dashed', width: 1.5 },
      label: { formatter: '设备', position: 'insideEndTop', color: '#6d28d9', fontSize: 10 },
    })
  }
  return items
}

function renderChart(): void {
  if (!chartRoot.value) return
  if (!chart) {
    chart = echarts.init(chartRoot.value, undefined, { renderer: 'canvas' })
  }
  const option: EChartsOption = {
    animationDuration: 260,
    grid: { left: 58, right: 28, top: 20, bottom: 42 },
    tooltip: {
      trigger: 'axis',
      confine: true,
      valueFormatter: (value) =>
        typeof value === 'number' ? formatMetricValue(value, props.unit, 2) : '—',
    },
    xAxis: {
      type: 'category',
      boundaryGap: false,
      data: props.points.map((point) => point.date),
      axisLine: { lineStyle: { color: '#c9d5e7' } },
      axisTick: { show: false },
      axisLabel: { color: '#738199', fontSize: 10, hideOverlap: true },
    },
    yAxis: {
      type: 'value',
      scale: true,
      splitLine: { lineStyle: { color: '#e9eff8' } },
      axisLabel: { color: '#738199', fontSize: 10, formatter: (value: number) => formatNumber(Number(value), 1) },
    },
    series: [
      {
        name: props.label,
        type: 'line',
        data: props.points.map((point) => point.value),
        connectNulls: false,
        showSymbol: props.points.length <= 14,
        symbolSize: 5,
        smooth: false,
        lineStyle: { color: '#2562ce', width: 2.2 },
        itemStyle: { color: '#2562ce' },
        areaStyle: { color: 'rgba(71, 127, 231, 0.08)' },
        markLine: {
          silent: true,
          symbol: 'none',
          data: markLines(),
        },
        markArea:
          props.baselineLow != null && props.baselineHigh != null
            ? {
                silent: true,
                itemStyle: { color: 'rgba(111, 100, 201, 0.08)' },
                data: [[{ yAxis: props.baselineLow }, { yAxis: props.baselineHigh }]],
              }
            : undefined,
      },
    ],
  }
  chart.setOption(option, true)
}

function resize(): void {
  chart?.resize()
}

onMounted(() => {
  renderChart()
  window.addEventListener('resize', resize)
  if (typeof ResizeObserver !== 'undefined' && chartRoot.value) {
    resizeObserver = new ResizeObserver(resize)
    resizeObserver.observe(chartRoot.value)
  }
})

watch(
  () => [props.points, props.label, props.unit, props.referenceValue, props.baselineCenter, props.baselineLow, props.baselineHigh, props.deviceMarkers],
  () => renderChart(),
  { deep: true },
)

onBeforeUnmount(() => {
  window.removeEventListener('resize', resize)
  resizeObserver?.disconnect()
  chart?.dispose()
  chart = null
})
</script>

<template>
  <div
    ref="chartRoot"
    class="metric-chart"
    role="img"
    :aria-label="`${props.label}日值折线图，单位 ${props.unit}`"
    :style="{ height: `${props.height}px` }"
  />
</template>

<style scoped>
.metric-chart {
  width: 100%;
  min-width: 0;
}
</style>
