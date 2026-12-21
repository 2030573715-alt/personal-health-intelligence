<script setup lang="ts">
/* ══ Overview summary ═════════════════════════════════════════════════════
   What sits under the ring: at rest the two or three changes worth a look,
   with a dimension picked that dimension's own factors. The two never show
   together, so a figure is on the page once.

   Everything is read from what the backend stored: no value is recomputed,
   rescaled or filled in here. */

import { defineAsyncComponent } from 'vue'

import StatusPill from './StatusPill.vue'
import { metricIcon } from '../metricIcons'
import { navigate } from '../router'
import { formatMetricValue, formatSignedNumber } from '../utils/format'
import { trendTone } from '../utils/labels'
import type { V3DimensionKey, V3Highlight } from '../api/v3'

/* the factor list is only needed once a dimension is picked, so its code is
   fetched with the first pick rather than with the page */
const DimensionFactorsAsync = defineAsyncComponent(() => import('./DimensionFactors.vue'))

const props = defineProps<{
  changes: V3Highlight[]
  dimensionKey: V3DimensionKey | null
}>()

function goMetric(metric: string): void {
  navigate(`/metric/${metric}`)
}
</script>

<template>
  <DimensionFactorsAsync v-if="props.dimensionKey" :dimension-key="props.dimensionKey" />

  <section v-else class="change-grid" aria-label="最值得关注的变化">
    <article
      v-for="item in props.changes"
      :key="item.metric"
      class="change-card glass-card"
      role="button"
      tabindex="0"
      @click="goMetric(item.metric)"
      @keydown.enter.prevent="goMetric(item.metric)"
      @keydown.space.prevent="goMetric(item.metric)"
    >
      <div class="change-head">
        <h2>
          <component :is="metricIcon(item.metric)" class="change-icon" :size="16" :stroke-width="1.75" aria-hidden="true" />
          {{ item.metric_label }}
        </h2>
        <StatusPill :tone="trendTone(item.trend_label)" :text="item.trend_label_cn" :dot="false" />
      </div>
      <div class="change-values">
        <strong>{{ formatMetricValue(item.current_value, item.unit) }}</strong>
        <span v-if="item.reference_value !== null">
          上一周期 {{ formatMetricValue(item.reference_value, item.unit) }}
        </span>
      </div>
      <p v-if="item.difference !== null" class="change-delta">
        变化 {{ formatSignedNumber(item.difference, 2) }}
        <template v-if="item.difference_percent !== null">
          （{{ formatSignedNumber(item.difference_percent, 1) }}%）
        </template>
      </p>
    </article>
    <p v-if="!props.changes.length" class="change-empty">当前窗口没有达到阈值的重点变化。</p>
  </section>
</template>

<style scoped>
.change-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: var(--space-4);
}

.change-card {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
  min-width: 0;
  padding: var(--space-4) var(--space-5);
  cursor: pointer;
  outline: none;
  transition: transform var(--duration-base) var(--ease-out),
    border-color var(--duration-base) var(--ease-out);
}

.change-card:hover {
  transform: translateY(-2px);
  border-color: color-mix(in srgb, var(--color-accent) 45%, transparent);
}

.change-card:focus-visible {
  box-shadow: 0 0 0 3px var(--color-focus);
}

.change-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: var(--space-2);
}

.change-head h2 {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  margin: 0;
  color: var(--color-text-primary);
  font-size: var(--font-size-md);
  line-height: var(--line-tight);
}

.change-icon {
  flex: 0 0 auto;
  color: var(--color-text-tertiary);
}

.change-values {
  display: flex;
  flex-direction: column;
  gap: 3px;
}

.change-values strong {
  color: var(--color-text-primary);
  font-size: var(--font-size-xl);
  font-variant-numeric: tabular-nums;
  line-height: 1.15;
}

.change-values span,
.change-delta,
.change-empty {
  color: var(--color-text-secondary);
  font-size: var(--font-size-sm);
  font-variant-numeric: tabular-nums;
}

.change-delta,
.change-empty {
  margin: 0;
}

@media (max-width: 980px) {
  .change-grid {
    grid-template-columns: 1fr;
  }
}

@media (prefers-reduced-motion: reduce) {
  .change-card {
    transition: none;
  }
}
</style>
