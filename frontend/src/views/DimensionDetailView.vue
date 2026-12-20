<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'

import FactorScoreCard from '../components/FactorScoreCard.vue'
import PageHeading from '../components/PageHeading.vue'
import ScoreBadge from '../components/ScoreBadge.vue'
import StatePanel from '../components/StatePanel.vue'
import { asApiError, type ApiError } from '../api/client'
import { fetchV3Dimension, fetchV3Highlights, type V3DimensionDetail, type V3Factor, type V3Highlight } from '../api/v3'
import { navigate, useRoute } from '../router'
import { formatDateRange, formatPercentRatio } from '../utils/format'
import { V3_DIMENSION_BY_KEY, dimensionForMetric, exclusionLabel, isV3DimensionKey, statusLabelV3 } from '../v3Constants'

const route = useRoute()
const dimKey = computed(() => {
  const code = route.value.path.split('/')[2] ?? ''
  return isV3DimensionKey(code) ? code : null
})
const meta = computed(() => (dimKey.value ? V3_DIMENSION_BY_KEY[dimKey.value] : null))
const detail = ref<V3DimensionDetail | null>(null)
const highlights = ref<V3Highlight[]>([])
const loading = ref(true)
const error = ref<ApiError | null>(null)
let sequence = 0

const evaluation = computed(() => detail.value?.evaluation ?? null)
const dimension = computed(() => detail.value?.dimension ?? null)
const sortedFactors = computed(() => {
  const items = [...(detail.value?.factors ?? [])]
  return items.sort((a, b) => Number(b.included_in_dimension) - Number(a.included_in_dimension) || Number(b.score ?? -1) - Number(a.score ?? -1))
})
const excludedCount = computed(() => (detail.value?.factors ?? []).filter((f) => !f.included_in_dimension).length)
const dimHighlights = computed(() => highlights.value.filter((item) => dimensionForMetric(item.metric)?.dimension === dimKey.value))

async function load(): Promise<void> {
  if (!dimKey.value) { loading.value = false; detail.value = null; return }
  const requestId = ++sequence
  loading.value = true; error.value = null; detail.value = null
  try {
    const [dim, hi] = await Promise.all([fetchV3Dimension(dimKey.value), fetchV3Highlights('90')])
    if (requestId !== sequence) return
    detail.value = dim; highlights.value = hi.items
  } catch (caught) {
    if (requestId !== sequence) return
    error.value = asApiError(caught)
  } finally { if (requestId === sequence) loading.value = false }
}
function selectFactor(factor: V3Factor): void {
  if (!dimKey.value) return
  if (factor.metric) navigate(`/metric/${factor.metric}`)
  else navigate(`/factor/${dimKey.value}/${factor.factor_key}`)
}
function tooltip(factor: V3Factor): string {
  return factor.included_in_dimension ? `${factor.factor_name}：${factor.score?.toFixed(1)} 分，${factor.rating}` : `${factor.factor_name}：${exclusionLabel(factor.exclusion_reason)}`
}
watch(dimKey, () => void load(), { immediate: true })
onMounted(() => { if (!detail.value && !loading.value) void load() })
</script>

<template>
  <div class="view-stack">
    <PageHeading :eyebrow="`V3.0 · ${dimKey?.toUpperCase() ?? 'DIMENSION'}`" :title="meta?.label ?? '四维评估'" :description="meta?.description ?? ''">
      <template #actions><a class="btn-back" href="#/dashboard">← 当前状态</a></template>
    </PageHeading>

    <StatePanel v-if="!dimKey" kind="empty" title="未知维度" message="V3.0 只有 recovery、exercise、behavior、stress 四个维度。" action-label="返回当前状态" @retry="navigate('/dashboard')" />
    <StatePanel v-else-if="loading" kind="loading" />
    <StatePanel v-else-if="error" kind="error" :error="error" action-label="重新加载" @retry="load" />

    <template v-else-if="detail && dimension && evaluation">
      <section class="dim-hero glass-card">
        <div class="dim-score-block">
          <p class="eyebrow">{{ dimension.label }} · 维度分</p>
          <div class="dim-score-line">
            <strong>{{ dimension.score === null ? '—' : dimension.score.toFixed(1) }}</strong>
            <ScoreBadge :score="dimension.score" :rating="dimension.rating" label="维度分" />
          </div>
          <p class="dim-summary">{{ dimension.summary }}</p>
        </div>
        <dl class="dim-coverage">
          <div><dt>因子权重覆盖</dt><dd>{{ formatPercentRatio(dimension.factor_weight_coverage) }}<small>{{ dimension.valid_factor_count }} 个有效 / {{ dimension.missing_factor_count }} 个缺失（评分因子）</small></dd></div>
          <div><dt>数据覆盖</dt><dd>{{ formatPercentRatio(dimension.data_coverage) }}<small>有效参与因子的覆盖率加权平均</small></dd></div>
          <div><dt>数据截至</dt><dd>{{ formatDateRange(evaluation.period_start, evaluation.period_end) }}<small>算法 {{ evaluation.algorithm_version }} · 规则 {{ evaluation.rule_version }}</small></dd></div>
          <div><dt>状态</dt><dd>{{ statusLabelV3(dimension.status) }}<small>总分 {{ evaluation.overall_score === null ? '数据不足' : evaluation.overall_score.toFixed(1) }} · {{ evaluation.overall_rating ?? '—' }}</small></dd></div>
        </dl>
      </section>

      <div v-if="dimension.dimension_key === 'stress'" class="stress-callout glass-card">
        <div>
          <strong>辅助推断，非直接测量</strong>
          <p>本维度是 HRV、静息心率、睡眠与活动信号的辅助观察组合，复用恢复/行为信号；不是心理测量，不能判定焦虑、抑郁或其他心理疾病。</p>
        </div>
        <label class="subjective-switch"><input type="checkbox" disabled /> <span>主观压力/情绪打卡（默认关闭，V3.0 预留）</span></label>
      </div>

      <section>
        <div class="section-head">
          <div><p class="section-kicker">FACTOR SCORES</p><h2>因子评分与解释</h2><p>点击有指标映射的因子卡进入 KPI 下钻；展示项/复合因子进入因子解释。</p></div>
          <span class="count-note">{{ detail.factors.length }} 个配置因子 · {{ excludedCount }} 个未参与评分</span>
        </div>
        <div class="factor-grid">
          <FactorScoreCard v-for="factor in sortedFactors" :key="factor.factor_key" :factor="factor" :aria-label="tooltip(factor)" @select="selectFactor(factor)" />
        </div>
      </section>

      <div class="detail-bottom-grid">
        <section class="glass-card bottom-card">
          <h2>本维度的主要变化（90 天）</h2>
          <ul v-if="dimHighlights.length" class="plain-list">
            <li v-for="item in dimHighlights" :key="item.metric"><strong>{{ item.metric_label }}</strong> · {{ item.trend_label_cn }}：{{ item.why }}</li>
          </ul>
          <p v-else class="muted">本窗口的 3 个重点变化中没有本维度指标；不代表没有问题，请查看下方因子与覆盖。</p>
        </section>
        <section class="glass-card bottom-card">
          <h2>数据限制</h2>
          <ul v-if="dimension.missing_factors?.length" class="plain-list">
            <li v-for="item in dimension.missing_factors" :key="item.factor_key"><strong>{{ item.name }}</strong>：{{ exclusionLabel(item.exclusion_reason) }}</li>
          </ul>
          <p v-else class="muted">所有评分因子均有效；展示项不参与评分。</p>
          <ul class="caveat-list"><li v-for="caveat in dimension.caveats ?? []" :key="caveat">{{ caveat }}</li></ul>
        </section>
      </div>
    </template>
  </div>
</template>

<style scoped>
.btn-back { border: 1px solid var(--color-border); border-radius: 10px; padding: 8px 13px; font-size: 12px; font-weight: 700; color: var(--color-accent); background: var(--color-surface-solid); }
.dim-hero { display: grid; grid-template-columns: minmax(0, 1.05fr) minmax(0, 1fr); gap: 25px; padding: 24px 27px; }
.eyebrow { color: var(--color-accent); font-size: 11px; font-weight: 800; letter-spacing: .1em; margin: 0 0 7px; }
.dim-score-line { display: flex; align-items: center; gap: 14px; }
.dim-score-line > strong { font-size: 58px; line-height: 1; letter-spacing: -.04em; font-variant-numeric: tabular-nums; }
.dim-summary { margin: 14px 0 0; color: var(--color-text-secondary); font-size: 14px; line-height: 1.7; }
.dim-coverage { display: grid; grid-template-columns: 1fr 1fr; gap: 13px 20px; margin: 0; align-content: center; }
.dim-coverage div { border-left: 2px solid var(--color-border); padding-left: 10px; min-width: 0; }
.dim-coverage dt { color: var(--color-text-secondary); font-size: 11px; margin-bottom: 3px; }
.dim-coverage dd { margin: 0; font-size: 15px; font-weight: 700; }
.dim-coverage small { display: block; color: var(--color-text-secondary); font-weight: 400; font-size: 10px; margin-top: 3px; line-height: 1.5; }
.stress-callout { display: flex; justify-content: space-between; align-items: center; gap: 20px; padding: 15px 18px; border-color: color-mix(in srgb, var(--color-warning) 30%, transparent); background: var(--tone-warn-bg); }
.stress-callout strong { font-size: 13px; color: var(--tone-warn-text); }
.stress-callout p { margin: 4px 0 0; color: var(--tone-warn-text); font-size: 12px; line-height: 1.6; }
.subjective-switch { display: inline-flex; align-items: center; gap: 6px; font-size: 11px; color: var(--tone-warn-text); white-space: nowrap; cursor: not-allowed; }
.factor-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 14px; align-items: stretch; }
.count-note { color: var(--color-text-secondary); font-size: 11px; white-space: nowrap; }
.detail-bottom-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 14px; }
.bottom-card { padding: 18px 20px; }
.bottom-card h2 { font-size: 16px; margin: 0 0 9px; }
.plain-list { margin: 0; padding-left: 18px; display: grid; gap: 7px; font-size: 12px; line-height: 1.65; }
.caveat-list { margin: 10px 0 0; padding-left: 18px; color: var(--color-text-secondary); font-size: 11px; line-height: 1.65; }
.muted { color: var(--color-text-secondary); font-size: 12px; line-height: 1.65; margin: 0; }
@media (max-width: 1060px) { .factor-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
@media (max-width: 760px) { .dim-hero, .detail-bottom-grid { grid-template-columns: 1fr; } .factor-grid { grid-template-columns: 1fr; } .stress-callout { flex-direction: column; align-items: flex-start; } }
</style>
