<script setup lang="ts">
import { computed } from 'vue'

import type { V3Factor } from '../api/v3'
import { formatMetricValue, formatPercentRatio } from '../utils/format'
import { directionText, exclusionLabel, methodLabel } from '../v3Constants'

const props = defineProps<{ factor: V3Factor }>()
const emit = defineEmits<{ select: [] }>()
const f = computed(() => props.factor)
const baselineCenter = computed(() => f.value.baseline?.center ?? null)
const coverage = computed(() => f.value.coverage ?? {})
const anchorText = computed(() => {
  const a = f.value.anchors ?? {}
  const method = f.value.method
  if (method === 'clinical_anchor') return `0 分 ${formatMetricValue(Number(a.zero), f.value.unit)} · 满分 ${formatMetricValue(Number(a.full), f.value.unit)}`
  if (method === 'inferred_composite') return `源因子平均（${(f.value.sources ?? []).join(' + ')}）`
  if (method === 'display_only') return '仅展示，不进入维度分'
  if (a.full_low !== undefined) return `常态带 ${formatMetricValue(Number(a.full_low), f.value.unit)} ~ ${formatMetricValue(Number(a.full_high), f.value.unit)}`
  if (a.zero !== undefined) return `0 分 ${formatMetricValue(Number(a.zero), f.value.unit)} · 满分 ${formatMetricValue(Number(a.full), f.value.unit)}`
  return '—'
})
const explain = computed(() => f.value.explanation?.summary || f.value.basis || '')
function key(e: KeyboardEvent) { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); emit('select') } }
</script>

<template>
  <article class="factor-card glass-card" :class="{ excluded: !f.included_in_dimension }" role="button" tabindex="0" :aria-label="`${f.factor_name}，${f.score === null ? exclusionLabel(f.exclusion_reason) : `${f.rating}，${f.score} 分`}。点击查看`" @click="emit('select')" @keydown="key">
    <div class="factor-head">
      <div>
        <p class="factor-kicker">{{ methodLabel(f.method) }} · 权重 {{ f.weight }}</p>
        <h3>{{ f.factor_name }}</h3>
      </div>
      <div v-if="f.included_in_dimension && f.score !== null" class="factor-score">
        <strong>{{ f.score.toFixed(1) }}</strong><small>因子分 / 10</small>
      </div>
      <div v-else class="factor-unscored">{{ f.score === null ? '未评分' : f.score.toFixed(1) }}</div>
    </div>
    <p v-if="f.rating && f.included_in_dimension" class="factor-rating">{{ f.rating }}</p>
    <p v-else class="factor-rating excluded-copy">{{ exclusionLabel(f.exclusion_reason) }}</p>
    <dl class="factor-facts">
      <div><dt>本期中位值</dt><dd>{{ formatMetricValue(f.current_value, f.unit) }}</dd></div>
      <div><dt>个人基线中心</dt><dd>{{ baselineCenter === null ? '—' : formatMetricValue(baselineCenter, f.unit) }}</dd></div>
      <div><dt>有效天数 / 覆盖</dt><dd>{{ coverage.valid_days ?? 0 }} / {{ coverage.expected_days ?? 0 }}（{{ formatPercentRatio(coverage.ratio) }}）</dd></div>
      <div><dt>锚点</dt><dd>{{ anchorText }}</dd></div>
    </dl>
    <p class="factor-explanation">{{ explain }}</p>
    <div class="factor-foot">
      <span>{{ directionText(f.direction) }}</span>
      <span>{{ f.rule_version }}</span>
    </div>
  </article>
</template>

<style scoped>
.factor-card { padding: 18px 18px 15px; cursor: pointer; outline: none; display: flex; flex-direction: column; gap: 8px; transition: transform .2s ease, box-shadow .2s ease, border-color .2s ease; }
.factor-card:hover { transform: translateY(-2px); border-color: var(--color-accent); }
.factor-card:focus-visible { border-color: var(--color-accent); box-shadow: var(--shadow-focus); }
.factor-card.excluded { background: color-mix(in srgb, var(--color-surface-solid) 84%, var(--color-text-tertiary)); }
.factor-head { display: flex; justify-content: space-between; align-items: flex-start; gap: 12px; }
.factor-kicker { margin: 0 0 4px; color: var(--color-text-secondary); font-size: 10px; font-weight: 700; letter-spacing: .03em; }
.factor-head h3 { margin: 0; font-size: 16px; line-height: 1.4; }
.factor-score { display: flex; flex-direction: column; align-items: flex-end; white-space: nowrap; }
.factor-score strong { font-size: 27px; line-height: 1; color: var(--color-text-primary); font-variant-numeric: tabular-nums; }
.factor-score small { color: var(--color-text-secondary); font-size: 10px; margin-top: 3px; }
.factor-unscored { border-radius: 99px; background: var(--color-surface-muted); color: var(--color-text-secondary); font-size: 11px; padding: 5px 9px; white-space: nowrap; }
.factor-rating { margin: 0; color: var(--color-accent); font-size: 12px; font-weight: 800; }
.factor-rating.excluded-copy { color: var(--color-text-secondary); font-weight: 600; }
.factor-facts { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 7px 12px; margin: 4px 0 2px; }
.factor-facts div { min-width: 0; }
.factor-facts dt { margin: 0 0 2px; color: var(--color-text-secondary); font-size: 10px; }
.factor-facts dd { margin: 0; color: var(--color-text-primary); font-size: 12px; line-height: 1.45; overflow-wrap: anywhere; }
.factor-explanation { margin: 2px 0 0; color: var(--color-text-secondary); font-size: 11px; line-height: 1.6; }
.factor-foot { display: flex; justify-content: space-between; gap: 8px; margin-top: auto; padding-top: 5px; color: var(--color-text-secondary); font-size: 10px; }
@media (max-width: 520px) { .factor-card { padding: 16px; } }
</style>
