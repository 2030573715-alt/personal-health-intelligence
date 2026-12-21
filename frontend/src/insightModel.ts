/* ══ What one AI insight says, laid out for reading ════════════════════════
   The backend stores an answer twice: as `structured_answer` (a summary, the
   observations, the model's reading of them, suggestions, and what the data
   could not tell) and as `text`, which is that same structure rendered into
   paragraphs by `render_answer` plus two fixed closing notes.

   Showing both printed every claim twice. This module reads the structure and
   invents nothing: the conclusion, the findings, the reading, the advice and
   the gaps are the backend's own sentences, and the closing notes are lifted
   out of `text` because they exist nowhere else.

   Nothing here recomputes a number, reorders a claim's meaning, or turns a
   possibility into a fact. A claim the backend wrote as a possibility is
   still one when it is shown. */

import type { AiAnswer, AiAudit, AiClaim, HealthInsightDetail } from './api/types'

/** The most findings shown before the rest are folded away. */
export const KEY_FINDINGS = 3

export interface InsightPoint {
  text: string
  evidenceIds: string[]
}

export interface InsightView {
  /** false when the request failed and there is no answer to read */
  answered: boolean
  /** the one sentence the page leads with */
  conclusion: InsightPoint | null
  /** the findings shown on the page */
  findings: InsightPoint[]
  /** the findings beyond the first few, kept and folded away */
  moreFindings: InsightPoint[]
  /** the model's reading of the findings: an explanation, not an observation */
  reading: InsightPoint[]
  advice: string[]
  gaps: string[]
  /** the backend's own closing notes, taken from `text` */
  notes: string[]
  /** the evidence identifiers the answer cites */
  evidenceIds: string[]
  /** the evidence identifiers whose own period differs from the insight's,
      with that period. In the current data none do, so this is empty and the
      page does not repeat the date range it already shows once. */
  evidencePeriods: Record<string, string>
  /** the answer as the backend rendered it, kept for the reader who wants it */
  fullText: string | null
}

const CLAIM_KEYS = ['observations', 'interpretation', 'suggestions'] as const

/* the headings render_answer writes between the claim lists */
const HEADINGS = new Set([
  '摘要',
  '观察到的数据',
  '可能解释（统计描述，不推断因果）',
  '可尝试的生活方式建议',
  '数据不足',
])

/** A claim as `text` prints it: the same words without the [E1] markers. */
function asRendered(value: string): string {
  return value.replace(/\s*\[E\d+\]/g, '').trim()
}

function pointOf(claim: AiClaim): InsightPoint {
  return { text: claim.text, evidenceIds: [...claim.evidence_ids] }
}

function day(value: unknown): string | null {
  return typeof value === 'string' && value.length >= 10 ? value.slice(0, 10) : null
}

/** The period an evidence entry covers, when it is not the insight's own. */
function periodOf(entry: unknown): string | null {
  if (!entry || typeof entry !== 'object') return null
  const record = entry as Record<string, unknown>
  const start = day(record.period_start)
  const end = day(record.period_end)
  if (!start || !end) return null
  return `${start} — ${end}`
}

function evidencePeriods(detail: HealthInsightDetail): Record<string, string> {
  const evidence = detail.evidence_json?.evidence ?? {}
  const own = `${day(detail.period_start)} — ${day(detail.period_end)}`
  const out: Record<string, string> = {}
  for (const [id, entry] of Object.entries(evidence)) {
    const period = periodOf(entry)
    if (period && period !== own) out[id] = period
  }
  return out
}

/** The lines of `text` that are not a claim: the backend's closing notes.
    They are shown once, as the backend wrote them, and never rewritten. */
export function closingNotes(text: string | null | undefined, answer: AiAnswer | null | undefined): string[] {
  if (!text) return []
  const claims = new Set<string>()
  if (answer) {
    claims.add(asRendered(answer.summary.text))
    for (const key of CLAIM_KEYS) for (const claim of answer[key]) claims.add(asRendered(claim.text))
    for (const gap of answer.data_gaps) claims.add(asRendered(gap))
  }
  const notes: string[] = []
  for (const raw of text.split('\n')) {
    const line = raw.trim()
    if (!line || HEADINGS.has(line)) continue
    const body = line.startsWith('- ') ? line.slice(2).trim() : line
    if (claims.has(asRendered(body))) continue
    if (!notes.includes(line)) notes.push(line)
  }
  return notes
}

/** The whole answer, arranged. An insight with no structured answer is not
    an answer: the page says the request did not produce one. */
export function insightView(detail: HealthInsightDetail): InsightView {
  const answer = detail.structured_answer ?? null
  const audit: AiAudit | null = detail.evidence_json ?? null
  const evidenceIds = Object.keys(audit?.evidence ?? {})
  if (!answer) {
    return {
      answered: false,
      conclusion: null,
      findings: [],
      moreFindings: [],
      reading: [],
      advice: [],
      gaps: [],
      notes: closingNotes(detail.text, null),
      evidenceIds,
      evidencePeriods: evidencePeriods(detail),
      fullText: detail.text ?? null,
    }
  }
  const findings = answer.observations.map(pointOf)
  return {
    answered: true,
    conclusion: pointOf(answer.summary),
    findings: findings.slice(0, KEY_FINDINGS),
    moreFindings: findings.slice(KEY_FINDINGS),
    reading: answer.interpretation.map(pointOf),
    advice: answer.suggestions.map((claim) => claim.text),
    gaps: [...answer.data_gaps],
    notes: closingNotes(detail.text, answer),
    evidenceIds,
    evidencePeriods: evidencePeriods(detail),
    fullText: detail.text ?? null,
  }
}

/** Every sentence the backend wrote, in the order it wrote them. Used to
    check that laying the answer out did not lose or alter any of it. */
export function sentencesOf(detail: HealthInsightDetail): string[] {
  const answer = detail.structured_answer
  if (!answer) return detail.text ? detail.text.split('\n').map((line) => line.trim()).filter(Boolean) : []
  return [
    answer.summary.text,
    ...answer.observations.map((claim) => claim.text),
    ...answer.interpretation.map((claim) => claim.text),
    ...answer.suggestions.map((claim) => claim.text),
    ...answer.data_gaps,
  ]
}

/** Every sentence the view shows, so a test can hold it to the backend's. */
export function shownSentences(view: InsightView): string[] {
  if (!view.answered) return view.fullText ? view.fullText.split('\n').map((line) => line.trim()).filter(Boolean) : []
  return [
    ...(view.conclusion ? [view.conclusion.text] : []),
    ...view.findings.map((point) => point.text),
    ...view.moreFindings.map((point) => point.text),
    ...view.reading.map((point) => point.text),
    ...view.advice,
    ...view.gaps,
  ]
}
