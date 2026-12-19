<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'

import PageHeading from '../components/PageHeading.vue'
import StatePanel from '../components/StatePanel.vue'
import TrendMiniChart from '../components/TrendMiniChart.vue'
import { asApiError, type ApiError } from '../api/client'
import { fetchV3Longevity, type V3Longevity, type V3LongevityCard } from '../api/v3'
import { navigate, useRoute } from '../router'
import { formatMetricValue, formatPercentRatio, formatNumber } from '../utils/format'
import { V3_WINDOWS, V3_WINDOW_LABELS, normalizeV3Window } from '../v3Constants'
import type { V3Window } from '../api/v3'

const route = useRoute()
const windowKey = computed<V3Window>(() => normalizeV3Window(route.value.query.window, '90'))
const payload = ref<V3Longevity | null>(null)
const loading = ref(true)
const error = ref<ApiError | null>(null)
let sequence = 0

function setWindow(value: V3Window): void { navigate('/longevity', { window: value }) }
function tone(card: V3LongevityCard): string {
  if (card.trend_label === 'declining' || card.trend_label === 'out_of_baseline') return 'warn'
  if (card.trend_label === 'improving') return 'good'
  if (card.trend_label === 'fluctuating' || card.trend_label === 'insufficient_data') return 'soft'
  return 'neutral'
}
async function load(): Promise<void> {
  const requestId = ++sequence; loading.value = true; error.value = null
  try { const data = await fetchV3Longevity(windowKey.value); if (requestId === sequence) payload.value = data }
  catch (caught) { if (requestId === sequence) { error.value = asApiError(caught); payload.value = null } }
  finally { if (requestId === sequence) loading.value = false }
}
watch(windowKey, () => void load(), { immediate: true })
onMounted(() => { if (!payload.value && !loading.value) void load() })

const annualByMetric = computed(() => {
  const map = new Map<string, { label: string; unit: string; years: Array<{ year: number; value: number; median: number; days: number; complete: boolean; statistic: string }> }>()
  for (const row of payload.value?.annual_trends ?? []) {
    const item = map.get(row.metric) ?? { label: row.label, unit: row.unit, years: [] }
    item.years.push({ year: row.year, value: row.value, median: row.median, days: row.valid_days, complete: row.is_complete, statistic: row.statistic })
    map.set(row.metric, item)
  }
  return [...map.entries()]
})
</script>

<template>
  <div class="view-stack">
    <PageHeading eyebrow="V3.0 · LONGEVITY" title="长期趋势" description="按类别组织的指标卡片墙；每个窗口只展示后端真实计算，稀疏数据不会给出过度确定的结论。" />

    <div class="window-tabs" role="group" aria-label="长期趋势时间窗口">
      <button v-for="item in V3_WINDOWS" :key="item" type="button" class="window-tab" :class="{ active: item === windowKey }" :aria-pressed="item === windowKey" @click="setWindow(item)">{{ V3_WINDOW_LABELS[item] }}</button>
    </div>

    <StatePanel v-if="loading" kind="loading" />
    <StatePanel v-else-if="error" kind="error" :error="error" action-label="重新加载" @retry="load" />

    <template v-else-if="payload">
      <section v-for="group in payload.groups" :key="group.key" class="trend-group">
        <div class="group-head"><h2>{{ group.label }}</h2><span>{{ group.cards.length }} 个指标</span></div>
        <div class="card-grid">
          <article v-for="card in group.cards" :key="card.metric" class="long-card glass-card" role="button" tabindex="0" :aria-label="`${card.label}，${card.trend_summary}。点击查看指标趋势`" @click="navigate(`/metric/${card.metric}`, { window: windowKey })" @keydown.enter="navigate(`/metric/${card.metric}`, { window: windowKey })" @keydown.space.prevent="navigate(`/metric/${card.metric}`, { window: windowKey })">
            <div class="card-head"><div><h3>{{ card.label }}</h3><p>{{ card.is_core ? '核心指标' : '辅助指标' }}<template v-if="card.sparse"> · 稀疏</template></p></div><span class="trend-pill" :class="tone(card)">{{ card.trend_summary }}</span></div>
            <div class="card-value">{{ formatMetricValue(card.current_value, card.unit) }}</div>
            <div class="card-compare"><span v-if="card.reference_value !== null">上一周期 {{ formatMetricValue(card.reference_value, card.unit) }}</span><span v-if="card.difference_percent !== null"> {{ card.difference_percent > 0 ? '+' : '' }}{{ card.difference_percent.toFixed(1) }}%</span></div>
            <TrendMiniChart :points="card.sparkline" :label="card.label" :height="48" />
            <div class="card-foot"><span>有效 {{ card.valid_days }}/{{ card.calendar_days }} 天（{{ formatPercentRatio(card.coverage_ratio) }}）</span><span v-if="card.sparse || !card.sufficient">样本 {{ formatNumber(card.sample_count, 0) }} · 最低 {{ card.minimum_valid_days }} 天</span></div>
            <p v-if="!card.sufficient" class="insufficient-note">数据不足：不给出趋势结论，不补 0。</p>
          </article>
        </div>
      </section>

      <section class="annual-panel glass-card">
        <div class="section-head"><div><p class="section-kicker">ANNUAL RECOMPUTATION</p><h2>年度独立复算（2024–2026）</h2><p>年度值按日历年独立计算；不完整年度与设备切换均已标注。</p></div></div>
        <div class="annual-scroll">
          <table class="annual-table"><thead><tr><th>指标</th><th>年</th><th>统计</th><th>年度值</th><th>中位</th><th>有效天</th><th>年度完整性</th></tr></thead><tbody>
            <template v-for="[metric, item] in annualByMetric" :key="metric"><tr v-for="year in item.years" :key="year.year"><td>{{ item.label }}</td><td>{{ year.year }}</td><td>{{ year.statistic === 'sum' ? '日值之和' : '日均值 mean' }}</td><td>{{ formatNumber(year.value, 2) }} {{ item.unit }}</td><td>{{ formatNumber(year.median, 2) }}</td><td>{{ year.days }}</td><td><span class="completeness" :class="{ partial: !year.complete }">{{ year.complete ? '完整年度' : '不完整年度' }}</span></td></tr></template>
          </tbody></table>
        </div>
        <ul class="notes"><li v-for="note in payload.annual_notes" :key="note">{{ note }}</li><li>{{ payload.device_note }}</li></ul>
      </section>
    </template>
  </div>
</template>

<style scoped>
.window-tabs { display: inline-flex; flex-wrap: wrap; gap: 4px; padding: 4px; border: 1px solid var(--v3-line, #d4e1f0); border-radius: 12px; background: var(--v3-surface-soft, #f5f8fc); width: fit-content; max-width: 100%; }
.window-tab { border: 0; border-radius: 8px; background: transparent; color: var(--v3-muted, #5d6d83); padding: 7px 11px; font-size: 12px; font-weight: 700; cursor: pointer; white-space: nowrap; }
.window-tab.active { background: var(--v3-blue, #2259c8); color: #fff; }
.trend-group { display: grid; gap: 10px; }
.group-head { display: flex; justify-content: space-between; align-items: baseline; gap: 12px; }
.group-head h2 { margin: 0; font-size: 19px; }
.group-head span { color: var(--v3-muted, #61738b); font-size: 11px; }
.card-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 13px; }
.long-card { padding: 16px 17px; display: grid; gap: 7px; cursor: pointer; outline: none; transition: transform .2s ease, border-color .2s ease; }
.long-card:hover { transform: translateY(-2px); border-color: var(--v3-blue, #2663d4); }
.long-card:focus-visible { border-color: var(--v3-blue, #2663d4); box-shadow: 0 0 0 3px rgba(38, 99, 212, .22); }
.card-head { display: flex; justify-content: space-between; gap: 8px; align-items: flex-start; }
.card-head h3 { margin: 0 0 2px; font-size: 15px; }
.card-head p { margin: 0; color: var(--v3-muted, #61738b); font-size: 10px; }
.trend-pill { font-size: 10px; padding: 3px 7px; border-radius: 99px; background: var(--v3-surface-soft, #edf2fa); color: var(--v3-muted, #61738b); text-align: right; line-height: 1.4; }
.trend-pill.warn { background: #fff2d7; color: #8a5900; }
.trend-pill.good { background: #e3f6ec; color: #17644a; }
.trend-pill.soft { background: #e8f0ff; color: #214d9c; }
.card-value { font-size: 25px; line-height: 1.1; font-weight: 800; font-variant-numeric: tabular-nums; }
.card-compare { display: flex; flex-wrap: wrap; gap: 3px 8px; color: var(--v3-muted, #61738b); font-size: 11px; }
.card-foot { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 3px 8px; color: var(--v3-muted, #61738b); font-size: 10px; line-height: 1.45; }
.insufficient-note { margin: 0; color: #8a5900; font-size: 10px; }
.annual-panel { padding: 22px 24px; }
.annual-scroll { overflow-x: auto; }
.annual-table { width: 100%; border-collapse: collapse; min-width: 720px; font-size: 12px; }
.annual-table th { text-align: left; padding: 8px 8px; color: var(--v3-muted, #61738b); font-size: 10px; border-bottom: 1px solid var(--v3-line, #d9e5f2); }
.annual-table td { padding: 8px 8px; border-bottom: 1px solid var(--v3-line, #eaf0f8); font-variant-numeric: tabular-nums; }
.completeness { display: inline-block; padding: 2px 7px; border-radius: 99px; background: #e3f6ec; color: #17644a; font-size: 10px; white-space: nowrap; }
.completeness.partial { background: #fff2d7; color: #8a5900; }
.notes { margin: 12px 0 0; padding-left: 18px; color: var(--v3-muted, #61738b); font-size: 11px; line-height: 1.7; }
@media (max-width: 1100px) { .card-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
@media (max-width: 650px) { .card-grid { grid-template-columns: 1fr; } .card-head { flex-direction: column; } .trend-pill { text-align: left; } }
</style>
