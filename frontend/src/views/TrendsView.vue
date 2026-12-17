<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'

import MetricChart from '../components/MetricChart.vue'
import PageHeading from '../components/PageHeading.vue'
import StatePanel from '../components/StatePanel.vue'
import TrendTag from '../components/TrendTag.vue'
import WindowSwitch from '../components/WindowSwitch.vue'
import { asApiError, type ApiError } from '../api/client'
import { fetchMetrics, fetchSeries, fetchTrend } from '../api/healthData'
import type {
  AssessmentOut,
  MetricDefinition,
  MetricSeriesResponse,
  TrendWindow,
} from '../api/types'
import { dimensionForMetric, DIMENSION_BY_CODE, normalizeWindow } from '../constants'
import { buildHash, navigate, useRoute } from '../router'
import {
  formatDateRange,
  formatMetricValue,
  formatNumber,
  formatPercentRatio,
  formatSignedNumber,
  unitLabel,
} from '../utils/format'
import { directionLabel } from '../utils/labels'

const route = useRoute()
const windowKey = computed<TrendWindow>(() => normalizeWindow(route.value.query.window))

const metrics = ref<MetricDefinition[]>([])
const metricsLoading = ref(true)
const metricsError = ref<ApiError | null>(null)

const series = ref<MetricSeriesResponse | null>(null)
const trend = ref<AssessmentOut | null>(null)
const loading = ref(false)
const error = ref<ApiError | null>(null)
let dataSequence = 0

const metricKey = computed(() => {
  if (!metrics.value.length) return ''
  const requested = route.value.query.metric
  if (requested && metrics.value.some((item) => item.key === requested)) return requested
  return metrics.value.find((item) => item.key === 'heart_rate')?.key
    ?? metrics.value.find((item) => item.is_core)?.key
    ?? metrics.value[0]?.key
    ?? ''
})

const metric = computed(() => metrics.value.find((item) => item.key === metricKey.value) ?? null)
const coreMetrics = computed(() => metrics.value.filter((item) => item.is_core))
const extendedMetrics = computed(() => metrics.value.filter((item) => !item.is_core))
const dimensionCode = computed(() => dimensionForMetric(metricKey.value))
const dimensionLink = computed(() =>
  dimensionCode.value ? buildHash(`/assessment/${dimensionCode.value}`, { window: windowKey.value }) : '',
)

const chartPoints = computed(() =>
  (series.value?.points ?? []).map((point) => ({
    date: point.local_date,
    value: point.value,
  })),
)

const chartSufficient = computed(
  () =>
    Boolean(series.value?.sufficient) &&
    trend.value?.data_sufficiency === 'sufficient' &&
    trend.value?.trend_label !== 'insufficient_data',
)

const chartReasons = computed(() => {
  const reasons = trend.value?.evidence_json.data_sufficiency.reasons
  return Array.isArray(reasons) ? reasons : []
})

const baselineCenter = computed(() => {
  const baseline = trend.value?.evidence_json.baseline
  return baseline?.sufficient ? baseline.center_value : null
})

async function loadMetrics(): Promise<void> {
  metricsLoading.value = true
  metricsError.value = null
  try {
    const result = await fetchMetrics()
    metrics.value = result.items
  } catch (error) {
    metricsError.value = asApiError(error)
  } finally {
    metricsLoading.value = false
  }
}

async function loadData(): Promise<void> {
  const key = metricKey.value
  if (!key) return
  const requestId = ++dataSequence
  loading.value = true
  error.value = null
  series.value = null
  trend.value = null
  try {
    const [nextSeries, nextTrend] = await Promise.all([
      fetchSeries(key, windowKey.value),
      fetchTrend(key, windowKey.value),
    ])
    if (requestId !== dataSequence) return
    series.value = nextSeries
    trend.value = nextTrend
  } catch (caught) {
    if (requestId !== dataSequence) return
    error.value = asApiError(caught)
  } finally {
    if (requestId === dataSequence) loading.value = false
  }
}

function setWindow(value: TrendWindow): void {
  navigate('/trends', { ...route.value.query, metric: metricKey.value, window: value })
}

function onMetricChange(event: Event): void {
  const value = (event.target as HTMLSelectElement).value
  navigate('/trends', { ...route.value.query, metric: value, window: windowKey.value })
}

onMounted(() => {
  void loadMetrics()
})

watch([metricKey, windowKey], () => void loadData(), { immediate: true })
</script>

<template>
  <div class="view-stack">
    <PageHeading
      eyebrow="LONG-TERM TRENDS"
      title="长期趋势"
      description="选择一个指标和时间窗口，查看后端按个人基线计算的日值走势、周期比较与数据充分性。"
    />

    <section class="panel controls" aria-label="趋势筛选">
      <div class="control-block metric-control">
        <label for="trend-metric">选择指标</label>
        <select
          id="trend-metric"
          class="metric-select"
          :value="metricKey"
          :disabled="metricsLoading || !metrics.length"
          @change="onMetricChange"
        >
          <optgroup label="核心指标">
            <option v-for="item in coreMetrics" :key="item.key" :value="item.key">
              {{ item.label }} · {{ unitLabel(item.unit) }}
            </option>
          </optgroup>
          <optgroup label="扩展指标">
            <option v-for="item in extendedMetrics" :key="item.key" :value="item.key">
              {{ item.label }} · {{ unitLabel(item.unit) }}
            </option>
          </optgroup>
        </select>
        <p v-if="metric" class="control-note">{{ metric.description }}</p>
      </div>
      <div class="control-block range-control">
        <span class="control-label">时间范围</span>
        <WindowSwitch :model-value="windowKey" @update:model-value="setWindow" />
        <p v-if="dimensionLink" class="control-note">
          <a :href="dimensionLink">打开 {{ DIMENSION_BY_CODE[dimensionCode!]?.label }} 专项评估 →</a>
        </p>
      </div>
    </section>

    <StatePanel
      v-if="metricsLoading"
      kind="loading"
      title="正在加载指标目录"
      message="正在获取后端真实的指标定义和数据范围。"
    />
    <StatePanel
      v-else-if="metricsError"
      kind="error"
      :error="metricsError"
      action-label="重新加载"
      @retry="loadMetrics"
    />
    <StatePanel v-else-if="!metrics.length" kind="empty" title="暂无指标" message="后端尚未注册任何每日指标。" />

    <StatePanel v-else-if="loading" kind="loading" title="正在加载趋势数据" message="正在读取系列和趋势评估。" />
    <StatePanel
      v-else-if="error"
      kind="error"
      :error="error"
      action-label="重新加载"
      @retry="loadData"
    />

    <template v-else-if="series && trend">
      <section class="trend-head panel">
        <div class="trend-head-top">
          <div>
            <p class="section-kicker">当前指标</p>
            <div class="trend-title">
              <h2>{{ metric?.label ?? series.label }}</h2>
              <TrendTag :label="trend.trend_label" />
            </div>
          </div>
          <span class="period">
            {{ formatDateRange(trend.period_start, trend.period_end) }}
          </span>
        </div>
        <p v-if="chartSufficient" class="trend-sub">
          当前周期中位数 {{ formatMetricValue(trend.current_period_value, metric?.unit, 2) }} ·
          参考周期中位数 {{ formatMetricValue(trend.reference_period_value, metric?.unit, 2) }}
        </p>
        <p v-else class="trend-sub">当前窗口数据不足，不展示周期比较或趋势结论。</p>
        <p v-if="metric" class="direction-note">
          方向规则：{{ directionLabel(metric.direction) }} · 单位：{{ unitLabel(metric.unit) }}
        </p>
      </section>

      <div v-if="!chartSufficient" class="notice notice-warning">
        <span aria-hidden="true">△</span>
        <div>
          <strong>当前窗口的数据不足，因此没有绘制趋势图，也没有给出趋势结论。</strong>
          <p>
            有效 {{ series.valid_days }} / {{ series.calendar_days }} 天（{{ formatPercentRatio(series.coverage_ratio, 1) }}），
            最低要求 {{ series.minimum_valid_days }} 天。
            <template v-if="chartReasons.length">{{ chartReasons.join('；') }}</template>
          </p>
        </div>
      </div>

      <section class="panel chart-panel">
        <div class="section-head">
          <div>
            <h2>每日值走势</h2>
            <p>图表来自后端 /api/v1/metrics/{{ series.metric }}/series 的日值；参考线和基线中心来自趋势评估。</p>
          </div>
        </div>

        <template v-if="chartSufficient">
          <div class="stat-grid">
            <div class="stat-card">
              <div class="stat-label">当前周期中位数</div>
              <div class="stat-value">{{ formatMetricValue(trend.current_period_value, metric?.unit, 2) }}</div>
            </div>
            <div class="stat-card">
              <div class="stat-label">前一参考周期中位数</div>
              <div class="stat-value">{{ formatMetricValue(trend.reference_period_value, metric?.unit, 2) }}</div>
            </div>
            <div class="stat-card">
              <div class="stat-label">相对个人基线稳健偏离 z</div>
              <div class="stat-value">{{ formatSignedNumber(trend.deviation) }}</div>
              <div class="stat-note">描述性统计量，不是显著性检验</div>
            </div>
            <div class="stat-card">
              <div class="stat-label">有效天数 / 样本数</div>
              <div class="stat-value">{{ series.valid_days }} 天</div>
              <div class="stat-note">{{ formatNumber(series.sample_count, 0) }} 个样本 · {{ formatPercentRatio(series.coverage_ratio, 1) }}</div>
            </div>
          </div>

          <MetricChart
            :points="chartPoints"
            :label="metric?.label ?? series.label"
            :unit="metric?.unit ?? series.unit"
            :reference-value="trend.reference_period_value"
            :baseline-center="baselineCenter"
            :height="360"
          />
          <p class="chart-note">虚线为前一参考周期中位数；点线为个人基线中心。数据不足时不绘制。</p>
        </template>

        <StatePanel
          v-else
          kind="empty"
          title="数据不足，不展示图表"
          :message="`有效 ${series.valid_days} / ${series.calendar_days} 天，最低要求 ${series.minimum_valid_days} 天。`"
        />

        <dl class="method-list">
          <div>
            <dt>规则版本</dt>
            <dd>{{ trend.rule_version }}</dd>
          </div>
          <div>
            <dt>数据充分性</dt>
            <dd>{{ trend.data_sufficiency === 'sufficient' ? '数据充分' : '数据不足' }}</dd>
          </div>
          <div>
            <dt>基线中心</dt>
            <dd>{{ formatMetricValue(baselineCenter, metric?.unit, 2) }}</dd>
          </div>
          <div>
            <dt>窗口样本</dt>
            <dd>{{ formatNumber(series.sample_count, 0) }}</dd>
          </div>
        </dl>
      </section>

      <ul v-if="trend.evidence_json.caveats.length" class="caveat-list">
        <li v-for="caveat in trend.evidence_json.caveats" :key="caveat">{{ caveat }}</li>
      </ul>
    </template>

    <StatePanel v-else kind="empty" title="请选择一个指标" message="选择指标后可查看长期趋势。" />
  </div>
</template>

<style scoped>
.controls {
  display: grid;
  grid-template-columns: minmax(0, 1.4fr) minmax(240px, 0.9fr);
  gap: 20px;
  align-items: start;
}

.control-block {
  display: grid;
  gap: 7px;
  min-width: 0;
}

.control-block label,
.control-label {
  color: #536883;
  font-size: 12px;
  font-weight: 700;
}

.metric-select {
  width: 100%;
  max-width: 560px;
  min-height: 39px;
  padding: 8px 36px 8px 11px;
  border: 1px solid #c9d8eb;
  border-radius: 10px;
  background: #ffffff;
  color: #1e3657;
  font-size: 14px;
  cursor: pointer;
}

.metric-select:focus {
  outline: 2px solid rgba(38, 99, 212, 0.28);
  outline-offset: 1px;
  border-color: #5a8ae2;
}

.control-note {
  color: #7b899d;
  font-size: 11px;
  line-height: 1.55;
}

.control-note a {
  color: #3264bd;
  font-weight: 700;
}

.trend-head {
  border-color: #d4e2f6;
  background:
    radial-gradient(circle at 100% 0%, rgba(82, 136, 237, 0.1), transparent 38%),
    #ffffff;
}

.trend-head-top {
  display: flex;
  justify-content: space-between;
  gap: 16px;
  align-items: flex-start;
}

.trend-title {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
}

.trend-title h2 {
  color: #162c48;
  font-size: clamp(25px, 3.7vw, 34px);
  letter-spacing: -0.025em;
}

.period {
  color: #73839b;
  font-size: 12px;
  white-space: nowrap;
}

.trend-sub {
  margin: 13px 0 0;
  color: #3f5775;
  font-size: 14px;
  line-height: 1.6;
}

.direction-note {
  margin: 8px 0 0;
  color: #7b899d;
  font-size: 11px;
}

.chart-panel .stat-grid {
  margin-bottom: 18px;
}

.chart-note {
  margin-top: 10px;
  color: #8290a4;
  font-size: 11px;
}

.method-list {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 10px;
  margin: 18px 0 0;
  padding-top: 15px;
  border-top: 1px solid #e8eef7;
}

.method-list div {
  min-width: 0;
}

.method-list dt {
  color: #8090a4;
  font-size: 11px;
}

.method-list dd {
  margin: 4px 0 0;
  color: #2b4568;
  font-size: 13px;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
  overflow-wrap: anywhere;
}

.caveat-list {
  margin: 0;
  padding-left: 18px;
  color: #8996a8;
  font-size: 11px;
  line-height: 1.7;
}

.notice p {
  margin-top: 4px;
}

@media (max-width: 820px) {
  .controls {
    grid-template-columns: 1fr;
  }

  .method-list {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 540px) {
  .trend-head-top {
    flex-direction: column;
    gap: 7px;
  }

  .method-list {
    grid-template-columns: 1fr;
  }
}
</style>
