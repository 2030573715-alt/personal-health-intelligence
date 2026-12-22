import { describe, expect, it } from 'vitest'

import { closingNotes, insightView, sentencesOf, shownSentences, KEY_FINDINGS } from './insightModel'
import type { AiAnswer, HealthInsightDetail } from './api/types'

/* Insight #11 as the backend returns it: a weekly summary whose text is
   `render_answer(structured_answer)` plus the two closing notes. */
const weekly: HealthInsightDetail = {
  id: 11,
  insight_type: 'weekly_summary',
  assessment_id: 1,
  metric: null,
  period_start: '2026-12-10',
  period_end: '2026-12-16',
  text: [
    '摘要',
    '7 天窗口：值得关注。24 项中 3 项偏离基线或持续变化：HRV、睡眠总时长、步行速度；其余指标见逐项证据。 [E1]',
    '',
    '观察到的数据',
    '- 总体状态为值得关注，趋势为下降。 [E1]',
    '- 睡眠总时长下降（362.58 min vs 439.45 min），步行速度下降（4.45 km/h vs 4.63 km/h），HRV SDNN 波动（38.31 ms vs 48.75 ms）。 [E1]',
    '- 心脏与心率、日常活动为值得关注；睡眠与恢复为值得关注；运动与体能、身体状态与活力为数据不足。 [E1]',
    '- 24 项中 8 项数据不足（workout_count、workout_duration、workout_distance、vo2max、oxygen_saturation、sleep_inbed、wrist_temperature、sleeping_breathing_disturbances）。 [E1]',
    '',
    'AI 的解释',
    '- 睡眠总时长与步行速度下降可能与近期疲劳或活动量变化相关。 [E1]',
    '- HRV 波动可能与压力、恢复或睡眠质量变化相关。 [E1]',
    '',
    '可尝试的生活方式建议',
    '- 保证规律作息，尽量维持固定就寝与起床时间。',
    '- 适当增加日常步行或轻至中等强度活动，逐步提升步行速度。',
    '- 关注压力与恢复，可尝试放松练习或规律休息。',
    '',
    '数据不足',
    '- 运动与体能、身体状态与活力维度数据不足，无法评估运动表现与活力状态。',
    '- 部分睡眠相关指标（如睡眠在床时长、睡眠呼吸障碍）数据不足，难以全面评估睡眠质量。',
    '',
    '以上内容由 AI 生成，是否成立请自行判断。',
    '本内容基于后端结构化统计并由 AI 辅助生成，仅用于个人健康数据回顾，不构成医疗建议；如持续不适，请咨询专业人士。',
  ].join('\n'),
  model_id: 'glm-4.7-flash',
  prompt_version: 'weekly-summary-v1',
  generated_at: '2026-12-17T16:25:25.875471',
  status: 'success',
  error_message: null,
  structured_answer: {
    summary: {
      text: '7 天窗口：值得关注。24 项中 3 项偏离基线或持续变化：HRV、睡眠总时长、步行速度；其余指标见逐项证据。',
      evidence_ids: ['E1'],
    },
    observations: [
      { text: '总体状态为值得关注，趋势为下降。', evidence_ids: ['E1'] },
      { text: '睡眠总时长下降（362.58 min vs 439.45 min），步行速度下降（4.45 km/h vs 4.63 km/h），HRV SDNN 波动（38.31 ms vs 48.75 ms）。', evidence_ids: ['E1'] },
      { text: '心脏与心率、日常活动为值得关注；睡眠与恢复为值得关注；运动与体能、身体状态与活力为数据不足。', evidence_ids: ['E1'] },
      { text: '24 项中 8 项数据不足（workout_count、workout_duration、workout_distance、vo2max、oxygen_saturation、sleep_inbed、wrist_temperature、sleeping_breathing_disturbances）。', evidence_ids: ['E1'] },
    ],
    interpretation: [
      { text: '睡眠总时长与步行速度下降可能与近期疲劳或活动量变化相关。', evidence_ids: ['E1'] },
      { text: 'HRV 波动可能与压力、恢复或睡眠质量变化相关。', evidence_ids: ['E1'] },
    ],
    suggestions: [
      { text: '保证规律作息，尽量维持固定就寝与起床时间。', evidence_ids: [] },
      { text: '适当增加日常步行或轻至中等强度活动，逐步提升步行速度。', evidence_ids: [] },
      { text: '关注压力与恢复，可尝试放松练习或规律休息。', evidence_ids: [] },
    ],
    data_gaps: [
      '运动与体能、身体状态与活力维度数据不足，无法评估运动表现与活力状态。',
      '部分睡眠相关指标（如睡眠在床时长、睡眠呼吸障碍）数据不足，难以全面评估睡眠质量。',
    ],
  },
  evidence_json: {
    request_id: '3e3e56f1',
    request_status: 'success',
    evidence: {
      E1: { found: true, dimension: 'overall', window: '7', period_start: '2026-12-10', period_end: '2026-12-16' },
    },
    tool_calls: [],
    validation: { output_schema: 'passed', numeric_grounding: 'passed', safety: 'passed' },
  },
}

/* Insight #12: a request that failed, so there is no answer at all. */
const failed: HealthInsightDetail = {
  ...weekly,
  id: 12,
  status: 'failed',
  text: null,
  error_message: 'AI 返回内容未通过格式/证据校验，未予采用；非 AI 趋势分析仍可使用。',
  structured_answer: null,
  evidence_json: {
    request_id: 'req-2',
    request_status: 'failed',
    error_code: 'ai_invalid_output',
    evidence: { E1: { found: true }, E2: { found: true } },
    tool_calls: [],
  },
}

describe('the answer, laid out', () => {
  it('leads with the one conclusion', () => {
    const view = insightView(weekly)
    expect(view.answered).toBe(true)
    expect(view.conclusion?.text).toBe(weekly.structured_answer!.summary.text)
    expect(view.conclusion?.evidenceIds).toEqual(['E1'])
  })

  it('shows a few key findings and keeps the rest', () => {
    const view = insightView(weekly)
    expect(view.findings).toHaveLength(KEY_FINDINGS)
    expect(view.moreFindings).toHaveLength(1)
    /* the four observations are all still there, in the backend's order */
    expect([...view.findings, ...view.moreFindings].map((p) => p.text)).toEqual(
      weekly.structured_answer!.observations.map((c) => c.text),
    )
  })

  it('keeps the model reading separate from the observations', () => {
    const view = insightView(weekly)
    expect(view.reading.map((p) => p.text)).toEqual(weekly.structured_answer!.interpretation.map((c) => c.text))
    /* a possibility stays a possibility: the words are the backend's */
    expect(view.reading[0]?.text).toContain('可能')
    for (const point of view.reading) expect(view.findings.some((f) => f.text === point.text)).toBe(false)
  })

  it('keeps advice and gaps as the backend wrote them', () => {
    const view = insightView(weekly)
    expect(view.advice).toEqual(weekly.structured_answer!.suggestions.map((c) => c.text))
    expect(view.gaps).toEqual(weekly.structured_answer!.data_gaps)
  })

  it('prints every sentence the backend wrote, once, and no sentence twice', () => {
    const view = insightView(weekly)
    const backend = sentencesOf(weekly)
    const shown = shownSentences(view)
    expect(shown).toEqual(backend)
    expect(new Set(shown).size).toBe(shown.length)
  })

  it('does not show the same sentence as both a finding and a reading', () => {
    const view = insightView(weekly)
    const all = [...view.findings, ...view.moreFindings, ...view.reading].map((p) => p.text)
    expect(new Set(all).size).toBe(all.length)
  })

  it('lifts the closing notes out of the text, which exist nowhere else', () => {
    const view = insightView(weekly)
    expect(view.notes).toEqual([
      '以上内容由 AI 生成，是否成立请自行判断。',
      '本内容基于后端结构化统计并由 AI 辅助生成，仅用于个人健康数据回顾，不构成医疗建议；如持续不适，请咨询专业人士。',
    ])
    /* and not one of them is a claim printed again */
    for (const note of view.notes) expect(sentencesOf(weekly).some((s) => s === note)).toBe(false)
  })

  it('keeps the full rendered text for the reader who wants it', () => {
    expect(insightView(weekly).fullText).toBe(weekly.text)
  })

  it('names the evidence the answer cites', () => {
    expect(insightView(weekly).evidenceIds).toEqual(['E1'])
  })

  it('repeats no date range, because every piece of evidence covers the same days', () => {
    expect(insightView(weekly).evidencePeriods).toEqual({})
  })
})

describe('an evidence entry covering other days', () => {
  it('is named, so a claim is never dated by the wrong range', () => {
    const other: HealthInsightDetail = {
      ...weekly,
      evidence_json: {
        ...weekly.evidence_json,
        evidence: { E1: { found: true, window: '7', period_start: '2026-12-10', period_end: '2026-12-16' }, E2: { found: true, window: '30', period_start: '2026-11-17', period_end: '2026-12-16' } },
      },
    }
    expect(insightView(other).evidencePeriods).toEqual({ E2: '2026-11-17 — 2026-12-16' })
  })

  it('is not named when it has no period of its own', () => {
    const bare: HealthInsightDetail = { ...weekly, evidence_json: { ...weekly.evidence_json, evidence: { E1: { found: false } } } }
    expect(insightView(bare).evidencePeriods).toEqual({})
  })
})

describe('a request that produced no answer', () => {
  it('is not dressed up as one', () => {
    const view = insightView(failed)
    expect(view.answered).toBe(false)
    expect(view.conclusion).toBeNull()
    expect(view.findings).toEqual([])
    expect(view.reading).toEqual([])
    expect(view.advice).toEqual([])
    expect(view.gaps).toEqual([])
    expect(view.fullText).toBeNull()
    /* the evidence it did collect is still named: the audit is kept */
    expect(view.evidenceIds).toEqual(['E1', 'E2'])
  })
})

describe('closing notes', () => {
  it('is empty for a text with no notes', () => {
    expect(closingNotes('摘要\n心率在基线内。', { summary: { text: '心率在基线内。', evidence_ids: ['E1'] }, observations: [], interpretation: [], suggestions: [], data_gaps: [] })).toEqual([])
  })

  it('does not mistake a heading for a note', () => {
    const answer: AiAnswer = {
      summary: { text: '结论。', evidence_ids: [] },
      observations: [{ text: '观察。', evidence_ids: [] }],
      interpretation: [],
      suggestions: [],
      data_gaps: [],
    }
    const text = '摘要\n结论。\n\n观察到的数据\n- 观察。\n'
    expect(closingNotes(text, answer)).toEqual([])
  })

  it('ignores a line that is a claim printed with its citation', () => {
    const answer: AiAnswer = {
      summary: { text: '心率稳定。', evidence_ids: ['E1', 'E2'] },
      observations: [],
      interpretation: [],
      suggestions: [],
      data_gaps: [],
    }
    expect(closingNotes('摘要\n心率稳定。 [E1][E2]\n', answer)).toEqual([])
  })

  it('is empty when there is no text at all', () => {
    expect(closingNotes(null, null)).toEqual([])
    expect(closingNotes('', null)).toEqual([])
  })
})
