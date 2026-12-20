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
  gap: var(--space-4);
  min-width: 0;
}

.detail-head {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-start;
  justify-content: space-between;
  gap: var(--space-3);
}

.detail-eyebrow {
  margin-bottom: var(--space-1);
  color: var(--color-accent);
  font-size: var(--font-size-xs);
  font-weight: var(--font-weight-bold);
  letter-spacing: 0.15em;
}

.detail-head h2 {
  color: var(--color-text-primary);
  font-size: clamp(var(--font-size-xl), 3vw, var(--font-size-display));
  letter-spacing: -0.025em;
}

.detail-head-tags {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: flex-end;
  gap: var(--space-2);
}

.detail-time {
  color: var(--color-text-secondary);
  font-size: var(--font-size-sm);
}

.detail-meta {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: var(--space-3) var(--space-4);
  margin: 0;
  padding: var(--space-3) var(--space-4);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  background: var(--color-surface-muted);
}

.detail-meta div {
  min-width: 0;
}

.detail-meta dt {
  color: var(--color-text-secondary);
  font-size: var(--font-size-xs);
  font-weight: var(--font-weight-semibold);
}

.detail-meta dd {
  margin: var(--space-1) 0 0;
  overflow-wrap: anywhere;
  color: var(--color-text-secondary);
  font-size: var(--font-size-xs);
  line-height: var(--line-normal);
}

.block-title {
  margin-bottom: var(--space-2);
  color: var(--color-text-secondary);
  font-size: var(--font-size-sm);
  font-weight: var(--font-weight-bold);
  letter-spacing: 0.03em;
}

.answer-block {
  padding: var(--space-4) var(--space-5);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  background: var(--color-surface-muted);
}

.answer-text {
  color: var(--color-text-primary);
  font-size: var(--font-size-md);
  line-height: 1.85;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}

.basis-block {
  display: grid;
  gap: var(--space-3);
}

.basis-head {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-start;
  justify-content: space-between;
  gap: var(--space-3);
}

.basis-help {
  color: var(--color-text-secondary);
  font-size: var(--font-size-sm);
  line-height: var(--line-normal);
}

.evidence-ids {
  margin-bottom: 1px;
}

.tool-list {
  display: grid;
  gap: var(--space-2);
}

.tool-row {
  padding: var(--space-3) var(--space-3);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-sm);
  background: var(--color-surface-muted);
}

.tool-main {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-2);
}

.tool-main code {
  color: var(--color-accent-strong);
  font-size: var(--font-size-sm);
  font-weight: var(--font-weight-semibold);
}

.tool-index {
  color: var(--color-text-secondary);
  font-size: var(--font-size-xs);
  font-weight: var(--font-weight-bold);
}

.tool-args {
  margin: var(--space-2) 0 0;
  color: var(--color-text-secondary);
  font-size: var(--font-size-xs);
  line-height: var(--line-normal);
  overflow-wrap: anywhere;
  white-space: pre-wrap;
}

.sub-label {
  margin-top: 3px;
  color: var(--color-text-secondary);
  font-size: var(--font-size-sm);
  font-weight: var(--font-weight-semibold);
}

.claim-list {
  display: grid;
  gap: var(--space-1);
  margin: 0;
  padding-left: var(--space-5);
  color: var(--color-text-secondary);
  font-size: var(--font-size-sm);
  line-height: var(--line-relaxed);
}

.citation {
  color: var(--color-accent);
  font-size: var(--font-size-xs);
  font-weight: var(--font-weight-semibold);
  white-space: nowrap;
}

.gap-note {
  padding: var(--space-3) var(--space-3);
  font-size: var(--font-size-sm);
}

.gap-list {
  margin: var(--space-1) 0 0;
  padding-left: var(--space-4);
  line-height: var(--line-normal);
}

.tool-error {
  margin-top: var(--space-1);
  color: var(--tone-danger-text);
  font-size: var(--font-size-xs);
}

.validation-block {
  display: grid;
  gap: var(--space-2);
  padding: var(--space-4) var(--space-4);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  background: var(--color-surface-muted);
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
    padding: var(--space-4);
  }
}
</style>
