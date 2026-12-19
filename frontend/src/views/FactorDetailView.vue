<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'

import PageHeading from '../components/PageHeading.vue'
import ScoreBadge from '../components/ScoreBadge.vue'
import StatePanel from '../components/StatePanel.vue'
import { asApiError, type ApiError } from '../api/client'
import { fetchV3Factor, type V3FactorDetail } from '../api/v3'
import { navigate, useRoute } from '../router'
import { formatMetricValue, formatPercentRatio } from '../utils/format'
import { exclusionLabel, methodLabel, directionText } from '../v3Constants'

const route = useRoute()
const dimensionKey = computed(() => route.value.path.split('/')[2] ?? '')
const factorKey = computed(() => route.value.path.split('/')[3] ?? '')
const detail = ref<V3FactorDetail | null>(null)
const loading = ref(true)
const error = ref<ApiError | null>(null)
let sequence = 0
const factor = computed(() => detail.value?.factor ?? null)
const sourceScores = computed<Record<string, number>>(() => {
  const raw = factor.value?.explanation?.source_scores
  return raw && typeof raw === 'object' ? raw as Record<string, number> : {}
})
const anchorEntries = computed(() => factor.value ? Object.entries(factor.value.anchors).filter(([key]) => key !== 'method' && key !== 'source_factors') : [])

async function load(): Promise<void> {
  const requestId = ++sequence; loading.value = true; error.value = null
  try { detail.value = await fetchV3Factor(dimensionKey.value, factorKey.value) }
  catch (caught) { error.value = asApiError(caught); detail.value = null }
  finally { if (requestId === sequence) loading.value = false }
}
watch([dimensionKey, factorKey], () => void load(), { immediate: true })
onMounted(() => { if (!detail.value && !loading.value) void load() })
</script>

<template>
  <div class="view-stack">
    <PageHeading :eyebrow="`V3.0 · FACTOR · ${dimensionKey}`" :title="factor?.factor_name ?? '因子解释'" :description="factor?.basis ?? ''">
      <template #actions><a class="btn-back" href="#/dashboard">← 当前状态</a></template>
    </PageHeading>
    <StatePanel v-if="loading" kind="loading" />
    <StatePanel v-else-if="error" kind="error" :error="error" action-label="重新加载" @retry="load" />
    <template v-else-if="detail && factor">
      <section class="glass-card factor-hero">
        <div><p class="eyebrow">{{ detail.dimension.label }} · {{ methodLabel(factor.method) }}</p><h2>{{ factor.score === null ? exclusionLabel(factor.exclusion_reason) : factor.rating }}</h2><ScoreBadge v-if="factor.score !== null" :score="factor.score" :rating="factor.rating" :label="factor.factor_name" /><p class="muted">权重 {{ factor.weight }} · {{ directionText(factor.direction) }} · {{ factor.rule_version }}</p></div>
        <dl class="facts"><div><dt>当前值</dt><dd>{{ formatMetricValue(factor.current_value, factor.unit) }}</dd></div><div><dt>个人基线中心</dt><dd>{{ factor.baseline?.center === undefined || factor.baseline?.center === null ? '—' : formatMetricValue(factor.baseline.center, factor.unit) }}</dd></div><div><dt>覆盖</dt><dd>{{ factor.coverage.valid_days ?? 0 }}/{{ factor.coverage.expected_days ?? 0 }} 天（{{ formatPercentRatio(factor.coverage.ratio) }}）</dd></div><div><dt>是否进入维度分</dt><dd>{{ factor.included_in_dimension ? '是' : '否' }}</dd></div></dl>
      </section>
      <section class="glass-card text-card">
        <h2>解释</h2><p>{{ factor.explanation.summary }}</p>
        <p v-if="factor.basis" class="muted">{{ factor.basis }}</p>
        <div v-if="anchorEntries.length" class="anchor-grid"><div v-for="[key, value] in anchorEntries" :key="key"><span>{{ key }}</span><strong>{{ typeof value === 'number' ? formatMetricValue(value, factor.unit) : String(value) }}</strong></div></div>
        <p v-if="factor.anchors.zero !== undefined || factor.anchors.full !== undefined" class="muted">零分锚点 {{ formatMetricValue(Number(factor.anchors.zero), factor.unit) }} · 满分锚点 {{ formatMetricValue(Number(factor.anchors.full), factor.unit) }}</p>
      </section>
      <section class="glass-card text-card">
        <h2>下钻与来源</h2>
        <p v-if="factor.metric"><a class="text-link" href="#/metric" @click.prevent="navigate(`/metric/${factor.metric}`)">查看 {{ factor.factor_name }} 的真实趋势与基线 →</a></p>
        <p v-else class="muted">这是派生/复合因子，没有单独的原始指标时间序列。</p>
        <ul v-if="Object.keys(sourceScores).length" class="plain-list"><li v-for="(score, key) in sourceScores" :key="key"><a class="text-link" href="#/dashboard" @click.prevent="navigate(`/factor/${dimensionKey}/${key}`)">{{ key }}：{{ score }} 分 →</a></li></ul>
        <p v-if="factor.sources?.length" class="muted">组成信号：{{ factor.sources.join(' + ') }}</p>
        <p class="muted">本页只展示后端已存的因子结果，不在浏览器计算分数。</p>
      </section>
    </template>
  </div>
</template>

<style scoped>
.btn-back { border: 1px solid var(--v3-line, #d4e1f0); border-radius: 10px; padding: 8px 13px; font-size: 12px; font-weight: 700; color: var(--v3-blue, #2663d4); background: var(--v3-surface, #fff); }
.factor-hero { display: grid; grid-template-columns: 1fr 1fr; gap: 24px; padding: 22px 25px; }
.eyebrow { color: var(--v3-blue, #2663d4); font-size: 10px; font-weight: 800; letter-spacing: .08em; margin: 0 0 5px; }
.factor-hero h2 { margin: 0 0 10px; font-size: 26px; }
.facts { display: grid; grid-template-columns: 1fr 1fr; gap: 12px 16px; margin: 0; align-content: center; }
.facts div { border-left: 2px solid var(--v3-line, #d6e3f2); padding-left: 10px; min-width: 0; }
.facts dt { color: var(--v3-muted, #61738b); font-size: 10px; margin-bottom: 3px; }
.facts dd { margin: 0; font-size: 13px; line-height: 1.5; }
.text-card { padding: 20px 24px; }
.text-card h2 { margin: 0 0 8px; font-size: 16px; }
.text-card p { margin: 0 0 8px; font-size: 13px; line-height: 1.7; }
.muted { color: var(--v3-muted, #61738b); font-size: 12px; line-height: 1.6; margin: 0 0 8px; }
.text-link { color: var(--v3-blue, #2663d4); font-size: 13px; font-weight: 700; }
.anchor-grid { display: flex; flex-wrap: wrap; gap: 8px; margin: 10px 0; }
.anchor-grid div { border: 1px solid var(--v3-line, #d7e3f2); border-radius: 10px; padding: 6px 9px; display: grid; gap: 2px; font-size: 11px; }
.anchor-grid span { color: var(--v3-muted, #61738b); }
.plain-list { list-style: none; display: flex; flex-wrap: wrap; gap: 10px; padding: 0; margin: 8px 0; }
@media (max-width: 760px) { .factor-hero { grid-template-columns: 1fr; } }
</style>
