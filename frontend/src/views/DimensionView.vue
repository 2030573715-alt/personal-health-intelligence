<script setup lang="ts">
import { computed, ref, watch } from 'vue'

import MetricChart from '../components/MetricChart.vue'
import PageHeading from '../components/PageHeading.vue'
import StatePanel from '../components/StatePanel.vue'
import StatusPill from '../components/StatusPill.vue'
import TrendTag from '../components/TrendTag.vue'
import WindowSwitch from '../components/WindowSwitch.vue'
import { asApiError, type ApiError } from '../api/client'
import { fetchDimension, fetchMetrics, fetchSeries, fetchTrend } from '../api/healthData'
import type {
  AssessmentOut,
  DimensionCode,
  DimensionDetail,
  MetricDefinition,
  MetricSeriesResponse,
  TrendWindow,
} from '../api/types'
import {
  DIMENSION_BY_CODE,
  isDimensionCode,
  normalizeWindow,
} from '../constants'
import { buildHash, navigate, useRoute } from '../router'
import {
  formatDateRange,
  formatMetricValue,
  formatNumber,
  formatPercentRatio,
  formatSignedNumber,
} from '../utils/format'
import {
  directionLabel,
  sufficiencyLabel,
  sufficiencyTone,
  trendLabel,
} from '../utils/labels'

const route = useRoute()
const rawDimension = computed(() => route.value.path.split('/')[2] ?? '')
const dimensionCode = computed<DimensionCode | null>(() =>
  isDimensionCode(rawDimension.value) ? rawDimension.value : null,
)
const meta = computed(() => (dimensionCode.value ? DIMENSION_BY_CODE[dimensionCode.value] : null))
const windowKey = computed<TrendWindow>(() => normalizeWindow(route.value.query.window))

const detail = ref<DimensionDetail | null>(null)
const metrics = ref<MetricDefinition[]>([])
const detailLoading = ref(false)
const detailError = ref<ApiError | null>(null)

const selectedMetric = ref('')
const series = ref<MetricSeriesResponse | null>(null)
const trend = ref<AssessmentOut | null>(null)
const chartLoading = ref(false)
const chartError = ref<ApiError | null>(null)

let detailSequence = 0
let chartSequence = 0

const metricsByKey = computed(() => new Map(metrics.value.map((item) => [item.key, item])))
function metricName(key: string): string {
  return metricsByKey.value.get(key)?.label ?? key
}

const selectedMember = computed(
  () => detail.value?.members.find((member) => member.metric === selectedMetric.value) ?? null,
)
const selectedInfo = computed(() => metricsByKey.value.get(selectedMetric.value) ?? null)
const selectedLabel = computed(
  () => selectedInfo.value?.label ?? metricName(selectedMetric.value),
)
const selectedUnit = computed(
  () => selectedInfo.value?.unit ?? selectedMember.value?.evidence_json.unit ?? '',
)

const chartSufficient = computed(
  () =>
    Boolean(series.value?.sufficient) &&
    trend.value?.data_sufficiency === 'sufficient' &&
    trend.value?.trend_label !== 'insufficient_data',
)

const chartPoints = computed(() =>
  (series.value?.points ?? []).map((point) => ({
    date: point.local_date,
    value: point.value,
  })),
)

const chartReasons = computed(() => {
  const reasons = trend.value?.evidence_json.data_sufficiency.reasons
  return Array.isArray(reasons) ? reasons : []
})

const baselineCenter = computed(() => {
  const baseline = trend.value?.evidence_json.baseline
  return baseline?.sufficient ? baseline.center_value : null
})

const dimensionCaveats = computed<string[]>(() => {
  const value = detail.value?.evidence_json.caveats
  return Array.isArray(value) ? value.filter((item): item is string => typeof item === 'string') : []
})
const ruleVersion = computed(() => {
  const value = detail.value?.evidence_json.rule_version
  return typeof value === 'string' ? value : ''
})
const dimensionInsufficient = computed(
  () => Boolean(detail.value) && detail.value?.data_sufficiency !== 'sufficient',
)

function setWindow(value: TrendWindow): void {
  navigate(route.value.path, {
    ...route.value.query,
    window: value,
    metric: selectedMetric.value,
  })
}

function selectMetric(metric: string): void {
  if (selectedMetric.value === metric) return
  selectedMetric.value = metric
  navigate(route.value.path, {
    ...route.value.query,
    window: windowKey.value,
    metric,
  })
}

function chooseSelection(): void {
  if (!detail.value) return
  const keys = detail.value.members.map((member) => member.metric)
  const queryMetric = route.value.query.metric
  const preferredAttention = detail.value.attention_metrics.find((key) => keys.includes(key))
  const next =
    queryMetric && keys.includes(queryMetric)
      ? queryMetric
      : preferredAttention ?? keys[0] ?? ''
  const previous = selectedMetric.value
  selectedMetric.value = next
  if (next && next === previous) {
    void loadChart()
  }
}

async function loadChart(): Promise<void> {
  const metric = selectedMetric.value
  if (!metric) {
    series.value = null
    trend.value = null
    chartLoading.value = false
    return
  }
  const requestId = ++chartSequence
  chartLoading.value = true
  chartError.value = null
  try {
    const [nextSeries, nextTrend] = await Promise.all([
      fetchSeries(metric, windowKey.value),
      fetchTrend(metric, windowKey.value),
    ])
    if (requestId !== chartSequence) return
    series.value = nextSeries
    trend.value = nextTrend
  } catch (error) {
    if (requestId !== chartSequence) return
    chartError.value = asApiError(error)
    series.value = null
    trend.value = null
  } finally {
    if (requestId === chartSequence) chartLoading.value = false
  }
}

async function loadDetail(): Promise<void> {
  const code = dimensionCode.value
  if (!code) return
  const requestId = ++detailSequence
  chartSequence += 1
  detailLoading.value = true
  detailError.value = null
  detail.value = null
  series.value = null
  trend.value = null
  chartError.value = null
  chartLoading.value = false
  try {
    const [nextDetail, metricList] = await Promise.all([
      fetchDimension(code, windowKey.value),
      fetchMetrics(),
    ])
    if (requestId !== detailSequence) return
    detail.value = nextDetail
    metrics.value = metricList.items
    chooseSelection()
  } catch (error) {
    if (requestId !== detailSequence) return
    detailError.value = asApiError(error)
  } finally {
    if (requestId === detailSequence) detailLoading.value = false
  }
}

watch([dimensionCode, windowKey], () => void loadDetail(), { immediate: true })
watch(selectedMetric, () => void loadChart())
</script>

<template>
  <div class="view-stack">
    <PageHeading
      eyebrow="DIMENSION ASSESSMENT"
      :title="detail?.label ?? meta?.label ?? '专项评估'"
      :description="meta?.description ?? '按个人基线与当前/参考周期解读指标。'"
    >
      <template #actions>
        <WindowSwitch :model-value="windowKey" @update:model-value="setWindow" />
      </template>
    </PageHeading>

    <StatePanel v-if="detailLoading" kind="loading" />
    <StatePanel
      v-else-if="detailError"
      kind="error"
      :error="detailError"
      action-label="重新加载"
      @retry="loadDetail"
    />

    <template v-else-if="detail">
      <section class="dimension-hero panel">
        <div class="hero-top">
          <div>
            <p class="section-kicker">本窗口状态</p>
            <div class="hero-title">
              <h2>{{ detail.status_label || detail.status }}</h2>
              <TrendTag :label="detail.trend_label" />
              <StatusPill
                :text="sufficiencyLabel(detail.data_sufficiency)"
                :tone="sufficiencyTone(detail.data_sufficiency)"
              />
            </div>
          </div>
          <span v-if="detail.period_end" class="hero-period">
            数据截至 {{ detail.period_end }}
          </span>
        </div>
        <p class="hero-summary">{{ detail.summary }}</p>
        <div class="meta-line">
          <span>数据期间 {{ formatDateRange(detail.period_start, detail.period_end) }}</span>
          <span v-if="ruleVersion">规则版本 {{ ruleVersion }}</span>
          <span>{{ detail.members.length }} 项指标</span>
        </div>
      </section>

      <div v-if="dimensionInsufficient" class="notice notice-warning">
        <span aria-hidden="true">△</span>
        <div>
          <strong>本维度有数据不足的指标。</strong>
          不绘制维度汇总趋势图，也不把缺失当作 0；下方仅展示每个指标各自的真实证据。
        </div>
      </div>

      <section v-if="detail.attention_metrics.length || detail.insufficient_metrics.length" class="panel">
        <div class="section-head">
          <div>
            <h2>关注信号</h2>
            <p>标签来自后端 trend-v1；这里仅解释统计状态，不是医学判断。</p>
          </div>
        </div>
        <div v-if="detail.attention_metrics.length" class="signal-row">
          <span class="signal-label">值得关注</span>
          <div class="tag-row">
            <StatusPill
              v-for="metric in detail.attention_metrics"
              :key="`attention-${metric}`"
              :text="metricName(metric)"
              tone="warning"
            />
          </div>
        </div>
        <div v-if="detail.insufficient_metrics.length" class="signal-row">
          <span class="signal-label">数据不足</span>
          <div class="tag-row">
            <StatusPill
              v-for="metric in detail.insufficient_metrics"
              :key="`insufficient-${metric}`"
              :text="metricName(metric)"
              tone="muted"
            />
          </div>
        </div>
        <div class="label-counts">
          <span v-for="(count, label) in detail.label_counts" :key="label">
            {{ trendLabel(String(label)) }} {{ count }}
          </span>
        </div>
      </section>

      <section v-if="detail.members.length" class="panel">
        <div class="section-head">
          <div>
            <h2>指标成员</h2>
            <p>选择指标后在下方阅读该指标在当前窗口的趋势证据。</p>
          </div>
        </div>
        <div class="member-grid">
          <button
            v-for="member in detail.members"
            :key="member.metric ?? String(member.id)"
            type="button"
            class="member-card"
            :class="{ active: member.metric === selectedMetric }"
            :aria-pressed="member.metric === selectedMetric"
            @click="selectMetric(member.metric ?? '')"
          >
            <div class="member-head">
              <span class="member-name">{{ metricName(member.metric ?? '') }}</span>
              <TrendTag :label="member.trend_label" />
            </div>
            <div class="member-value">
              {{ formatMetricValue(member.current_period_value, member.evidence_json.unit) }}
              <span>参考 {{ formatMetricValue(member.reference_period_value, member.evidence_json.unit) }}</span>
            </div>
            <div class="member-foot">
              <StatusPill
                :text="sufficiencyLabel(member.data_sufficiency)"
                :tone="sufficiencyTone(member.data_sufficiency)"
              />
              <span>稳健偏离 {{ formatSignedNumber(member.deviation) }}</span>
            </div>
          </button>
        </div>
      </section>
      <StatePanel v-else kind="empty" title="该维度暂无成员指标" message="后端没有返回这个维度的指标。" />

      <section class="panel">
        <div class="section-head">
          <div>
            <h2>指标走势 · {{ selectedLabel }}</h2>
            <p v-if="selectedUnit">{{ directionLabel(selectedInfo?.direction ?? '') }}</p>
          </div>
          <a
            v-if="selectedMetric"
            class="btn btn-small"
            :href="buildHash('/trends', { metric: selectedMetric, window: windowKey })"
          >
            查看长期趋势
          </a>
        </div>

        <StatePanel v-if="chartLoading" kind="loading" />
        <StatePanel v-else-if="chartError" kind="error" :error="chartError" action-label="重试" @retry="loadChart" />

        <template v-else-if="series && trend">
          <div class="chart-meta tag-row">
            <TrendTag :label="trend.trend_label" />
            <span class="chart-coverage">
              有效 {{ series.valid_days }} / {{ series.calendar_days }} 天 ·
              {{ formatPercentRatio(series.coverage_ratio, 1) }} ·
              最低要求 {{ series.minimum_valid_days }} 天
            </span>
          </div>

          <template v-if="chartSufficient">
            <div class="stat-grid chart-stats">
              <div class="stat-card">
                <div class="stat-label">当前周期中位数</div>
                <div class="stat-value">{{ formatMetricValue(trend.current_period_value, selectedUnit, 2) }}</div>
              </div>
              <div class="stat-card">
                <div class="stat-label">前一参考周期中位数</div>
                <div class="stat-value">{{ formatMetricValue(trend.reference_period_value, selectedUnit, 2) }}</div>
              </div>
              <div class="stat-card">
                <div class="stat-label">相对个人基线稳健偏离 z</div>
                <div class="stat-value">{{ formatSignedNumber(trend.deviation) }}</div>
                <div class="stat-note">描述性统计量，不是显著性检验</div>
              </div>
              <div class="stat-card">
                <div class="stat-label">有效天数 / 样本数</div>
                <div class="stat-value">{{ series.valid_days }} 天</div>
                <div class="stat-note">{{ formatNumber(series.sample_count, 0) }} 个样本</div>
              </div>
            </div>
            <MetricChart
              :points="chartPoints"
              :label="selectedLabel"
              :unit="selectedUnit"
              :reference-value="trend.reference_period_value"
              :baseline-center="baselineCenter"
              :height="320"
            />
            <p class="chart-legend">虚线为前一参考周期中位数；点线为个人基线中心。日值来自后端 daily metrics。</p>
          </template>
          <div v-else class="notice notice-warning chart-insufficient">
            <span aria-hidden="true">△</span>
            <div>
              <strong>该指标在当前窗口数据不足，未绘制趋势图，也不展示趋势结论。</strong>
              <p>
                有效 {{ series.valid_days }} / {{ series.calendar_days }} 天，最低要求
                {{ series.minimum_valid_days }} 天。
                <template v-if="chartReasons.length">{{ chartReasons.join('；') }}</template>
              </p>
            </div>
          </div>
        </template>
        <StatePanel v-else kind="empty" title="请选择一个指标" message="选择上方指标查看趋势证据。" />
      </section>

      <p v-if="dimensionCaveats.length" class="caveats">{{ dimensionCaveats.join(' ') }}</p>
    </template>

    <StatePanel v-else kind="empty" title="该维度暂无评估结果" message="请在后端重建趋势评估。" />
  </div>
</template>

<style scoped>
.dimension-hero {
  border-color: #d5e3f7;
  background:
    radial-gradient(circle at 100% 0%, rgba(87, 140, 238, 0.1), transparent 38%),
    #ffffff;
}

.hero-top {
  display: flex;
  justify-content: space-between;
  gap: 18px;
  align-items: flex-start;
}

.hero-title {
  display: flex;
  flex-wrap: wrap;
  gap: 9px;
  align-items: center;
}

.hero-title h2 {
  color: #162b47;
  font-size: clamp(26px, 3.7vw, 35px);
  letter-spacing: -0.025em;
}

.hero-period {
  color: #6d7d95;
  font-size: 12px;
  white-space: nowrap;
}

.hero-summary {
  max-width: 92ch;
  margin: 14px 0 0;
  color: #405775;
  font-size: 15px;
  line-height: 1.7;
}

.meta-line {
  display: flex;
  flex-wrap: wrap;
  gap: 6px 18px;
  margin-top: 16px;
  color: #7d8b9d;
  font-size: 12px;
}

.signal-row {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  align-items: flex-start;
  margin-top: 11px;
}

.signal-label {
  flex: 0 0 68px;
  padding-top: 4px;
  color: #76859a;
  font-size: 12px;
}

.label-counts {
  display: flex;
  flex-wrap: wrap;
  gap: 7px;
  margin-top: 17px;
  padding-top: 13px;
  border-top: 1px solid #e8eef7;
}

.label-counts span {
  padding: 4px 9px;
  border-radius: 999px;
  background: #f1f5fb;
  color: #63748d;
  font-size: 11px;
}

.member-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
  gap: 10px;
}

.member-card {
  display: flex;
  flex-direction: column;
  gap: 11px;
  min-width: 0;
  padding: 13px 14px;
  border: 1px solid #dce6f3;
  border-radius: 13px;
  background: #fbfdff;
  color: inherit;
  text-align: left;
  cursor: pointer;
  transition: border-color 0.15s ease, background 0.15s ease, box-shadow 0.15s ease;
}

.member-card:hover {
  border-color: #a7c1e8;
  background: #f4f9ff;
}

.member-card.active {
  border-color: #3e78dd;
  background: #ffffff;
  box-shadow: 0 0 0 2px rgba(62, 120, 221, 0.13);
}

.member-head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 5px;
}

.member-name {
  color: #2b4262;
  font-size: 13px;
  font-weight: 750;
}

.member-value {
  color: #203d66;
  font-size: 17px;
  font-weight: 750;
  font-variant-numeric: tabular-nums;
}

.member-value span {
  display: block;
  margin-top: 2px;
  color: #7d8b9e;
  font-size: 11px;
  font-weight: 500;
}

.member-foot {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  color: #7a899c;
  font-size: 11px;
}

.chart-meta {
  align-items: center;
  margin-bottom: 14px;
}

.chart-coverage {
  color: #76859a;
  font-size: 12px;
  line-height: 1.5;
}

.chart-stats {
  margin-bottom: 18px;
}

.chart-legend {
  margin-top: 10px;
  color: #7e8ca0;
  font-size: 11px;
  line-height: 1.5;
}

.chart-insufficient {
  margin-top: 4px;
}

.chart-insufficient p {
  margin-top: 4px;
}

.chart-actions {
  margin-top: 12px;
}

.text-link {
  color: #2860ba;
  font-size: 12px;
  font-weight: 700;
}

.text-link:hover {
  text-decoration: underline;
}

.caveat-list {
  margin: 14px 0 0;
  padding-left: 18px;
  color: #8996a8;
  font-size: 11px;
  line-height: 1.7;
}

.caveats {
  color: #8795a8;
  font-size: 11px;
  line-height: 1.6;
}

@media (max-width: 720px) {
  .hero-top {
    flex-direction: column;
    gap: 9px;
  }

  .signal-row {
    flex-direction: column;
    gap: 4px;
  }

  .signal-label {
    flex-basis: auto;
    padding-top: 0;
  }
}
</style>
