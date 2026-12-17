<script setup lang="ts">
import { computed } from 'vue'

import StatusPill from './StatusPill.vue'
import type { AiToolCallAudit, HealthInsightDetail } from '../api/types'
import { formatDateRange, formatDateTime, formatLatency, formatNumber, prettyJson } from '../utils/format'
import { insightStatusLabel, insightTypeLabel } from '../utils/labels'

const props = defineProps<{ detail: HealthInsightDetail }>()

const audit = computed(() => props.detail.evidence_json ?? {})
const structured = computed(() => props.detail.structured_answer)
const evidenceKeys = computed(() => Object.keys(audit.value.evidence ?? {}))
const toolCalls = computed<AiToolCallAudit[]>(() =>
  Array.isArray(audit.value.tool_calls) ? audit.value.tool_calls : [],
)
const evidenceJson = computed(() => prettyJson(audit.value.evidence ?? {}))
const auditJson = computed(() => prettyJson(audit.value))
const validation = computed(() => audit.value.validation ?? null)
const failed = computed(() => props.detail.status !== 'success')

const usageText = computed(() => {
  const usage = audit.value.usage ?? {}
  const get = (key: string): number | null => {
    const value = usage[key]
    return typeof value === 'number' ? value : null
  }
  const parts: string[] = []
  const prompt = get('prompt_tokens')
  const completion = get('completion_tokens')
  const total = get('total_tokens')
  if (prompt !== null) parts.push(`输入 ${formatNumber(prompt, 0)}`)
  if (completion !== null) parts.push(`输出 ${formatNumber(completion, 0)}`)
  if (total !== null) parts.push(`合计 ${formatNumber(total, 0)}`)
  return parts.length ? parts.join(' · ') : '—'
})

const validationItems = computed(() => {
  const raw = validation.value
  if (!raw) return []
  const labelMap: Record<string, string> = {
    output_schema: '输出结构',
    numeric_grounding: '数字证据对应',
    safety: '安全过滤',
  }
  return Object.entries(labelMap).map(([key, label]) => {
    const value = raw[key]
    return {
      label,
      passed: value === 'passed',
      text: value === 'passed' ? '通过' : typeof value === 'string' ? value : '未记录',
      tone: value === 'passed' ? ('positive' as const) : ('neutral' as const),
    }
  })
})

const gapsPresent = computed(() => (structured.value?.data_gaps.length ?? 0) > 0)

function argumentText(value: unknown): string {
  if (typeof value === 'string') return value
  return JSON.stringify(value ?? {})
}

function originLabel(origin?: string): string {
  return origin === 'backend_prefetch' ? '后端预取' : '模型调用'
}
</script>

<template>
  <article class="insight-detail">
    <header class="detail-head">
      <div>
        <p class="detail-eyebrow">INSIGHT #{{ props.detail.id }}</p>
        <h2>{{ insightTypeLabel(props.detail.insight_type) }}</h2>
      </div>
      <div class="detail-head-tags">
        <StatusPill
          :text="insightStatusLabel(props.detail.status)"
          :tone="props.detail.status === 'success' ? 'positive' : 'danger'"
        />
        <span class="detail-time">{{ formatDateTime(props.detail.generated_at) }}</span>
      </div>
    </header>

    <dl class="detail-meta">
      <div>
        <dt>模型</dt>
        <dd>{{ props.detail.model_id ?? '—' }}</dd>
      </div>
      <div>
        <dt>Prompt</dt>
        <dd>{{ props.detail.prompt_version ?? '—' }}</dd>
      </div>
      <div>
        <dt>范围</dt>
        <dd>{{ formatDateRange(props.detail.period_start, props.detail.period_end) }}</dd>
      </div>
      <div>
        <dt>请求</dt>
        <dd>{{ audit.request_id ?? '—' }}</dd>
      </div>
      <div>
        <dt>Token</dt>
        <dd>{{ usageText }}</dd>
      </div>
      <div>
        <dt>耗时</dt>
        <dd>{{ formatLatency(audit.latency_ms) }}</dd>
      </div>
    </dl>

    <div v-if="failed" class="notice notice-danger" role="alert">
      <div>
        <strong>AI 请求失败 · {{ props.detail.error_message ?? insightStatusLabel(props.detail.status) }}</strong>
        <p>错误码：{{ audit.error_code ?? '—' }}<template v-if="audit.provider_code"> · Provider：{{ audit.provider_code }}</template></p>
        <p v-if="audit.request_id">请求 ID：{{ audit.request_id }}</p>
      </div>
    </div>

    <section v-else class="answer-block">
      <p class="block-title">AI 回答</p>
      <div class="answer-text" role="article">{{ props.detail.text }}</div>
    </section>

    <section class="basis-block">
      <div class="basis-head">
        <div>
          <p class="block-title">数据依据</p>
          <p class="basis-help">以下 E 编号来自后端只读工具；模型回答中的数字必须能回到这些结构化证据。</p>
        </div>
        <StatusPill
          v-if="structured"
          :text="gapsPresent ? '已说明数据不足' : '未报告数据不足'"
          :tone="gapsPresent ? 'warning' : 'positive'"
        />
      </div>

      <div v-if="evidenceKeys.length" class="tag-row evidence-ids">
        <StatusPill v-for="key in evidenceKeys" :key="key" :text="`证据 ${key}`" tone="neutral" />
      </div>
      <p v-else class="basis-help">本次没有可展示的证据（可能尚未取得数据或请求失败）。</p>

      <div v-if="toolCalls.length" class="tool-list">
        <div v-for="(call, index) in toolCalls" :key="`${call.evidence_id}-${index}`" class="tool-row">
          <div class="tool-main">
            <span class="tool-index">{{ call.evidence_id ?? '—' }}</span>
            <code>{{ call.name ?? '未知工具' }}</code>
            <StatusPill
              v-if="call.ok === false"
              text="已拒绝"
              tone="danger"
            />
            <StatusPill v-else :text="originLabel(call.origin)" tone="neutral" />
          </div>
          <p class="tool-args">{{ argumentText(call.arguments) }}</p>
          <p v-if="call.error_code" class="tool-error">拒绝原因：{{ call.error_code }}</p>
        </div>
      </div>

      <template v-if="structured">
        <p v-if="structured.observations.length" class="sub-label">结构化观察</p>
        <ul v-if="structured.observations.length" class="claim-list">
          <li v-for="claim in structured.observations" :key="claim.text">
            {{ claim.text }}
            <span v-if="claim.evidence_ids.length" class="citation">
              {{ claim.evidence_ids.map((id) => `[${id}]`).join(' ') }}
            </span>
          </li>
        </ul>
        <p v-if="structured.interpretation.length" class="sub-label">可能解释（非因果、非诊断）</p>
        <ul v-if="structured.interpretation.length" class="claim-list">
          <li v-for="claim in structured.interpretation" :key="claim.text">
            {{ claim.text }}
            <span v-if="claim.evidence_ids.length" class="citation">
              {{ claim.evidence_ids.map((id) => `[${id}]`).join(' ') }}
            </span>
          </li>
        </ul>
        <p v-if="structured.suggestions.length" class="sub-label">一般生活方式建议</p>
        <ul v-if="structured.suggestions.length" class="claim-list">
          <li v-for="claim in structured.suggestions" :key="claim.text">{{ claim.text }}</li>
        </ul>
        <div v-if="structured.data_gaps.length" class="notice notice-warning gap-note">
          <div>
            <strong>数据不足说明</strong>
            <ul class="gap-list">
              <li v-for="gap in structured.data_gaps" :key="gap">{{ gap }}</li>
            </ul>
          </div>
        </div>
      </template>

      <details class="long-detail">
        <summary>查看结构化证据 JSON（{{ evidenceKeys.length }} 个 E 编号）</summary>
        <pre>{{ evidenceJson }}</pre>
      </details>
      <details v-if="structured" class="long-detail">
        <summary>查看结构化回答 JSON</summary>
        <pre>{{ prettyJson(structured) }}</pre>
      </details>
    </section>

    <section v-if="validationItems.length" class="validation-block">
      <p class="block-title">输出校验</p>
      <div class="tag-row">
        <StatusPill
          v-for="item in validationItems"
          :key="item.label"
          :text="`${item.label}：${item.text}`"
          :tone="item.tone"
        />
      </div>
      <p class="basis-help">
        数据不足要求：{{ validation?.data_gaps_required ? '已要求' : '不适用' }} ·
        模型完成原因：{{ (audit.finish_reasons ?? []).join(' / ') || '—' }}
      </p>
    </section>

    <details class="long-detail audit-detail">
      <summary>查看完整审计 JSON（模型、工具、用量、校验）</summary>
      <pre>{{ auditJson }}</pre>
    </details>
  </article>
</template>

<style scoped>
.insight-detail {
  display: grid;
  gap: 17px;
  min-width: 0;
}

.detail-head {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}

.detail-eyebrow {
  margin-bottom: 5px;
  color: #2a66ca;
  font-size: 10px;
  font-weight: 800;
  letter-spacing: 0.15em;
}

.detail-head h2 {
  color: #162b48;
  font-size: clamp(24px, 3vw, 30px);
  letter-spacing: -0.025em;
}

.detail-head-tags {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: flex-end;
  gap: 8px;
}

.detail-time {
  color: #7d8b9f;
  font-size: 12px;
}

.detail-meta {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 10px 15px;
  margin: 0;
  padding: 13px 15px;
  border: 1px solid #dce7f5;
  border-radius: 13px;
  background: #f8fbff;
}

.detail-meta div {
  min-width: 0;
}

.detail-meta dt {
  color: #8290a3;
  font-size: 10px;
  font-weight: 600;
}

.detail-meta dd {
  margin: 4px 0 0;
  overflow-wrap: anywhere;
  color: #415b7e;
  font-size: 11px;
  line-height: 1.45;
}

.block-title {
  margin-bottom: 6px;
  color: #526985;
  font-size: 12px;
  font-weight: 800;
  letter-spacing: 0.03em;
}

.answer-block {
  padding: 16px 18px;
  border: 1px solid #cfe1f7;
  border-radius: 14px;
  background: linear-gradient(135deg, #f8fbff, #f1f7ff);
}

.answer-text {
  color: #223b5e;
  font-size: 14px;
  line-height: 1.85;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}

.basis-block {
  display: grid;
  gap: 11px;
}

.basis-head {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
}

.basis-help {
  color: #76869c;
  font-size: 12px;
  line-height: 1.55;
}

.evidence-ids {
  margin-bottom: 1px;
}

.tool-list {
  display: grid;
  gap: 7px;
}

.tool-row {
  padding: 10px 12px;
  border: 1px solid #dfe8f4;
  border-radius: 11px;
  background: #fbfdff;
}

.tool-main {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}

.tool-main code {
  color: #2455a3;
  font-size: 12px;
  font-weight: 700;
}

.tool-index {
  color: #7788a0;
  font-size: 11px;
  font-weight: 800;
}

.tool-args {
  margin: 6px 0 0;
  color: #748297;
  font-size: 11px;
  line-height: 1.5;
  overflow-wrap: anywhere;
  white-space: pre-wrap;
}

.sub-label {
  margin-top: 3px;
  color: #637b9b;
  font-size: 12px;
  font-weight: 700;
}

.claim-list {
  display: grid;
  gap: 5px;
  margin: 0;
  padding-left: 18px;
  color: #405675;
  font-size: 13px;
  line-height: 1.65;
}

.citation {
  color: #2c63b9;
  font-size: 11px;
  font-weight: 700;
  white-space: nowrap;
}

.gap-note {
  padding: 11px 13px;
  font-size: 12px;
}

.gap-list {
  margin: 5px 0 0;
  padding-left: 17px;
  line-height: 1.6;
}

.tool-error {
  margin-top: 5px;
  color: #9b3c46;
  font-size: 11px;
}

.validation-block {
  display: grid;
  gap: 8px;
  padding: 14px 16px;
  border: 1px solid #dce7f5;
  border-radius: 13px;
  background: #fbfdff;
}

.audit-detail {
  margin-top: 2px;
}

@media (max-width: 900px) {
  .detail-meta {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 540px) {
  .detail-head-tags {
    justify-content: flex-start;
  }

  .detail-meta {
    grid-template-columns: 1fr;
  }

  .answer-block {
    padding: 14px;
  }
}
</style>
