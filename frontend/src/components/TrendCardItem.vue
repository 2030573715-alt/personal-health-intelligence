<script setup lang="ts">
/* One trend card. It shows what the model decided for it and nothing more:
   the figure, the comparison, the chart and the coverage. What the chart
   cannot say by itself is in the tooltip, not in a sentence under it. */
import { computed, ref } from 'vue'

import TrendChart from './TrendChart.vue'
import { BAR_PLOT, STACK_PLOT, barOption, lineOption, radarOption, scatterOption, sleepStackOption } from '../charts/options'
import { domainColor, sleepStageColors, stackSeparator } from '../chartTheme'
import { metricIcon } from '../metricIcons'
import type { MetricCard, TrendCard, UnavailableCard } from '../trendModel'
import { formatMetricValue, formatNumber, formatPercentRatio, unitLabel } from '../utils/format'

const props = defineProps<{ card: TrendCard }>()
const emit = defineEmits<{ open: [metric: string] }>()

/* how wide the chart's box is: a stack cannot afford a hairline between its
   parts when a bar is three pixels wide */
const chartWidth = ref(0)

const metric = computed(() => (props.card.kind === 'metric' ? (props.card as MetricCard) : null))
const empty = computed(() => (props.card.kind === 'unavailable' ? (props.card as UnavailableCard) : null))

const option = computed(() => {
  const card = props.card
  if (card.kind === 'metric') {
    const common = { points: card.points, label: card.label, unit: card.unit, color: domainColor(card.metric) }
    if (card.chart === 'line') return lineOption({ ...common, band: card.band })
    if (card.chart === 'bar') return barOption(common)
    return scatterOption(common)
  }
  if (card.kind === 'sleep') {
    return sleepStackOption({
      rows: card.rows,
      colors: sleepStageColors(),
      separator: stackSeparator(),
      containerWidth: chartWidth.value,
      unit: card.unit,
    })
  }
  if (card.kind === 'radar') return radarOption({ dimensions: card.dimensions, name: card.label })
  return null
})

/* the radar carries four axes and their names, so it needs more room than a
   single series does */
const chartHeight = computed(() => (props.card.kind === 'radar' ? 300 : 168))

/* Only a bar chart frames its column. A line and a scatter have no column to
   put a box round, and the radar has no columns at all. */
const frame = computed(() => {
  if (props.card.kind === 'sleep') return STACK_PLOT
  if (props.card.kind === 'metric' && props.card.chart === 'bar') return BAR_PLOT
  return null
})

const chartLabel = computed(() => {
  const card = props.card
  if (card.kind === 'sleep') return '每晚睡眠时长，按核心、深睡、REM 与未归类拆分；单位小时'
  if (card.kind === 'radar') return '四个维度得分，统一 0–100 量尺'
  if (card.kind === 'metric') {
    const shape = { bar: '柱状图', line: '折线图', scatter: '点阵图' }[card.chart]
    /* the unit is spoken in Chinese: the backend's `count/min` would be read
       out as a code */
    return `${card.label}${shape}，单位${unitLabel(card.unit)}`
  }
  return ''
})

/* The card's one figure, and the comparison beside it. The previous period is
   a different number, so it is labelled; the percentage is a third. */
const figure = computed(() => {
  const card = props.card
  if (card.kind === 'sleep') {
    return {
      value: formatMetricValue(card.dailyAverage, 'h'),
      reference:
        card.dailyAverageReference === null
          ? null
          : `上一周期 ${formatMetricValue(card.dailyAverageReference, 'h')}`,
      change: card.dailyAverageChangePercent,
    }
  }
  if (card.kind === 'metric') {
    return {
      value: formatMetricValue(card.current, card.unit),
      reference: card.reference === null ? null : `上一周期 ${formatMetricValue(card.reference, card.unit)}`,
      change: card.changePercent,
    }
  }
  return null
})

const coverage = computed(() => {
  const card = props.card
  if (card.kind !== 'metric' && card.kind !== 'sleep') return null
  return `有效 ${card.validDays}/${card.calendarDays} 天（${formatPercentRatio(card.coverageRatio)}）`
})

function open(): void {
  if (metric.value) emit('open', metric.value.metric)
}
</script>

<template>
  <article
    v-if="empty"
    class="trend-card is-empty glass-card"
    :aria-label="`${empty.label}：${empty.reason}`"
  >
    <header class="card-head">
      <component :is="metricIcon(empty.key)" class="card-icon" :size="15" :stroke-width="1.75" aria-hidden="true" />
      <h3>{{ empty.label }}</h3>
    </header>
    <p class="empty-reason">{{ empty.reason }}</p>
  </article>

  <article
    v-else
    class="trend-card glass-card"
    :class="{ 'is-link': metric, 'is-wide': card.kind === 'radar' || card.kind === 'sleep' }"
    :role="metric ? 'button' : undefined"
    :tabindex="metric ? 0 : undefined"
    :aria-label="metric ? `${metric.label}，${metric.trendSummary}。查看每日值` : undefined"
    @click="open"
    @keydown.enter="open"
    @keydown.space.prevent="open"
  >
    <header class="card-head">
      <component
        :is="metricIcon(card.key)"
        class="card-icon"
        :style="{ color: card.kind === 'metric' ? domainColor(card.metric) : undefined }"
        :size="15"
        :stroke-width="1.75"
        aria-hidden="true"
      />
      <h3>{{ card.label }}</h3>
      <span v-if="card.kind === 'metric' || card.kind === 'sleep'" class="trend-pill" :class="card.trendTone">
        {{ card.trendSummary }}
      </span>
    </header>

    <div v-if="figure" class="card-figure">
      <span class="figure-value">{{ figure.value }}</span>
      <span v-if="figure.reference" class="figure-reference">{{ figure.reference }}</span>
      <span v-if="figure.change !== null" class="figure-change">
        {{ figure.change > 0 ? '+' : '' }}{{ formatNumber(figure.change, 1) }}%
      </span>
    </div>

    <TrendChart
      v-if="option"
      :option="option"
      :label="chartLabel"
      :height="chartHeight"
      :frame="frame"
      @width="chartWidth = $event"
    />

    <footer class="card-foot">
      <span v-if="coverage">{{ coverage }}</span>
      <span v-if="card.kind === 'metric' && !card.sufficient">最低要求 {{ card.minimumValidDays }} 天</span>
      <span v-if="card.kind === 'sleep' && !card.sufficient">最低要求 {{ card.minimumValidDays }} 天</span>
    </footer>
  </article>
</template>

<style scoped>
.trend-card {
  display: grid;
  gap: var(--space-3);
  align-content: start;
  min-width: 0;
  outline: none;
}

/* the whole card is the way through to the metric's daily values, so a
   separate link under every chart is not needed */
.trend-card.is-link {
  cursor: pointer;
  transition: transform var(--duration-base) var(--ease-out),
    border-color var(--duration-base) var(--ease-out);
}

.trend-card.is-link:hover {
  transform: translateY(-2px);
  border-color: color-mix(in srgb, var(--color-accent) 45%, transparent);
}

.trend-card.is-link:focus-visible {
  border-color: var(--color-accent);
  box-shadow: var(--shadow-focus);
}

/* the radar and the sleep stack carry a whole structure rather than one
   series, so they take the row and the other cards keep their columns */
.trend-card.is-wide {
  grid-column: 1 / -1;
}

.card-head {
  display: flex;
  /* a narrow card lets the trend pill drop under the name rather than
     squeezing the name into one character a line */
  flex-wrap: wrap;
  align-items: flex-start;
  gap: var(--space-1) var(--space-2);
  min-width: 0;
}

.card-head h3 {
  flex: 1;
  min-width: 0;
  margin: 0;
  color: var(--color-text-primary);
  font-size: var(--font-size-md);
  font-weight: var(--font-weight-semibold);
  line-height: var(--line-tight);
  /* a metric's name is not decoration: it wraps rather than being cut off */
  overflow-wrap: anywhere;
}

.card-icon {
  flex: none;
  color: var(--color-text-tertiary);
}

.trend-pill {
  flex: none;
  padding: 2px 7px;
  border-radius: var(--radius-pill);
  background: var(--color-surface-muted);
  color: var(--color-text-secondary);
  font-size: var(--font-size-xs);
  line-height: 1.4;
  white-space: nowrap;
}

.trend-pill.warn {
  background: var(--tone-warn-bg);
  color: var(--tone-warn-text);
}

.trend-pill.good {
  background: var(--tone-good-bg);
  color: var(--tone-good-text);
}

.trend-pill.soft {
  background: var(--tone-info-bg);
  color: var(--tone-info-text);
}

.card-figure {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: var(--space-1) var(--space-3);
  min-width: 0;
}

.figure-value {
  color: var(--color-text-primary);
  font-size: var(--font-size-xl);
  font-weight: var(--font-weight-semibold);
  font-variant-numeric: tabular-nums;
  line-height: var(--line-tight);
}

.figure-reference,
.figure-change {
  color: var(--color-text-secondary);
  font-size: var(--font-size-xs);
  font-variant-numeric: tabular-nums;
}

.card-foot {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  gap: var(--space-1) var(--space-3);
  color: var(--color-text-tertiary);
  font-size: var(--font-size-xs);
  line-height: var(--line-normal);
}

</style>
