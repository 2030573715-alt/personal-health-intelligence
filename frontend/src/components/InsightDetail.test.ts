import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'

import InsightDetail from './InsightDetail.vue'
import type { HealthInsightDetail } from '../api/types'

const base = {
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
  text: '摘要\n心率在个人基线内。',
  error_message: null,
  structured_answer: {
    summary: { text: '心率在个人基线内。', evidence_ids: ['E1'] },
    observations: [{ text: '当前 30 天中位数 75.37。', evidence_ids: ['E1'] }],
    interpretation: [],
    suggestions: [{ text: '保持规律作息。', evidence_ids: [] }],
    data_gaps: ['部分指标数据不足。'],
  },
  evidence_json: {
    request_id: 'req-1',
    request_status: 'success',
    tool_calls: [
      { round: 0, origin: 'backend_prefetch', name: 'get_metric_summary', arguments: { metric: 'heart_rate' }, evidence_id: 'E1', ok: true },
    ],
    evidence: { E1: { current_period_value: 75.37 } },
    usage: { total_tokens: 3220 },
    validation: { output_schema: 'passed', numeric_grounding: 'passed', safety: 'passed', data_gaps_required: true },
    finish_reasons: ['stop'],
    latency_ms: 18403.2,
  },
} satisfies HealthInsightDetail

describe('InsightDetail', () => {
  it('shows the answer, model metadata, citations and data basis', () => {
    const wrapper = mount(InsightDetail, { props: { detail: base } })
    expect(wrapper.text()).toContain('指标趋势解读')
    expect(wrapper.text()).toContain('glm-4.7-flash')
    expect(wrapper.text()).toContain('metric-trend-v1')
    expect(wrapper.text()).toContain('当前 30 天中位数 75.37')
    expect(wrapper.text()).toContain('证据 E1')
    expect(wrapper.text()).toContain('get_metric_summary')
    expect(wrapper.text()).toContain('输出结构：通过')
    expect(wrapper.text()).toContain('部分指标数据不足。')
    expect(wrapper.text()).toContain('3,220')
  })

  it('shows model failure details and audit rather than a stale answer', () => {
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
    const wrapper = mount(InsightDetail, { props: { detail: failed } })
    expect(wrapper.text()).toContain('模型当前访问量较大')
    expect(wrapper.text()).toContain('ai_model_busy')
    expect(wrapper.text()).toContain('1305')
    expect(wrapper.text()).toContain('请求 ID：req-2')
    expect(wrapper.text()).not.toContain('AI 回答')
  })
})
