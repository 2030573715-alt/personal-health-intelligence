<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'

import MetricChart from '../components/MetricChart.vue'
import PageHeading from '../components/PageHeading.vue'
import ScoreBadge from '../components/ScoreBadge.vue'
import StatePanel from '../components/StatePanel.vue'
import { apiGet, asApiError, type ApiError } from '../api/client'
import { fetchMetrics } from '../api/healthData'
import { fetchV3Devices, fetchV3Factor, type V3Devices, type V3Factor } from '../api/v3'
import type { HealthBaseline, MetricDefinition, MetricSeriesResponse } from '../api/types'
import { navigate, useRoute } from '../router'
import { formatMetricValue, formatPercentRatio } from '../utils/format'
import { V3_WINDOWS, V3_WINDOW_LABELS, dimensionForMetric, normalizeV3Window } from '../v3Constants'
import type { V3Window } from '../api/v3'

const route = useRoute()
const metric = computed(() => route.value.path.split('/')[2] ?? '')
const windowKey = computed<V3Window>(() => normalizeV3Window(route.value.query.window, '90'))
const definition = ref<MetricDefinition | null>(null)
const factor = ref<V3Factor | null>(null)
const series = ref<MetricSeriesResponse | null>(null)
const baseline = ref<HealthBaseline | null>(null)
const devices = ref<V3Devices | null>(null)
const loading = ref(true)
const error = ref<ApiError | null>(null)
/* the device list is the slow call, and it only adds a marker to the chart
   and one line to the notes: the chart is drawn without waiting for it */
const devicesPending = ref(false)
let sequence = 0
const comparability = computed(() => devices.value?.comparability.find((item) => item.metric === metric.value) ?? null)
const deviceMarkers = computed(() => (devices.value?.watch_transitions ?? []).map((t) => ({ date: t.overlap_start ?? t.to_first_date, label: 'Watch 设备切换' })))
const chartPoints = computed(() => (series.value?.points ?? []).map((p) => ({ date: p.local_date, value: p.value })))

function setWindow(value: V3Window): void { navigate(`/metric/${metric.value}`, { window: value }) }

async function load(): Promise<void> {
  const requestId = ++sequence
  loading.value = true; error.value = null; series.value = null; factor.value = null
  devicesPending.value = true
  try {
    const [metrics, seriesResponse, baselines] = await Promise.all([
      fetchMetrics(),
      apiGet<MetricSeriesResponse>(`/api/v1/metrics/${encodeURIComponent(metric.value)}/series`, { window: windowKey.value }),
      apiGet<{ items: HealthBaseline[] }>(`/api/v1/metrics/${encodeURIComponent(metric.value)}/baselines`),
    ])
    if (requestId !== sequence) return
    definition.value = metrics.items.find((item) => item.key === metric.value) ?? null
    series.value = seriesResponse
    baseline.value = baselines.items.find((item) => item.window === windowKey.value) ?? baselines.items.find((item) => item.window === '90') ?? null
    const map = dimensionForMetric(metric.value)
    if (map) {
      try { factor.value = (await fetchV3Factor(map.dimension, map.factor)).factor } catch { factor.value = null }
    }
  } catch (caught) { if (requestId === sequence) { error.value = asApiError(caught); series.value = null } }
  finally { if (requestId === sequence) loading.value = false }
  /* after the page is on screen, and never at the cost of it: a failure here
     leaves the chart as it is rather than replacing it with an error */
  try {
    const deviceResponse = await fetchV3Devices()
    if (requestId === sequence) devices.value = deviceResponse
  } catch { /* the notes simply have nothing to add */ }
  finally { if (requestId === sequence) devicesPending.value = false }
}
watch([metric, windowKey], () => void load(), { immediate: true })
onMounted(() => { if (!series.value && !loading.value) void load() })
</script>

<template>
  <div class="view-stack">
    <PageHeading :title="definition?.label ?? metric" :description="definition?.description ?? '指标时间序列、个人基线参考带与当前/上一周期统计。'">
      <template #actions><a class="btn-back" href="#/dashboard">← 当前状态</a></template>
    </PageHeading>

    <div class="window-tabs" role="group" aria-label="指标时间窗口">
      <button v-for="item in V3_WINDOWS" :key="item" type="button" class="window-tab" :class="{ active: item === windowKey }" :aria-pressed="item === windowKey" @click="setWindow(item)">{{ V3_WINDOW_LABELS[item] }}</button>
    </div>

    <StatePanel v-if="loading" kind="loading" />
    <StatePanel v-else-if="error" kind="error" :error="error" action-label="重新加载" @retry="load" />

    <template v-else-if="series && definition">
      <section class="metric-hero glass-card">
        <div><p class="eyebrow">当前窗口 {{ series.start_date }} — {{ series.end_date }}</p><h2>{{ formatMetricValue(series.points[series.points.length - 1]?.value, series.unit) }}</h2><p class="muted">最新有效日值；本窗口有效 {{ series.valid_days }}/{{ series.calendar_days }} 天（{{ formatPercentRatio(series.coverage_ratio) }}），最低要求 {{ series.minimum_valid_days }} 天。</p></div>
        <div v-if="factor" class="factor-inline"><p class="eyebrow">V3.0 因子</p><ScoreBadge :score="factor.score" :rating="factor.rating" :label="factor.factor_name" /><p class="muted">{{ factor.explanation.summary }}</p></div>
        <div v-else class="factor-inline"><p class="eyebrow">趋势状态</p><p class="muted">该指标未映射到 V3 评分因子，仅作长期趋势展示。单位 {{ formatMetricValue(1, definition.unit).replace('1 ', '') }}。</p></div>
      </section>

      <section v-if="series.sufficient" class="chart-panel glass-card">
        <div class="section-head"><div><h2>每日值走势</h2><p>点只来自后端真实 daily_metrics；虚线/带来自个人基线；空白日期不补 0。</p></div></div>
        <MetricChart :points="chartPoints" :label="definition.label" :unit="definition.unit" :metric="metric" :baseline-center="baseline?.center_value ?? null" :baseline-low="baseline?.dispersion_low ?? null" :baseline-high="baseline?.dispersion_high ?? null" :device-markers="deviceMarkers" :height="330" />
        <p v-if="baseline" class="muted small">参考带：{{ baseline.window }} 基线（中心 {{ formatMetricValue(baseline.center_value, baseline.unit) }}，P25–P75 {{ formatMetricValue(baseline.dispersion_low, baseline.unit) }} ~ {{ formatMetricValue(baseline.dispersion_high, baseline.unit) }}；有效 {{ baseline.valid_day_count }} 天）。</p>
      </section>
      <StatePanel v-else kind="empty" title="数据不足，未绘制趋势图" :message="`本窗口有效 ${series.valid_days} 天，最低要求 ${series.minimum_valid_days} 天；不展示趋势方向或周期比较，也不补 0。`" />

      <section class="glass-card info-panel">
        <h2>口径与设备</h2>
        <dl class="info-grid">
          <div><dt>统计算法</dt><dd>{{ series.daily_algorithm_version }} · {{ series.value_field }}</dd></div>
          <div><dt>当前窗口有效天数</dt><dd>{{ series.valid_days }} 天 / {{ series.calendar_days }} 天 · 样本量 {{ series.sample_count }}</dd></div>
          <div><dt>个人基线</dt><dd>{{ baseline ? `${baseline.window} 天快照 · 有效 ${baseline.valid_day_count} 天` : '—' }}</dd></div>
          <div>
            <dt>设备可比性</dt>
            <!-- no figure until the slow call has answered: a dash reads as
                 "not stated", where an empty value would look like a fact -->
            <dd>{{ devicesPending ? '读取中…' : comparability?.status ?? '—' }}<small v-if="comparability?.note">{{ comparability.note }}</small></dd>
          </div>
        </dl>
        <p class="muted small">{{ devices?.watch_device_handover_note }}</p>
      </section>
    </template>
  </div>
</template>

<style scoped>
.btn-back { border: 1px solid var(--color-border); border-radius: 10px; padding: 8px 13px; font-size: 12px; font-weight: 700; color: var(--color-accent); background: var(--color-surface-solid); }
.metric-hero { padding: 19px 23px; display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); gap: 22px; }
.metric-hero h2 { font-size: 30px; margin: 4px 0 8px; font-variant-numeric: tabular-nums; }
.muted { color: var(--color-text-secondary); font-size: 12px; line-height: 1.6; margin: 0; }
.small { font-size: 11px; margin-top: 8px; }
.factor-inline { border-left: 2px solid var(--color-border); padding-left: 16px; display: grid; gap: 6px; align-content: start; }
.chart-panel, .info-panel { padding: 20px 24px; }
.info-panel h2 { font-size: 16px; margin: 0 0 12px; }
.info-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 13px; margin: 0; }
.info-grid div { border-left: 2px solid var(--color-border); padding-left: 10px; min-width: 0; }
.info-grid dt { color: var(--color-text-secondary); font-size: 10px; margin-bottom: 3px; }
.info-grid dd { margin: 0; font-size: 12px; line-height: 1.5; overflow-wrap: anywhere; }
.info-grid small { display: block; color: var(--color-text-secondary); font-size: 10px; margin-top: 3px; }
@media (max-width: 900px) { .metric-hero { grid-template-columns: 1fr; } .info-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
@media (max-width: 560px) { .metric-hero, .chart-panel, .info-panel { padding: 17px; } .info-grid { grid-template-columns: 1fr; } }
</style>
