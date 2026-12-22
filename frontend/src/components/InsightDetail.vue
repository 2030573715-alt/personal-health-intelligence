<script setup lang="ts">
/* ══ One AI insight ═══════════════════════════════════════════════════════
   The reader gets the answer first: one conclusion, then the few findings it
   rests on, each with the evidence it came from. What the model made of those
   findings is shown as a reading, kept apart from what was observed, and the
   advice and the gaps follow. Everything else — the rendered text, the tool
   calls, the validation, the audit — is folded away rather than printed
   beside the answer.

   Nothing on this page is written here. Every sentence is the backend's, laid
   out by `insightModel`; the front end neither adds a conclusion nor changes
   one. */
import { computed } from 'vue'

import StatusPill from './StatusPill.vue'
import type { AiToolCallAudit, HealthInsightDetail } from '../api/types'
import { insightView, type InsightPoint } from '../insightModel'
import { formatDateRange, formatDateTime, formatLatency, formatNumber, prettyJson } from '../utils/format'
import { insightStatusLabel, insightTypeLabel } from '../utils/labels'

const props = defineProps<{
  detail: HealthInsightDetail
  /** what the AI is allowed to read. The pages no longer say it in prose, so
      it is kept here, in the part that is folded away. */
  privacyNotice?: string
}>()

const view = computed(() => insightView(props.detail))
const audit = computed(() => props.detail.evidence_json ?? {})
const evidenceKeys = computed(() => Object.keys(audit.value.evidence ?? {}))
const toolCalls = computed<AiToolCallAudit[]>(() =>
  Array.isArray(audit.value.tool_calls) ? audit.value.tool_calls : [],
)
const evidenceJson = computed(() => prettyJson(audit.value.evidence ?? {}))
const auditJson = computed(() => prettyJson(audit.value))
const validation = computed(() => audit.value.validation ?? null)
const failed = computed(() => props.detail.status !== 'success')
const answered = computed(() => view.value.answered)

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
      text: value === 'passed' ? '通过' : typeof value === 'string' ? value : '未记录',
      tone: value === 'passed' ? ('positive' as const) : ('neutral' as const),
    }
  })
})

/* A claim's evidence is named as the period that evidence covers. When every
   entry covers the same days as the insight, the page already prints that
   range once and says so here instead of repeating a date on every line. */
const ownPeriod = computed(() => formatDateRange(props.detail.period_start, props.detail.period_end))
function basisOf(point: InsightPoint): string | null {
  const ids = point.evidenceIds.filter((id) => view.value.evidencePeriods[id])
  if (!ids.length) return null
  return ids.map((id) => `${id}：${view.value.evidencePeriods[id]}`).join('；')
}
function citationOf(point: InsightPoint): string {
  return point.evidenceIds.map((id) => `[${id}]`).join(' ')
}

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
        <h2>{{ insightTypeLabel(props.detail.insight_type) }}</h2>
        <p class="detail-period">{{ ownPeriod }}</p>
      </div>
      <div class="detail-head-tags">
        <StatusPill
          :text="insightStatusLabel(props.detail.status)"
          :tone="props.detail.status === 'success' ? 'positive' : 'danger'"
        />
        <span class="detail-time">{{ formatDateTime(props.detail.generated_at) }}</span>
      </div>
    </header>

    <div v-if="failed" class="notice notice-danger" role="alert">
      <div>
        <strong>{{ props.detail.error_message ?? insightStatusLabel(props.detail.status) }}</strong>
        <p>这次请求没有产生可读的回答，因此这里不展示任何洞察。错误码：{{ audit.error_code ?? '—' }}<template v-if="audit.provider_code"> · 服务方：{{ audit.provider_code }}</template></p>
      </div>
    </div>

    <template v-else-if="answered">
      <!-- ① the one thing to read -->
      <section v-if="view.conclusion" class="conclusion" aria-labelledby="insight-conclusion">
        <h3 id="insight-conclusion" class="section-title">结论</h3>
        <p class="conclusion-text">
          {{ view.conclusion.text }}
          <span v-if="view.conclusion.evidenceIds.length" class="citation">{{ citationOf(view.conclusion) }}</span>
        </p>
        <p v-if="basisOf(view.conclusion)" class="basis-line">依据 {{ basisOf(view.conclusion) }}</p>
      </section>

      <!-- ② the few findings it rests on: what was observed -->
      <section v-if="view.findings.length" class="findings" aria-labelledby="insight-findings">
        <h3 id="insight-findings" class="section-title">观测到的事实</h3>
        <ul class="claim-list">
          <li v-for="point in view.findings" :key="point.text">
            {{ point.text }}
            <span v-if="point.evidenceIds.length" class="citation">{{ citationOf(point) }}</span>
            <span v-if="basisOf(point)" class="basis-line">依据 {{ basisOf(point) }}</span>
          </li>
        </ul>
        <details v-if="view.moreFindings.length" class="long-detail">
          <summary>其余 {{ view.moreFindings.length }} 条观测</summary>
          <ul class="claim-list fold-list">
            <li v-for="point in view.moreFindings" :key="point.text">
              {{ point.text }}
              <span v-if="point.evidenceIds.length" class="citation">{{ citationOf(point) }}</span>
            </li>
          </ul>
        </details>
      </section>

      <!-- ③ what the model made of them: an explanation, never a finding -->
      <section v-if="view.reading.length" class="reading" aria-labelledby="insight-reading">
        <h3 id="insight-reading" class="section-title">AI 的解释</h3>
        <p class="section-note">以下不是观测结果，是模型对上面事实的解释，是否成立请自行判断。</p>
        <ul class="claim-list">
          <li v-for="point in view.reading" :key="point.text">
            {{ point.text }}
            <span v-if="point.evidenceIds.length" class="citation">{{ citationOf(point) }}</span>
          </li>
        </ul>
      </section>

      <!-- ④ what to try, briefly -->
      <section v-if="view.advice.length" class="advice" aria-labelledby="insight-advice">
        <h3 id="insight-advice" class="section-title">可以尝试的方向</h3>
        <ul class="claim-list">
          <li v-for="text in view.advice" :key="text">{{ text }}</li>
        </ul>
      </section>

      <!-- ⑤ what the data could not tell: stated, never filled in -->
      <section v-if="view.gaps.length" class="notice notice-warning gap-note" aria-labelledby="insight-gaps">
        <div>
          <h3 id="insight-gaps" class="section-title">数据不足</h3>
          <ul class="gap-list">
            <li v-for="gap in view.gaps" :key="gap">{{ gap }}</li>
          </ul>
        </div>
      </section>

      <!-- ⑥ the backend's own closing notes, which exist only in the text -->
      <p v-for="note in view.notes" :key="note" class="closing-note">{{ note }}</p>
    </template>

    <div v-else class="notice notice-warning" role="status">
      <div>
        <strong>这次请求没有留下可读的回答</strong>
        <p>没有可展示的结论，因此页面不显示任何洞察内容。</p>
      </div>
    </div>

    <!-- ── everything below is provenance, not the answer ──────────────── -->
    <details class="long-detail">
      <summary>数据依据与生成记录</summary>

      <div class="provenance-body">
        <dl class="detail-meta">
          <div>
            <dt>模型</dt>
            <dd>{{ props.detail.model_id ?? '—' }}</dd>
          </div>
          <div>
            <dt>提示词版本</dt>
            <dd>{{ props.detail.prompt_version ?? '—' }}</dd>
          </div>
          <div>
            <dt>用量</dt>
            <dd>{{ usageText }}</dd>
          </div>
          <div>
            <dt>耗时</dt>
            <dd>{{ formatLatency(audit.latency_ms) }}</dd>
          </div>
        </dl>

        <p v-if="props.privacyNotice" class="basis-help">AI 读取范围：{{ props.privacyNotice }}</p>
        <p v-if="evidenceKeys.length" class="basis-help">
          回答中的每个数字都来自以下 {{ evidenceKeys.length }} 项后端证据（E 编号）。
          <template v-if="Object.keys(view.evidencePeriods).length">
            其中 {{ Object.keys(view.evidencePeriods).join('、') }} 覆盖的时段与本次不同，已在各条结论旁注明。
          </template>
        </p>
        <p v-else class="basis-help">本次没有可展示的证据。</p>

        <div v-if="toolCalls.length" class="tool-list">
          <div v-for="(call, index) in toolCalls" :key="`${call.evidence_id}-${index}`" class="tool-row">
            <div class="tool-main">
              <span class="tool-index">{{ call.evidence_id ?? '—' }}</span>
              <code>{{ call.name ?? '未知工具' }}</code>
              <StatusPill v-if="call.ok === false" text="已拒绝" tone="danger" />
              <StatusPill v-else :text="originLabel(call.origin)" tone="neutral" />
            </div>
            <p class="tool-args">{{ argumentText(call.arguments) }}</p>
            <p v-if="call.error_code" class="tool-error">拒绝原因：{{ call.error_code }}</p>
          </div>
        </div>

        <div v-if="validationItems.length" class="validation-block">
          <p class="basis-help">后端在采用这段回答前做的校验</p>
          <div class="tag-row">
            <StatusPill
              v-for="item in validationItems"
              :key="item.label"
              :text="`${item.label}：${item.text}`"
              :tone="item.tone"
            />
          </div>
        </div>

        <details v-if="view.fullText" class="long-detail">
          <summary>查看模型回答原文</summary>
          <div class="answer-text">{{ view.fullText }}</div>
        </details>
        <details class="long-detail">
          <summary>查看证据数据</summary>
          <pre>{{ evidenceJson }}</pre>
        </details>
        <details class="long-detail">
          <summary>查看完整生成记录</summary>
          <pre>{{ auditJson }}</pre>
        </details>
      </div>
    </details>
  </article>
</template>

<style scoped>
.insight-detail {
  display: grid;
  gap: var(--space-5);
  min-width: 0;
}

.detail-head {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-start;
  justify-content: space-between;
  gap: var(--space-3);
}

.detail-head h2 {
  color: var(--color-text-primary);
  font-size: clamp(var(--font-size-xl), 3vw, var(--font-size-display));
  letter-spacing: -0.025em;
}

.detail-period {
  margin: var(--space-1) 0 0;
  color: var(--color-text-secondary);
  font-size: var(--font-size-sm);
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

/* the conclusion is the largest thing on the page: it is what the reader
   came for, and the only block with a tinted ground */
.conclusion {
  padding: var(--space-5) var(--space-5);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  background: var(--color-surface-muted);
}

.conclusion-text {
  margin: 0;
  color: var(--color-text-primary);
  font-size: var(--font-size-lg);
  font-weight: var(--font-weight-semibold);
  line-height: var(--line-relaxed);
  overflow-wrap: anywhere;
}

.section-title {
  margin: 0 0 var(--space-2);
  color: var(--color-text-secondary);
  font-size: var(--font-size-sm);
  font-weight: var(--font-weight-bold);
}

.section-note {
  margin: 0 0 var(--space-2);
  color: var(--color-text-secondary);
  font-size: var(--font-size-xs);
  line-height: var(--line-normal);
}

.findings,
.reading,
.advice {
  display: grid;
  gap: var(--space-2);
}

.claim-list {
  display: grid;
  gap: var(--space-2);
  margin: 0;
  padding-left: var(--space-5);
  color: var(--color-text-primary);
  font-size: var(--font-size-sm);
  line-height: var(--line-relaxed);
  overflow-wrap: anywhere;
}

.fold-list {
  margin: 0;
  padding: 0 var(--space-4) var(--space-4) calc(var(--space-4) + var(--space-5));
}

.citation {
  color: var(--color-accent);
  font-size: var(--font-size-xs);
  font-weight: var(--font-weight-semibold);
  white-space: nowrap;
}

.basis-line {
  display: block;
  margin-top: 2px;
  color: var(--color-text-secondary);
  font-size: var(--font-size-xs);
}

.gap-note {
  padding: var(--space-3) var(--space-4);
  font-size: var(--font-size-sm);
}

.gap-list {
  margin: 0;
  padding-left: var(--space-4);
  line-height: var(--line-normal);
}

.closing-note {
  margin: 0;
  color: var(--color-text-secondary);
  font-size: var(--font-size-xs);
  line-height: var(--line-normal);
}

/* ── provenance ─────────────────────────────────────────────────────── */
.provenance-body {
  display: grid;
  gap: var(--space-3);
  margin-top: var(--space-3);
}

.detail-meta {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: var(--space-3) var(--space-4);
  margin: 0;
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

.basis-help {
  margin: 0;
  color: var(--color-text-secondary);
  font-size: var(--font-size-sm);
  line-height: var(--line-normal);
}

.tool-list {
  display: grid;
  gap: var(--space-2);
}

.tool-row {
  padding: var(--space-3);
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

.tool-error {
  margin-top: var(--space-1);
  color: var(--tone-danger-text);
  font-size: var(--font-size-xs);
}

.validation-block {
  display: grid;
  gap: var(--space-2);
}

.answer-text {
  margin-top: var(--space-2);
  color: var(--color-text-secondary);
  font-size: var(--font-size-sm);
  line-height: 1.8;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}

/* a block inside a collapsed detail, where only `pre` is padded by the
   global sheet */
.long-detail .answer-text {
  margin: 0;
  padding: 0 var(--space-4) var(--space-4);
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

  .conclusion {
    padding: var(--space-4);
  }
}
</style>
