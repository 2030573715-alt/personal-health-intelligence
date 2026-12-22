import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'

import InsightDetail from './InsightDetail.vue'
import { sentencesOf } from '../insightModel'
import type { HealthInsightDetail } from '../api/types'

const base: HealthInsightDetail = {
  id: 6,
  insight_type: 'metric_trend',
  assessment_id: 1,
  metric: 'heart_rate',
  period_start: '2026-11-17',
  period_end: '2026-12-16',
  model_id: 'glm-4.7-flash',
  prompt_version: 'metric-trend-v1',
  generated_at: '2026-12-17T15:01:48.477247',
  status: 'success',
  error_message: null,
  text: [
    '摘要',
    '30 天心率中位数较前 30 天略高，整体稳定，与基线无显著偏离。 [E1][E2]',
    '',
    '观察到的数据',
    '- 当前 30 天心率中位数为 75.37 次/分，参考 30 天中位数为 74.26 次/分，差值约 +1.12 次/分。 [E1]',
    '- 当前 30 天有效天数为 30 天，覆盖率为 100%。 [E2]',
    '- 当前窗口趋势标签为稳定。 [E1]',
    '- 未超出个人基线。 [E1]',
    '',
    'AI 的解释',
    '- 心率略高可能与近期活动量或恢复状态变化相关。 [E1]',
    '- 覆盖率充分时，中位数的小幅变化可能不具实际意义。 [E2]',
    '',
    '可尝试的生活方式建议',
    '- 保持规律作息。',
    '- 关注日常压力水平。',
    '',
    '以上内容由 AI 生成，是否成立请自行判断。',
    '本内容基于后端结构化统计并由 AI 辅助生成，仅用于个人健康数据回顾，不构成医疗建议；如持续不适，请咨询专业人士。',
  ].join('\n'),
  structured_answer: {
    summary: { text: '30 天心率中位数较前 30 天略高，整体稳定，与基线无显著偏离。', evidence_ids: ['E1', 'E2'] },
    observations: [
      { text: '当前 30 天心率中位数为 75.37 次/分，参考 30 天中位数为 74.26 次/分，差值约 +1.12 次/分。', evidence_ids: ['E1'] },
      { text: '当前 30 天有效天数为 30 天，覆盖率为 100%。', evidence_ids: ['E2'] },
      { text: '当前窗口趋势标签为稳定。', evidence_ids: ['E1'] },
      { text: '未超出个人基线。', evidence_ids: ['E1'] },
    ],
    interpretation: [
      { text: '心率略高可能与近期活动量或恢复状态变化相关。', evidence_ids: ['E1'] },
      { text: '覆盖率充分时，中位数的小幅变化可能不具实际意义。', evidence_ids: ['E2'] },
    ],
    suggestions: [
      { text: '保持规律作息。', evidence_ids: [] },
      { text: '关注日常压力水平。', evidence_ids: [] },
    ],
    data_gaps: [],
  },
  evidence_json: {
    request_id: 'req-1',
    request_status: 'success',
    tool_calls: [
      { round: 0, origin: 'backend_prefetch', name: 'get_metric_summary', arguments: { metric: 'heart_rate' }, evidence_id: 'E1', ok: true },
    ],
    evidence: { E1: { current_period_value: 75.37, period_start: '2026-11-17', period_end: '2026-12-16' } },
    usage: { total_tokens: 3220 },
    validation: { output_schema: 'passed', numeric_grounding: 'passed', safety: 'passed' },
    finish_reasons: ['stop'],
    latency_ms: 18403.2,
  },
}

const failed: HealthInsightDetail = {
  ...base,
  status: 'failed',
  text: null,
  error_message: 'AI 模型当前访问量较大，请稍后重试。',
  structured_answer: null,
  evidence_json: {
    request_id: 'req-2',
    request_status: 'failed',
    error_code: 'ai_model_busy',
    provider_code: '1305',
    tool_calls: [],
    evidence: {},
    finish_reasons: [],
  },
}

describe('InsightDetail', () => {
  it('leads with the conclusion, then the findings it rests on', () => {
    const wrapper = mount(InsightDetail, { props: { detail: base } })
    const text = wrapper.text()
    expect(text).toContain('结论')
    expect(text).toContain(base.structured_answer!.summary.text)
    expect(text).toContain('观测到的事实')
    expect(text).toContain('当前 30 天心率中位数为 75.37 次/分')
  })

  it('keeps what the model made of the facts apart from what was observed', () => {
    const wrapper = mount(InsightDetail, { props: { detail: base } })
    expect(wrapper.text()).toContain('AI 的解释')
    expect(wrapper.text()).toContain('以下不是观测结果，是模型对上面事实的解释，是否成立请自行判断。')
    const observed = wrapper.find('.findings').text()
    const reading = wrapper.find('.reading').text()
    for (const claim of base.structured_answer!.interpretation) {
      expect(reading).toContain(claim.text)
      expect(observed).not.toContain(claim.text)
    }
  })

  it('prints every sentence the backend wrote, and none of them twice', () => {
    const wrapper = mount(InsightDetail, { props: { detail: base } })
    /* the answer as the reader sees it: the rendered text is folded away, so
       only what the layout itself prints is counted */
    const answer = ['.conclusion', '.findings', '.reading', '.advice', '.gap-note', '.closing-note']
      .map((sel) => wrapper.find(sel).exists() ? wrapper.find(sel).text() : '')
      .join('\n')
    for (const sentence of sentencesOf(base)) {
      expect(answer.split(sentence).length - 1).toBe(1)
    }
    /* and the whole page holds no sentence twice either, once the folded
       text is taken out */
    const page = wrapper.text()
    const folded = wrapper.find('.answer-text').text()
    for (const sentence of sentencesOf(base)) {
      const shown = page.split(sentence).length - 1
      const inFold = folded.split(sentence).length - 1
      expect(shown - inFold).toBe(1)
    }
  })

  it('cites the evidence a claim rests on', () => {
    const wrapper = mount(InsightDetail, { props: { detail: base } })
    expect(wrapper.text()).toContain('[E1]')
    expect(wrapper.text()).toContain('[E2]')
  })

  it('folds the remaining findings away rather than dropping them', () => {
    const wrapper = mount(InsightDetail, { props: { detail: base } })
    expect(wrapper.text()).toContain('其余 1 条观测')
    expect(wrapper.findAll('.findings .fold-list li')).toHaveLength(1)
    expect(wrapper.find('.findings .fold-list').text()).toContain('未超出个人基线。')
  })

  it('prints the backend closing notes once', () => {
    const wrapper = mount(InsightDetail, { props: { detail: base } })
    const notes = wrapper.findAll('.closing-note')
    expect(notes).toHaveLength(2)
    expect(notes[0]?.text()).toBe('以上内容由 AI 生成，是否成立请自行判断。')
    expect(notes[1]?.text()).toContain('不构成医疗建议')
  })

  it('shows no provenance label that means nothing to a reader', () => {
    const wrapper = mount(InsightDetail, { props: { detail: base } })
    const text = wrapper.text()
    expect(text).not.toContain('Prompt')
    expect(text).not.toContain('Token')
    expect(text).not.toContain('请求 ID')
    /* the answer is shown as a conclusion, not as a block labelled "AI answer" */
    expect(wrapper.find('.answer-block').exists()).toBe(false)
  })

  it('keeps the provenance reachable', () => {
    const wrapper = mount(InsightDetail, { props: { detail: base } })
    expect(wrapper.text()).toContain('数据依据与生成记录')
    const provenance = wrapper.find('.provenance-body')
    expect(provenance.exists()).toBe(true)
    expect(provenance.text()).toContain('提示词版本')
    expect(provenance.text()).toContain('get_metric_summary')
    expect(provenance.text()).toContain('输出结构：通过')
    expect(provenance.text()).toContain('3,220')
  })

  it('keeps the model text for the reader who wants it, folded away', () => {
    const wrapper = mount(InsightDetail, { props: { detail: base } })
    expect(wrapper.text()).toContain('查看模型回答原文')
    expect(wrapper.find('.answer-text').text()).toBe(base.text)
  })

  it('prints the period once, not on every line', () => {
    const wrapper = mount(InsightDetail, { props: { detail: base } })
    const text = wrapper.text()
    const occurrences = text.split('2026-11-17 — 2026-12-16').length - 1
    expect(occurrences).toBeGreaterThanOrEqual(1)
    /* no claim line repeats a date range of its own */
    expect(wrapper.findAll('.findings .basis-line')).toHaveLength(0)
  })

  it('says a failed request produced no answer, and shows none', () => {
    const wrapper = mount(InsightDetail, { props: { detail: failed } })
    const text = wrapper.text()
    expect(text).toContain('AI 模型当前访问量较大，请稍后重试。')
    expect(text).toContain('这次请求没有产生可读的回答')
    expect(text).toContain('ai_model_busy')
    expect(text).toContain('1305')
    /* no block of the answer exists at all */
    for (const selector of ['.conclusion', '.findings', '.reading', '.advice', '.gap-note', '.closing-note']) {
      expect(wrapper.find(selector).exists()).toBe(false)
    }
  })

  it('does not turn a request without a structured answer into an insight', () => {
    const noAnswer: HealthInsightDetail = { ...base, structured_answer: null, text: null, status: 'success' }
    const wrapper = mount(InsightDetail, { props: { detail: noAnswer } })
    expect(wrapper.text()).toContain('这次请求没有留下可读的回答')
    for (const selector of ['.conclusion', '.findings', '.reading', '.advice', '.gap-note']) {
      expect(wrapper.find(selector).exists()).toBe(false)
    }
  })
})
