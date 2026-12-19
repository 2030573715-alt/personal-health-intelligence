<script setup lang="ts">
import { computed } from 'vue'
import type { V3SparkPoint } from '../api/v3'

const props = withDefaults(defineProps<{ points: V3SparkPoint[]; label: string; height?: number }>(), { height: 44 })
const path = computed(() => {
  const points = props.points.filter((p) => Number.isFinite(p.value))
  if (points.length < 2) return ''
  const values = points.map((p) => p.value)
  const min = Math.min(...values); const max = Math.max(...values)
  const span = max - min || 1
  return points.map((p, i) => { const x = 3 + (i / (points.length - 1)) * 114; const y = 37 - ((p.value - min) / span) * 32; return `${i === 0 ? 'M' : 'L'} ${x.toFixed(1)} ${y.toFixed(1)}` }).join(' ')
})
</script>

<template>
  <div class="mini-chart" :style="{ height: `${height}px` }">
    <svg v-if="path" viewBox="0 0 120 40" preserveAspectRatio="none" role="img" :aria-label="`${label} 迷你趋势图`">
      <path :d="path" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" vector-effect="non-scaling-stroke" />
    </svg>
    <span v-else class="mini-empty">数据不足</span>
  </div>
</template>

<style scoped>
.mini-chart { width: 100%; color: var(--v3-blue, #2663d4); }
svg { display: block; width: 100%; height: 100%; overflow: visible; }
.mini-empty { display: inline-block; color: var(--v3-muted, #6c7a90); font-size: 11px; }
</style>
