<script setup lang="ts">
import { computed, ref, watch } from 'vue'

import PageHeading from '../components/PageHeading.vue'
import StatePanel from '../components/StatePanel.vue'
import StatusPill from '../components/StatusPill.vue'
import TrendTag from '../components/TrendTag.vue'
import WindowSwitch from '../components/WindowSwitch.vue'
import { asApiError, type ApiError } from '../api/client'
import { fetchOverview, fetchMetrics } from '../api/healthData'
import { fetchImports } from '../api/imports'
import type {
  AssessmentOverview,
  ImportBatch,
  ImportBatchList,
  MetricDefinition,
  TrendWindow,
} from '../api/types'
import { dimensionMeta, normalizeWindow } from '../constants'
import { buildHash, navigate, useRoute } from '../router'
import {
  formatDateRange,
  formatDateTime,
  formatMetricValue,
  formatPercentRatio,
  parseBackendDateTime,
} from '../utils/format'
import { statusTone } from '../utils/labels'

const route = useRoute()
const windowKey = computed<TrendWindow>(() => normalizeWindow(route.value.query.window))

const overview = ref<AssessmentOverview | null>(null)
const imports = ref<ImportBatchList | null>(null)
const metrics = ref<MetricDefinition[]>([])
const loading = ref(false)
const error = ref<ApiError | null>(null)
const importsError = ref<ApiError | null>(null)
let sequence = 0

const quality = computed(() => overview.value?.data_quality ?? null)
const totalMetrics = computed(() => quality.value?.total_metrics ?? 0)
const sufficientMetrics = computed(() => quality.value?.sufficient_metrics ?? 0)
const coverageRatio = computed(() =>
  totalMetrics.value > 0 ? sufficientMetrics.value / totalMetrics.value : 0,
)
const coveragePercentLabel = computed(() => formatPercentRatio(coverageRatio.value))
const coverageWidth = computed(() => `${Math.max(0, Math.min(100, coverageRatio.value * 100))}%`)
const insufficientCount = computed(() => quality.value?.insufficient_metrics ?? 0)
const attentionCount = computed(() => quality.value?.attention_metrics ?? 0)

const metricLabels = computed(() => new Map(metrics.value.map((item) => [item.key, item.label])))
function metricLabel(metric: string): string {
  return metricLabels.value.get(metric) ?? metric
}

const latestImport = computed<ImportBatch | null>(() => {
  const items = imports.value?.items ?? []
  return items.reduce<ImportBatch | null>((latest, item) => {
    if (!latest) return item
    const itemTime = parseBackendDateTime(item.finished_at ?? item.started_at)?.getTime() ?? 0
    const latestTime = parseBackendDateTime(latest.finished_at ?? latest.started_at)?.getTime() ?? 0
    return itemTime > latestTime ? item : latest
  }, null)
})

const dimensions = computed(() =>
  (overview.value?.dimensions ?? []).map((item) => ({
    ...item,
    meta: dimensionMeta(item.dimension),
    count: Object.values(item.label_counts).reduce((sum, count) => sum + count, 0),
  })),
)

function setWindow(value: TrendWindow): void {
  navigate('/dashboard', { window: value })
}

async function load(): Promise<void> {
  const requestId = ++sequence
  loading.value = true
  error.value = null
  importsError.value = null
  overview.value = null
  const selectedWindow = windowKey.value
  const [overviewResult, importsResult, metricsResult] = await Promise.allSettled([
    fetchOverview(selectedWindow),
    fetchImports(100, 0),
    fetchMetrics(),
  ])
  if (requestId !== sequence) return

  if (overviewResult.status === 'rejected') {
    error.value = asApiError(overviewResult.reason)
    loading.value = false
    return
  }
  overview.value = overviewResult.value
  if (importsResult.status === 'fulfilled') {
    imports.value = importsResult.value
  } else {
    imports.value = null
    importsError.value = asApiError(importsResult.reason)
  }
  if (metricsResult.status === 'fulfilled') {
    metrics.value = metricsResult.value.items
  } else {
    metrics.value = []
  }
  loading.value = false
}

watch(windowKey, () => void load(), { immediate: true })
</script>

<template>
  <div class="view-stack">
    <PageHeading
      eyebrow="HEALTH OVERVIEW"
      title="健康总览"
      description="用个人基线、当前周期与参考周期的确定性评估，快速了解五个健康维度。图表和结论均来自后端真实分析，不生成健康评分。"
    >
      <template #actions>
        <WindowSwitch :model-value="windowKey" @update:model-value="setWindow" />
      </template>
    </PageHeading>

    <StatePanel v-if="loading" kind="loading" />
    <StatePanel v-else-if="error" kind="error" :error="error" action-label="重新加载" @retry="load" />

    <template v-else-if="overview">
      <section class="overview-card panel">
        <div class="overview-main">
          <p class="section-kicker">当前窗口整体状态</p>
          <div class="overview-title">
            <h2>{{ overview.overall_status_label }}</h2>
            <TrendTag :label="overview.overall_trend_label" />
          </div>
          <p class="overview-summary">{{ overview.summary }}</p>
          <div class="meta-line">
            <span>数据期间 {{ formatDateRange(overview.period_start, overview.period_end) }}</span>
            <span>规则版本 {{ overview.rule_version }}</span>
            <span v-if="latestImport">
              最后导入 {{ formatDateTime(latestImport.finished_at ?? latestImport.started_at) }}
            </span>
            <span v-else>导入时间暂不可用</span>
          </div>
        </div>

        <aside class="quality-box" aria-label="数据质量">
          <div class="quality-head">
            <span>指标覆盖</span>
            <strong>{{ coveragePercentLabel }}</strong>
          </div>
          <div class="coverage-track" aria-hidden="true">
            <span :style="{ width: coverageWidth }" />
          </div>
          <div class="quality-list">
            <div>
              <span>指标总数</span><strong>{{ totalMetrics }}</strong>
            </div>
            <div>
              <span>数据充分</span><strong>{{ sufficientMetrics }}</strong>
            </div>
            <div>
              <span>数据不足</span><strong>{{ insufficientCount }}</strong>
            </div>
            <div>
              <span>值得关注</span><strong>{{ attentionCount }}</strong>
            </div>
          </div>
          <p class="quality-note">
            覆盖为当前窗口数据充分的指标占比；数据不足指标不生成趋势结论。
          </p>
        </aside>
      </section>

      <p v-if="importsError" class="notice notice-warning">
        导入时间暂不可用：{{ importsError.message }}
      </p>

      <div v-if="insufficientCount > 0" class="notice notice-warning">
        <span aria-hidden="true">△</span>
        <div>
          <strong>当前窗口有 {{ insufficientCount }} 项指标数据不足。</strong>
          页面只展示后端评估结果；不要在数据不足的指标上作趋势或健康判断。
        </div>
      </div>

      <section class="panel">
        <div class="section-head">
          <div>
            <h2>重点变化</h2>
            <p>由后端按偏离程度筛出的当前窗口变化，点击查看完整趋势证据。</p>
          </div>
          <a class="btn btn-small" :href="buildHash('/trends', { window: windowKey })">查看长期趋势</a>
        </div>

        <div v-if="overview.top_changes.length" class="change-list">
          <a
            v-for="change in overview.top_changes"
            :key="change.metric"
            class="change-item"
            :href="buildHash('/trends', { metric: change.metric, window: windowKey })"
          >
            <div class="change-main">
              <span class="change-metric">{{ metricLabel(change.metric) }}</span>
              <span class="change-value">
                {{ formatMetricValue(change.current_period_value, change.unit) }}
                <small>参考 {{ formatMetricValue(change.reference_period_value, change.unit) }}</small>
              </span>
            </div>
            <div class="change-meta">
              <TrendTag :label="change.label" />
              <span class="change-deviation">稳健偏离 {{ change.deviation === null ? '—' : change.deviation.toFixed(2) }}</span>
            </div>
          </a>
        </div>
        <StatePanel
          v-else
          kind="empty"
          title="本窗口没有突出的变化"
          message="后端没有筛出值得优先查看的重点变化；这不等于健康状况正常。"
        />
      </section>

      <section>
        <div class="section-head">
          <div>
            <h2>五维评估</h2>
            <p>每个维度都保留数据充分性与后端摘要；点击进入专项评估。</p>
          </div>
        </div>
        <div v-if="dimensions.length" class="dimension-grid">
          <a
            v-for="dimension in dimensions"
            :key="dimension.dimension"
            class="dimension-card"
            :href="buildHash(`/assessment/${dimension.dimension}`, { window: windowKey })"
          >
            <div class="dimension-top">
              <span class="dimension-glyph" aria-hidden="true">{{ dimension.meta?.glyph ?? '·' }}</span>
              <div>
                <h3>{{ dimension.label }}</h3>
                <p>{{ dimension.meta?.description }}</p>
              </div>
            </div>
            <div class="tag-row">
              <TrendTag :label="dimension.trend_label" />
              <StatusPill :text="dimension.status_label" :tone="statusTone(dimension.status)" />
            </div>
            <p class="dimension-summary">{{ dimension.summary }}</p>
            <div class="dimension-foot">
              <span>{{ dimension.count }} 项指标</span>
              <span v-if="dimension.insufficient_metrics.length">
                数据不足 {{ dimension.insufficient_metrics.length }} 项
              </span>
              <span class="dimension-arrow" aria-hidden="true">→</span>
            </div>
          </a>
        </div>
        <StatePanel v-else kind="empty" title="尚无五维评估结果" message="请先在后端重建趋势评估。" />
      </section>

      <p v-if="overview.caveats.length" class="caveats">
        {{ overview.caveats.join(' ') }}
      </p>
    </template>

    <StatePanel v-else kind="empty" title="尚未生成健康评估" message="当前没有可显示的趋势评估结果。" />
  </div>
</template>

<style scoped>
.overview-card {
  display: grid;
  grid-template-columns: minmax(0, 1.56fr) minmax(230px, 0.9fr);
  gap: 22px;
  align-items: stretch;
  border-color: #cfe0f7;
  background:
    radial-gradient(circle at 100% 0%, rgba(80, 138, 242, 0.12), transparent 40%),
    #ffffff;
}

.overview-title {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
}

.overview-title h2 {
  color: #152b49;
  font-size: clamp(28px, 4vw, 40px);
  letter-spacing: -0.03em;
}

.overview-summary {
  margin: 15px 0 0;
  color: #3e5676;
  font-size: 15px;
  line-height: 1.75;
}

.meta-line {
  display: flex;
  flex-wrap: wrap;
  gap: 8px 18px;
  margin-top: 18px;
  color: #74839a;
  font-size: 12px;
  line-height: 1.5;
}

.quality-box {
  padding: 17px 18px;
  border: 1px solid #dce8f8;
  border-radius: 15px;
  background: rgba(247, 251, 255, 0.9);
}

.quality-head {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  color: #5c6e88;
  font-size: 12px;
}

.quality-head strong {
  color: #2154ab;
  font-size: 21px;
  font-variant-numeric: tabular-nums;
}

.coverage-track {
  height: 8px;
  margin: 11px 0 15px;
  overflow: hidden;
  border-radius: 99px;
  background: #dbe7f6;
}

.coverage-track span {
  display: block;
  height: 100%;
  border-radius: inherit;
  background: linear-gradient(90deg, #2b69d7, #58a1ef);
}

.quality-list {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 8px 12px;
}

.quality-list div {
  display: flex;
  justify-content: space-between;
  gap: 8px;
  color: #657995;
  font-size: 12px;
}

.quality-list strong {
  color: #1d3f72;
  font-variant-numeric: tabular-nums;
}

.quality-note {
  margin-top: 15px;
  color: #72839a;
  font-size: 11px;
  line-height: 1.55;
}

.change-list {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
  gap: 10px;
}

.change-item {
  display: flex;
  flex-direction: column;
  gap: 10px;
  padding: 14px;
  border: 1px solid #dfe8f4;
  border-radius: 13px;
  background: #fbfdff;
  transition: border-color 0.15s ease, transform 0.15s ease, background 0.15s ease;
}

.change-item:hover,
.dimension-card:hover {
  border-color: #9dbbe9;
  background: #f6faff;
  transform: translateY(-1px);
}

.change-main {
  display: grid;
  gap: 4px;
}

.change-metric {
  color: #4a607e;
  font-size: 12px;
}

.change-value {
  color: #163357;
  font-size: 17px;
  font-weight: 750;
  line-height: 1.35;
  font-variant-numeric: tabular-nums;
}

.change-value small {
  display: block;
  margin-top: 2px;
  color: #7a889c;
  font-size: 11px;
  font-weight: 500;
}

.change-meta {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}

.change-deviation {
  color: #7b899d;
  font-size: 11px;
  font-variant-numeric: tabular-nums;
}

.dimension-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
  gap: 12px;
}

.dimension-card {
  display: flex;
  flex-direction: column;
  gap: 11px;
  min-width: 0;
  padding: 17px;
  border: 1px solid #dfe8f4;
  border-radius: 16px;
  background: #ffffff;
  box-shadow: var(--phi-shadow);
  transition: border-color 0.15s ease, transform 0.15s ease, background 0.15s ease;
}

.dimension-top {
  display: flex;
  align-items: flex-start;
  gap: 11px;
}

.dimension-glyph {
  display: grid;
  place-items: center;
  width: 35px;
  height: 35px;
  flex: 0 0 auto;
  border-radius: 11px;
  color: #1e55b0;
  background: #e9f1ff;
  font-size: 14px;
  font-weight: 800;
}

.dimension-top h3 {
  margin: 0;
  color: #172e4d;
  font-size: 15px;
}

.dimension-top p {
  margin: 3px 0 0;
  color: #7a899d;
  font-size: 11px;
  line-height: 1.45;
}

.dimension-summary {
  flex: 1;
  display: -webkit-box;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 4;
  overflow: hidden;
  color: #50657f;
  font-size: 12px;
  line-height: 1.6;
}

.dimension-foot {
  display: flex;
  align-items: center;
  gap: 12px;
  padding-top: 10px;
  border-top: 1px solid #ebf0f7;
  color: #73839a;
  font-size: 11px;
}

.dimension-arrow {
  margin-left: auto;
  color: #4d7bd4;
  font-size: 17px;
}

.caveats {
  padding: 0 2px;
  color: #8694a8;
  font-size: 11px;
  line-height: 1.6;
}

@media (max-width: 920px) {
  .overview-card {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 560px) {
  .meta-line {
    flex-direction: column;
    gap: 4px;
  }

  .quality-list {
    grid-template-columns: 1fr 1fr;
  }
}
</style>
