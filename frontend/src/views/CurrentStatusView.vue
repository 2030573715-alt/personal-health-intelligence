<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'

import HealthFlower from '../components/HealthFlower.vue'
import PageHeading from '../components/PageHeading.vue'
import ScoreBadge from '../components/ScoreBadge.vue'
import StatePanel from '../components/StatePanel.vue'
import { asApiError, type ApiError } from '../api/client'
import { fetchV3CurrentStatus, type V3CurrentStatus, type V3Highlight } from '../api/v3'
import { formatDateRange, formatDateTime, formatMetricValue, formatPercentRatio } from '../utils/format'
import { navigate } from '../router'

const status = ref<V3CurrentStatus | null>(null)
const loading = ref(true)
const error = ref<ApiError | null>(null)

const evaluation = computed(() => status.value?.evaluation ?? null)
const validLabel = computed(() => {
  if (!evaluation.value) return ''
  const count = evaluation.value.valid_dimension_count
  return count === 4 ? '4/4 个维度有效' : `${count}/4 个维度有效（部分维度数据不足，未按 0 分计）`
})
const coverage = computed(() => evaluation.value?.data_coverage ?? null)

async function load(): Promise<void> {
  loading.value = true; error.value = null
  try { status.value = await fetchV3CurrentStatus() }
  catch (caught) { error.value = asApiError(caught); status.value = null }
  finally { loading.value = false }
}
function goDimension(key: string): void { navigate(`/assessment/${key}`) }
function trendClass(item: V3Highlight): string {
  return item.trend_label === 'declining' ? 'warn' : item.trend_label === 'out_of_baseline' ? 'danger' : 'soft'
}
onMounted(load)
</script>

<template>
  <div class="view-stack v3-current">
    <PageHeading eyebrow="V3.0 · CURRENT STATUS" title="当前状态" description="先看结论，再看证据。分数由后端确定性规则计算；数据不足时会明确说明，不伪造完整评估。" />

    <StatePanel v-if="loading" kind="loading" />
    <StatePanel v-else-if="error" kind="error" :error="error" action-label="重新加载" @retry="load" />

    <template v-else-if="status && evaluation">
      <section class="status-hero glass-card">
        <div class="hero-copy">
          <p class="eyebrow">当前整体状态 · 评估日 {{ evaluation.evaluation_date }}</p>
          <h2>{{ status.headline }}</h2>
          <div class="hero-score-row">
            <ScoreBadge :score="evaluation.overall_score" :rating="evaluation.overall_rating" label="总分" large />
            <span class="hero-fact">{{ validLabel }}</span>
            <span class="hero-fact">数据截至 <strong>{{ evaluation.evaluation_date }}</strong></span>
            <span class="hero-fact">数据覆盖 {{ formatPercentRatio(coverage) }}</span>
          </div>
          <p class="hero-note">评分用于个人长期观察与信息组织，<strong>不是临床量表、医学诊断或疾病预测</strong>。“明显异常”只是系统内部档位。</p>
        </div>
        <HealthFlower
          :dimensions="status.dimensions"
          :overall-score="evaluation.overall_score"
          :overall-rating="evaluation.overall_rating"
          :overall-status="evaluation.overall_status"
          @select="goDimension"
        />
      </section>

      <section class="panel-section">
        <div class="section-head">
          <div>
            <p class="section-kicker">WHAT CHANGED · 90 天视角</p>
            <h2>最值得关注的变化</h2>
            <p>来自后端确定性趋势规则；每条都带当前值、对照值、覆盖与关注原因。</p>
          </div>
        </div>
        <div v-if="status.top_changes.length" class="change-grid">
          <article v-for="item in status.top_changes" :key="item.metric" class="change-card glass-card">
            <div class="change-head">
              <h3>{{ item.metric_label }}</h3>
              <span class="change-tag" :class="trendClass(item)">{{ item.trend_label_cn }}</span>
            </div>
            <div class="change-values">
              <strong>{{ formatMetricValue(item.current_value, item.unit ?? undefined) }}</strong>
              <span>上一周期 {{ formatMetricValue(item.reference_value, item.unit ?? undefined) }}</span>
            </div>
            <div class="change-meta">
              <span v-if="item.difference !== null">变化 {{ item.difference > 0 ? '+' : '' }}{{ item.difference.toFixed(2) }}<template v-if="item.difference_percent !== null">（{{ item.difference_percent > 0 ? '+' : '' }}{{ item.difference_percent.toFixed(1) }}%）</template></span>
              <span>有效 {{ item.coverage.valid_days }}/{{ item.coverage.calendar_days }} 天（{{ formatPercentRatio(item.coverage.ratio) }}）</span>
              <span v-if="item.consecutive_days > 0">连续 {{ item.consecutive_days }} 天同侧</span>
            </div>
            <p class="change-why">{{ item.why }}</p>
            <a class="text-link" :href="`#/metric/${item.metric}`" @click.prevent="navigate(`/metric/${item.metric}`)">查看指标趋势 →</a>
          </article>
        </div>
        <StatePanel v-else kind="empty" title="此时没有阈值内的重点变化" message="没有达标的重点变化不等于健康状况正常；请查看四维分数与数据限制。" />
      </section>

      <section class="data-notice glass-card">
        <div class="section-head">
          <div><p class="section-kicker">DATA & METHOD</p><h2>数据说明</h2></div>
          <a class="text-link" href="#/profile">健康档案 →</a>
        </div>
        <dl class="notice-grid">
          <div><dt>数据期间</dt><dd>{{ formatDateRange(status.data_notice.data_start, status.data_notice.data_through) }}</dd></div>
          <div><dt>最新导入</dt><dd>{{ formatDateTime(status.data_notice.latest_import_at) }}<small v-if="status.data_notice.latest_import_file"> · {{ status.data_notice.latest_import_file }}</small></dd></div>
          <div><dt>数据源与设备</dt><dd>{{ status.data_notice.device_summary }}</dd></div>
          <div><dt>算法 / 规则版本</dt><dd>{{ status.data_notice.algorithm_version }} / {{ status.data_notice.rule_version }}</dd></div>
        </dl>
        <div class="notice-bottom">
          <p>{{ status.data_notice.grading_note }}</p>
          <p v-for="caveat in status.data_notice.caveats" :key="caveat">{{ caveat }}</p>
          <p v-if="status.data_notice.missing_dimensions.length" class="warning-copy">缺失维度：{{ status.data_notice.missing_dimensions.join('、') }}。缺失维度未按 0 分计入。</p>
        </div>
      </section>
    </template>
  </div>
</template>

<style scoped>
.v3-current { gap: 24px; }
.status-hero { display: grid; grid-template-columns: minmax(0, 1.1fr) minmax(280px, .9fr); align-items: center; gap: 26px; padding: 26px 30px; }
.hero-copy { min-width: 0; }
.eyebrow { color: var(--v3-blue, #2663d4); font-size: 11px; font-weight: 800; letter-spacing: .12em; margin: 0 0 8px; }
.status-hero h2 { font-size: clamp(23px, 2.5vw, 34px); line-height: 1.35; margin: 0 0 18px; letter-spacing: -.02em; }
.hero-score-row { display: flex; flex-wrap: wrap; gap: 10px 16px; align-items: center; margin-bottom: 16px; }
.hero-fact { color: var(--v3-muted, #61738b); font-size: 13px; }
.hero-note { max-width: 68ch; margin: 0; color: var(--v3-muted, #61738b); font-size: 12px; line-height: 1.7; }
.panel-section { min-width: 0; }
.change-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 14px; }
.change-card { display: flex; flex-direction: column; gap: 10px; min-width: 0; padding: 18px 19px; }
.change-head { display: flex; justify-content: space-between; align-items: flex-start; gap: 8px; }
.change-head h3 { margin: 0; font-size: 16px; }
.change-tag { border-radius: 99px; padding: 4px 9px; font-size: 11px; font-weight: 800; white-space: nowrap; }
.change-tag.warn { background: #fff3d6; color: #8a5900; }
.change-tag.danger { background: #ffe4e6; color: #a12d35; }
.change-tag.soft { background: #e8f0ff; color: #214d9c; }
.change-values { display: flex; flex-direction: column; gap: 4px; }
.change-values strong { font-size: 24px; font-variant-numeric: tabular-nums; }
.change-values span, .change-meta { color: var(--v3-muted, #61738b); font-size: 12px; }
.change-meta { display: flex; flex-wrap: wrap; gap: 4px 10px; line-height: 1.5; }
.change-why { margin: 0; font-size: 12px; line-height: 1.65; color: var(--v3-ink, #1b2c42); flex: 1; }
.text-link { color: var(--v3-blue, #2663d4); font-size: 12px; font-weight: 700; }
.data-notice { padding: 22px 26px; }
.notice-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 14px; margin: 0; }
.notice-grid div { border-left: 2px solid var(--v3-line, #d6e3f2); padding-left: 11px; min-width: 0; }
.notice-grid dt { color: var(--v3-muted, #61738b); font-size: 11px; margin-bottom: 4px; }
.notice-grid dd { margin: 0; font-size: 12px; line-height: 1.55; overflow-wrap: anywhere; }
.notice-grid small { color: var(--v3-muted, #61738b); }
.notice-bottom { margin-top: 16px; padding-top: 12px; border-top: 1px solid var(--v3-line, #dbe6f2); color: var(--v3-muted, #61738b); font-size: 11px; line-height: 1.65; }
.notice-bottom p { margin: 0 0 4px; }
.warning-copy { color: var(--v3-warning, #8a5a00); }
@media (max-width: 980px) { .status-hero { grid-template-columns: 1fr; } .change-grid { grid-template-columns: 1fr; } .notice-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
@media (max-width: 640px) { .status-hero { padding: 20px 18px; } .data-notice { padding: 18px; } .notice-grid { grid-template-columns: 1fr; } }
</style>
