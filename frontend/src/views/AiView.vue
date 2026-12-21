<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'

import InsightDetail from '../components/InsightDetail.vue'
import PageHeading from '../components/PageHeading.vue'
import StatePanel from '../components/StatePanel.vue'
import StatusPill from '../components/StatusPill.vue'
import WindowSwitch from '../components/WindowSwitch.vue'
import { asApiError, type ApiError } from '../api/client'
import {
  askAi,
  fetchAiStatus,
  fetchInsight,
  fetchInsights,
  generateInsight,
} from '../api/ai'
import { fetchMetrics } from '../api/healthData'
import type {
  AiChatResponse,
  AiStatus,
  HealthInsightDetail,
  HealthInsightSummary,
  MetricDefinition,
  TrendWindow,
} from '../api/types'
import { formatDateRange, formatDateTime, unitLabel } from '../utils/format'
import { insightStatusLabel, insightTypeLabel } from '../utils/labels'

const status = ref<AiStatus | null>(null)
const metrics = ref<MetricDefinition[]>([])
const insights = ref<HealthInsightSummary[]>([])
const totalInsights = ref(0)
const initialLoading = ref(true)
const initialError = ref<ApiError | null>(null)
const listError = ref<ApiError | null>(null)

const selectedInsight = ref<HealthInsightDetail | null>(null)
const selectedId = ref<number | null>(null)
const detailLoading = ref(false)
const detailError = ref<ApiError | null>(null)

const generating = ref(false)
const generatingKind = ref('')
const generateError = ref<ApiError | null>(null)
const generateMessage = ref('')
const selectedMetric = ref('heart_rate')
const selectedWindow = ref<TrendWindow>('30')

const question = ref('')
const asking = ref(false)
const chatError = ref<ApiError | null>(null)
const chatResult = ref<AiChatResponse | null>(null)

let detailSequence = 0

const available = computed(() => Boolean(status.value?.enabled && status.value?.configured))
const metricLabels = computed(() => new Map(metrics.value.map((item) => [item.key, item.label])))
function metricName(key: string): string {
  return metricLabels.value.get(key) ?? key
}

/* A history entry is a way back to an insight, not a second copy of it: what
   it was about and which days it covered. The answer itself is in the detail
   beside it, so nothing of it is repeated here. */
function historyTitle(item: HealthInsightSummary): string {
  const type = insightTypeLabel(item.insight_type)
  return item.metric ? `${type} · ${metricName(item.metric)}` : type
}

const statusText = computed(() => {
  if (!status.value) return '未知'
  if (status.value.enabled && status.value.configured) return 'AI 可用'
  if (status.value.enabled) return '模型尚未配置'
  return 'AI 未启用'
})

const questionLength = computed(() => question.value.length)

const generateAuditId = computed(() => auditIdOf(generateError.value))
const chatAuditId = computed(() => auditIdOf(chatError.value))

function asNumber(value: unknown): number | null {
  return typeof value === 'number' && Number.isFinite(value) ? value : null
}

function auditIdOf(error: ApiError | null): number | null {
  const value = error?.details?.audit_insight_id
  return asNumber(value)
}

function detailText(error: ApiError | null, key: string): string {
  const value = error?.details?.[key]
  return typeof value === 'string' ? value : ''
}

async function refreshInsights(): Promise<void> {
  try {
    const response = await fetchInsights(20, 0)
    insights.value = response.items
    totalInsights.value = response.total
    listError.value = null
  } catch (error) {
    listError.value = asApiError(error)
  }
}

async function selectInsight(id: number): Promise<void> {
  const requestId = ++detailSequence
  selectedId.value = id
  detailLoading.value = true
  detailError.value = null
  selectedInsight.value = null
  try {
    const detail = await fetchInsight(id)
    if (requestId !== detailSequence) return
    selectedInsight.value = detail
  } catch (error) {
    if (requestId !== detailSequence) return
    detailError.value = asApiError(error)
  } finally {
    if (requestId === detailSequence) detailLoading.value = false
  }
}

async function loadInitial(): Promise<void> {
  initialLoading.value = true
  initialError.value = null
  try {
    const [nextStatus, metricResponse, history] = await Promise.all([
      fetchAiStatus(),
      fetchMetrics(),
      fetchInsights(20, 0),
    ])
    status.value = nextStatus
    metrics.value = metricResponse.items
    insights.value = history.items
    totalInsights.value = history.total
    if (!metrics.value.some((item) => item.key === selectedMetric.value)) {
      selectedMetric.value = metrics.value.find((item) => item.key === 'heart_rate')?.key
        ?? metrics.value.find((item) => item.is_core)?.key
        ?? metrics.value[0]?.key
        ?? ''
    }
    const first = history.items.find((item) => item.status === 'success') ?? history.items[0]
    if (first) void selectInsight(first.id)
  } catch (error) {
    initialError.value = asApiError(error)
  } finally {
    initialLoading.value = false
  }
}

async function handleGeneration(payload: Parameters<typeof generateInsight>[0], label: string): Promise<void> {
  if (!available.value || generating.value) return
  generating.value = true
  generatingKind.value = label
  generateError.value = null
  generateMessage.value = ''
  try {
    const detail = await generateInsight(payload)
    selectedId.value = detail.id
    selectedInsight.value = detail
    detailError.value = null
    detailLoading.value = false
    generateMessage.value = `${label}已生成，详情见下方。`
    await refreshInsights()
  } catch (error) {
    generateError.value = asApiError(error)
    const auditId = auditIdOf(generateError.value)
    if (auditId !== null) void selectInsight(auditId)
    await refreshInsights()
  } finally {
    generating.value = false
    generatingKind.value = ''
  }
}

function generateWeekly(): Promise<void> {
  return handleGeneration({ kind: 'weekly_summary' }, 'AI 周报')
}

function generateMetric(): Promise<void> {
  if (!selectedMetric.value) return Promise.resolve()
  return handleGeneration(
    { kind: 'metric_trend', metric: selectedMetric.value, window: selectedWindow.value },
    '指标趋势解读',
  )
}

async function submitQuestion(): Promise<void> {
  const text = question.value.trim()
  if (!text || asking.value || !available.value) return
  asking.value = true
  chatError.value = null
  chatResult.value = null
  try {
    const result = await askAi(text)
    chatResult.value = result
    question.value = ''
    await refreshInsights()
    await selectInsight(result.insight_id)
  } catch (error) {
    chatError.value = asApiError(error)
    const auditId = auditIdOf(chatError.value)
    if (auditId !== null) void selectInsight(auditId)
    await refreshInsights()
  } finally {
    asking.value = false
  }
}

function retrySelected(): void {
  if (selectedId.value !== null) void selectInsight(selectedId.value)
}

onMounted(() => {
  void loadInitial()
})
</script>

<template>
  <div class="view-stack">
    <PageHeading
      title="AI 洞察与对话"
      description="AI 只解释后端的评分与趋势证据，不计算、修改或编造分数。你主动点击之后才会调用模型；没有证据时它会明说数据不足。"
    >
      <template #actions>
        <StatusPill
          v-if="status"
          :text="statusText"
          :tone="available ? 'positive' : status?.enabled ? 'warning' : 'muted'"
        />
      </template>
    </PageHeading>

    <p class="notice notice-warning">评分由后端确定性规则计算，AI 不参与算分。可先在 <a href="#/dashboard">当前状态</a> 查看四维结果与数据覆盖；AI 回答只作证据解释，不是诊断。</p>

    <StatePanel v-if="initialLoading" kind="loading" title="正在读取 AI 状态与洞察历史" />
    <StatePanel
      v-else-if="initialError"
      kind="error"
      :error="initialError"
      action-label="重新加载"
      @retry="loadInitial"
    />

    <template v-else-if="status">
      <section class="panel status-panel">
        <!-- the state itself is the pill beside the page title; this panel
             only says what is sent and when, so it does not repeat it -->
        <p class="privacy-note">{{ status.privacy_notice }}</p>
        <p v-if="available" class="status-help">
          {{ status.fallback_message }} 页面加载不会自动调用模型；只有点击生成或发送按钮才可能发送结构化健康摘要。
        </p>
        <p v-else class="notice notice-warning status-fallback">{{ status.fallback_message }}</p>
      </section>

      <section class="panel generate-panel">
        <div class="section-head">
          <div>
            <h2>生成洞察</h2>
            <p>周报与指标解读会由后端注入必要结构化证据，只发送当前指标/窗口所需内容。</p>
          </div>
        </div>

        <div class="generator-grid">
          <div class="generator-card">
            <h3>7 天健康周报</h3>
            <p>读取 V3.0 四维评分（总分/各维/覆盖/缺失维度），结合趋势证据；数据不足必须明确说明。每周需用户主动点击，不会自动生成。</p>
            <button
              type="button"
              class="btn btn-primary"
              :disabled="!available || generating"
              @click="generateWeekly"
            >
              {{ generating && generatingKind === 'AI 周报' ? '正在生成周报…' : '生成周报' }}
            </button>
          </div>

          <div class="generator-card">
            <h3>指标趋势解读</h3>
            <p>选择一个指标和窗口，读取当前/参考周期与基线偏离；不把相关性说成因果。</p>
            <div class="generator-controls">
              <label for="ai-metric">指标</label>
              <select id="ai-metric" v-model="selectedMetric" class="select-control" :disabled="generating">
                <option v-for="item in metrics" :key="item.key" :value="item.key">
                  {{ item.label }} · {{ unitLabel(item.unit) }}
                </option>
              </select>
              <WindowSwitch v-model="selectedWindow" label="指标解读窗口" :disabled="generating" />
            </div>
            <button
              type="button"
              class="btn btn-primary"
              :disabled="!available || generating || !selectedMetric"
              @click="generateMetric"
            >
              {{ generating && generatingKind === '指标趋势解读' ? '正在解读…' : '生成指标解读' }}
            </button>
          </div>
        </div>

        <p v-if="generating" class="generation-state" role="status">
          正在请求后端 AI 服务，可能需要数十秒；期间不会显示或伪造回答。
        </p>
        <p v-if="generateMessage" class="notice generation-success" role="status">{{ generateMessage }}</p>
        <div v-if="generateError" class="notice notice-danger generation-error" role="alert">
          <div>
            <strong>生成失败 · {{ generateError.code }}：{{ generateError.message }}</strong>
            <p v-if="detailText(generateError, 'fallback')">{{ detailText(generateError, 'fallback') }}</p>
            <p v-if="generateAuditId !== null">失败审计 #{{ generateAuditId }}；历史记录保留了错误信息。</p>
          </div>
        </div>
      </section>

      <section class="panel chat-panel">
        <div class="section-head">
          <div>
            <h2>用自然语言问数据</h2>
            <p>AI 只能通过后端只读工具获取个人数据；没有证据时会明确说数据不足。</p>
          </div>
        </div>
        <form class="chat-form" @submit.prevent="submitQuestion">
          <label class="sr-label" for="ai-question">健康数据问题</label>
          <textarea
            id="ai-question"
            v-model="question"
            class="question-input"
            rows="3"
            maxlength="1000"
            placeholder="例如：我的 30 天静息心率与个人基线相比怎么样？"
            :disabled="asking"
          />
          <div class="chat-actions">
            <span class="char-count">{{ questionLength }} / 1000</span>
            <button
              type="submit"
              class="btn btn-primary"
              :disabled="!available || asking || !question.trim()"
            >
              {{ asking ? '正在请求模型…' : '发送问题' }}
            </button>
          </div>
        </form>
        <p v-if="!available" class="notice notice-warning">AI 当前不可用，问答按钮已禁用；非 AI 的趋势评估仍可正常使用。</p>

        <div v-if="chatError" class="notice notice-danger chat-error" role="alert">
          <div>
            <strong>问答失败 · {{ chatError.code }}：{{ chatError.message }}</strong>
            <p v-if="detailText(chatError, 'fallback')">{{ detailText(chatError, 'fallback') }}</p>
            <p v-if="chatAuditId !== null">失败审计 #{{ chatAuditId }}。</p>
          </div>
        </div>

        <p v-if="chatResult" class="notice generation-success" role="status">
          已收到回答，见下方第 {{ chatResult.insight_id }} 条洞察。
        </p>
      </section>

      <div class="ai-workspace">
        <aside class="panel history-panel">
          <div class="section-head">
            <div>
              <h2>洞察历史</h2>
              <p>共 {{ totalInsights }} 条；包含失败请求的审计记录，均来自后端。</p>
            </div>
            <button type="button" class="btn btn-small history-refresh" @click="refreshInsights">刷新</button>
          </div>

          <StatePanel v-if="listError" kind="error" :error="listError" action-label="重试" @retry="refreshInsights" />
          <StatePanel
            v-else-if="!insights.length"
            kind="empty"
            title="还没有 AI 洞察"
            message="点击上方生成按钮，结果会写入后端审计并出现在这里。"
          />
          <div v-else class="history-list">
            <button
              v-for="item in insights"
              :key="item.id"
              type="button"
              class="history-item"
              :class="{ active: item.id === selectedId }"
              :aria-pressed="item.id === selectedId"
              @click="selectInsight(item.id)"
            >
              <div class="history-top">
                <span class="history-type">{{ historyTitle(item) }}</span>
                <StatusPill
                  :text="insightStatusLabel(item.status)"
                  :tone="item.status === 'success' ? 'positive' : item.status === 'failed' ? 'danger' : 'neutral'"
                />
              </div>
              <div class="history-foot">
                <span>{{ formatDateRange(item.period_start, item.period_end) }}</span>
                <span>{{ formatDateTime(item.generated_at) }}</span>
              </div>
            </button>
          </div>
        </aside>

        <section class="panel detail-panel">
          <StatePanel v-if="detailLoading" kind="loading" title="正在读取洞察详情" />
          <StatePanel
            v-else-if="detailError"
            kind="error"
            :error="detailError"
            :action-label="selectedId !== null ? '重试' : ''"
            @retry="retrySelected"
          />
          <InsightDetail v-else-if="selectedInsight" :detail="selectedInsight" />
          <StatePanel
            v-else
            kind="empty"
            title="选择一条洞察"
            message="从左侧历史中选择一条记录，查看回答、模型错误和数据依据。"
          />
        </section>
      </div>
    </template>
  </div>
</template>

<style scoped>
.status-panel {
  display: grid;
  gap: var(--space-4);
  border-color: var(--color-border);
  background: var(--color-surface-muted);
}





.privacy-note {
  margin-top: var(--space-2);
  color: var(--color-text-secondary);
  font-size: var(--font-size-sm);
  line-height: var(--line-normal);
}





.status-help,
.status-fallback {
  font-size: var(--font-size-sm);
}

.generator-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: var(--space-3);
}

.generator-card {
  display: grid;
  align-content: start;
  gap: var(--space-3);
  min-width: 0;
  padding: var(--space-4);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  background: var(--color-surface-muted);
}

.generator-card h3 {
  color: var(--color-text-primary);
  font-size: var(--font-size-lg);
}

.generator-card p {
  color: var(--color-text-secondary);
  font-size: var(--font-size-sm);
  line-height: var(--line-relaxed);
}

.generator-card .btn {
  justify-self: start;
  margin-top: 2px;
}

.generator-controls {
  display: grid;
  gap: var(--space-2);
}

.generator-controls label {
  color: var(--color-text-secondary);
  font-size: var(--font-size-xs);
  font-weight: var(--font-weight-semibold);
}

.select-control {
  width: 100%;
  min-height: 36px;
  padding: var(--space-2) var(--space-3);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-sm);
  background: var(--color-surface-solid);
  color: var(--color-text-primary);
  font-size: var(--font-size-sm);
}

.generation-state {
  margin-top: var(--space-3);
  color: var(--color-text-secondary);
  font-size: var(--font-size-sm);
}

.generation-success {
  margin-top: var(--space-3);
  border-color: color-mix(in srgb, var(--color-success) 26%, transparent);
  background: var(--tone-good-bg);
  color: var(--tone-good-text);
}

.generation-error,
.chat-error {
  margin-top: var(--space-3);
}

.generation-error p,
.chat-error p {
  margin-top: var(--space-1);
}

.chat-form {
  display: grid;
  gap: var(--space-2);
}

.sr-label {
  color: var(--color-text-secondary);
  font-size: var(--font-size-sm);
  font-weight: var(--font-weight-semibold);
}

.question-input {
  width: 100%;
  min-height: 92px;
  padding: var(--space-3) var(--space-3);
  resize: vertical;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-sm);
  background: var(--color-surface-solid);
  color: var(--color-text-primary);
  font-size: var(--font-size-md);
  line-height: var(--line-relaxed);
}

.question-input:focus,
.select-control:focus,
.metric-select:focus {
  outline: 2px solid var(--color-focus);
  outline-offset: 1px;
  border-color: var(--color-accent);
}

.chat-actions {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-3);
}

.char-count {
  color: var(--color-text-tertiary);
  font-size: var(--font-size-xs);
  font-variant-numeric: tabular-nums;
}




.ai-workspace {
  display: grid;
  grid-template-columns: minmax(250px, 0.78fr) minmax(0, 1.42fr);
  gap: var(--space-4);
  align-items: start;
}

.history-panel,
.detail-panel {
  min-width: 0;
}

/* the heading's text takes the row; the button keeps its own width rather
   than being squeezed until its two characters wrap */
.history-refresh {
  flex: none;
  white-space: nowrap;
}

.history-list {
  display: grid;
  gap: var(--space-2);
  max-height: 780px;
  overflow: auto;
  padding-right: 2px;
}

.history-item {
  width: 100%;
  min-width: 0;
  padding: var(--space-3);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-sm);
  background: var(--color-surface-muted);
  color: inherit;
  text-align: left;
  cursor: pointer;
}

.history-item:hover {
  border-color: var(--color-border-strong);
  background: var(--color-accent-soft);
}

.history-item.active {
  border-color: var(--color-accent);
  background: var(--color-surface-solid);
  box-shadow: 0 0 0 2px var(--shadow-card);
}

.history-top,
.history-foot {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-2);
}

.history-type {
  color: var(--color-text-secondary);
  font-size: var(--font-size-sm);
  font-weight: var(--font-weight-semibold);
}


.history-foot {
  justify-content: flex-start;
  color: var(--color-text-tertiary);
  font-size: var(--font-size-xs);
}

.detail-panel {
  min-height: 280px;
}

@media (max-width: 980px) {
  .ai-workspace {
    grid-template-columns: 1fr;
  }

  .history-list {
    max-height: 360px;
  }
}

@media (max-width: 760px) {
  .generator-grid {
    grid-template-columns: 1fr;
  }
}

</style>
