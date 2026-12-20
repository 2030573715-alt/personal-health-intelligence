<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'

import { asApiError, type ApiError } from '../api/client'
import { fetchAiStatus } from '../api/ai'
import { fetchV3Coverage, fetchV3Devices, type V3Coverage, type V3Devices } from '../api/v3'
import type { AiStatus } from '../api/types'
import { formatDate, formatDateTime, formatPercentRatio } from '../utils/format'

const coverage = ref<V3Coverage | null>(null)
const devices = ref<V3Devices | null>(null)
const ai = ref<AiStatus | null>(null)
const loading = ref(true)
const error = ref<ApiError | null>(null)
const sparseItems = computed(() => (coverage.value?.items ?? []).filter((item) => item.sparse || !item.sufficient))
const comparableItems = computed(() => (devices.value?.comparability ?? []).filter((item) => item.status !== 'comparable'))
const topSources = computed(() => (devices.value?.sources ?? []).filter((item) => item.kind !== 'other').slice(0, 8))
const completeCount = computed(() => (coverage.value?.items ?? []).filter((item) => item.sufficient).length)

async function load(): Promise<void> {
  loading.value = true; error.value = null
  try {
    const [cov, dev, aiStatus] = await Promise.all([fetchV3Coverage(), fetchV3Devices(), fetchAiStatus()])
    coverage.value = cov; devices.value = dev; ai.value = aiStatus
  } catch (caught) { error.value = asApiError(caught) }
  finally { loading.value = false }
}
onMounted(load)
</script>

<template>
  <section class="v3-record glass-card">
    <div class="section-head"><div><p class="section-kicker">V3.0 SCORE & DATA VALIDITY</p><h2>四维评分版本与数据质量</h2></div></div>
    <p v-if="loading" class="muted">正在读取 V3.0 覆盖与设备信息…</p>
    <p v-else-if="error" class="muted">V3.0 信息暂不可用：{{ error.message }}</p>
    <template v-else-if="coverage && devices">
      <dl class="record-grid">
        <div><dt>算法 / 规则版本</dt><dd>{{ coverage.algorithm_version }} / {{ coverage.rule_version }}</dd></div>
        <div><dt>数据截至</dt><dd>{{ coverage.as_of }} · 最近 {{ coverage.window_days }} 天窗口</dd></div>
        <div><dt>数据充分指标</dt><dd>{{ completeCount }} / {{ coverage.items.length }} 个（最近窗口）</dd></div>
        <div><dt>AI 配置</dt><dd>{{ ai?.enabled ? (ai.configured ? `已启用 · ${ai.model_id}` : '已启用但未配置模型') : '未启用（默认关闭）' }}<small>{{ ai?.privacy_notice }}</small></dd></div>
      </dl>
      <div class="table-wrap">
        <table class="record-table"><thead><tr><th>稀疏 / 不足指标</th><th>近期有效天</th><th>总有效天</th><th>近期覆盖</th><th>最低要求</th><th>说明</th></tr></thead><tbody>
          <tr v-for="item in sparseItems" :key="item.metric"><td>{{ item.label }}</td><td>{{ item.recent_valid_days }} / {{ item.recent_window_days }}</td><td>{{ item.total_valid_days }}</td><td>{{ formatPercentRatio(item.recent_coverage_ratio) }}</td><td>{{ item.minimum_valid_days }}</td><td>{{ item.sufficient ? '稀疏但达到最低要求' : '数据不足，不评分/不作趋势结论' }}</td></tr>
        </tbody></table>
      </div>
      <div class="record-columns">
        <div><h3>设备来源（主要）</h3><ul><li v-for="item in topSources" :key="`${item.source_name}-${item.hardware}`"><strong>{{ item.source_name }}</strong> · {{ item.hardware || '无硬件标识' }} · {{ item.record_count }} 条 · {{ formatDate(item.first_date) }} – {{ formatDate(item.last_date) }}</li></ul></div>
        <div><h3>设备变化与可比性</h3><ul><li v-for="t in devices.watch_transitions" :key="t.to"><strong>{{ t.from }} → {{ t.to }}</strong>：{{ t.to_first_date }} 起；共存窗口 {{ t.overlap_start || '—' }} ~ {{ t.overlap_end || '—' }}。{{ t.note }}</li><li v-for="item in comparableItems" :key="item.metric"><strong>{{ item.metric }}</strong>（{{ item.status }}）：{{ item.note }}</li></ul><p class="muted">{{ devices.watch_device_handover_note }}</p></div>
      </div>
      <p class="muted small">最近导入 {{ formatDateTime(coverage.as_of) }} 数据；健康档案保留 V2.0 的导入记录、数据质量与隐私说明。</p>
    </template>
  </section>
</template>

<style scoped>
.v3-record { margin-top: 4px; padding: 20px 23px; }
.record-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; margin: 0 0 14px; }
.record-grid div { border-left: 2px solid var(--color-border); padding-left: 10px; min-width: 0; }
.record-grid dt { color: var(--color-text-secondary); font-size: 10px; margin-bottom: 3px; }
.record-grid dd { margin: 0; font-size: 12px; line-height: 1.55; overflow-wrap: anywhere; }
.record-grid small { display: block; color: var(--color-text-secondary); font-size: 10px; margin-top: 4px; }
.table-wrap { overflow-x: auto; }
.record-table { width: 100%; min-width: 700px; border-collapse: collapse; font-size: 11px; }
.record-table th, .record-table td { text-align: left; padding: 7px 8px; border-bottom: 1px solid var(--color-border); }
.record-table th { color: var(--color-text-secondary); font-size: 10px; font-weight: 600; }
.record-columns { display: grid; grid-template-columns: 1fr 1fr; gap: 20px; margin-top: 14px; }
.record-columns h3 { font-size: 13px; margin: 0 0 7px; }
.record-columns ul { margin: 0; padding-left: 17px; color: var(--color-text-secondary); font-size: 11px; line-height: 1.65; display: grid; gap: 4px; }
.muted { color: var(--color-text-secondary); font-size: 12px; margin: 0; line-height: 1.6; }
.small { font-size: 10px; margin-top: 8px; }
@media (max-width: 950px) { .record-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); } .record-columns { grid-template-columns: 1fr; } }
@media (max-width: 600px) { .record-grid { grid-template-columns: 1fr; } }
</style>
