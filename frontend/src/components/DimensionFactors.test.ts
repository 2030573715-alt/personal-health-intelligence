import { flushPromises, mount } from '@vue/test-utils'
import { afterEach, describe, expect, it, vi } from 'vitest'

import DimensionFactors from './DimensionFactors.vue'
import { resetDimensionCache } from '../composables/useDimensionDetail'
import * as v3 from '../api/v3'
import type { V3DimensionDetail, V3Factor } from '../api/v3'

function factor(over: Partial<V3Factor> = {}): V3Factor {
  return {
    factor_key: 'steps', factor_name: '步数', dimension_key: 'exercise', weight: 3, unit: 'count',
    method: 'personal_baseline', direction: 'higher_is_better', metric: 'steps', value_source: null,
    sources: null, score: 7.75, rating: '比较健康', current_value: 7801.332, baseline: {},
    anchors: {}, coverage: { valid_days: 30, expected_days: 30, ratio: 1 }, comparison: null,
    included_in_dimension: true, exclusion_reason: null, explanation_code: null,
    explanation: { summary: '步数解释' }, basis: '', rule_version: 'factor-rules-3.0.0',
    algorithm_version: '3.0.0', ...over,
  }
}

const scored = [
  factor(),
  factor({ factor_key: 'exercise_time', factor_name: '锻炼时间', weight: 3, score: 9.21, metric: 'exercise_time', unit: 'min', current_value: 21.5 }),
  factor({ factor_key: 'active_energy', factor_name: '活动能量', weight: 2, score: 8.05, metric: 'active_energy', unit: 'kcal', current_value: 399.226 }),
]
const unscored = [
  factor({ factor_key: 'workout_count', factor_name: '运动频率', weight: 2, score: null, rating: null, included_in_dimension: false, exclusion_reason: 'no_valid_data', current_value: null, metric: 'workout_count' }),
  factor({ factor_key: 'heart_rate_intensity', factor_name: '心率区间/运动强度', weight: 2, score: null, rating: null, included_in_dimension: false, exclusion_reason: 'display_only_rule_not_verified', current_value: null, metric: null }),
]

const general = '评分用于个人长期观察与信息组织，不是临床量表、医学诊断或疾病预测。'
const own = '本维度为压力相关生理/行为信号的辅助推断，不是直接心理测量。'

function detail(over: Partial<V3DimensionDetail> = {}): V3DimensionDetail {
  return {
    evaluation: {
      run_id: 1, evaluation_date: '2026-12-16', period_start: '2026-11-17', period_end: '2026-12-16',
      algorithm_version: '3.0.0', rule_version: 'factor-rules-3.0.0', overall_score: 68.99,
      overall_rating: '一般', overall_status: 'sufficient', valid_dimension_count: 4,
      valid_dimension_weight: 1, data_coverage: 0.99, headline_base: '', created_at: '',
      missing_dimensions: [], caveats: [general],
    },
    dimension: {
      dimension_key: 'exercise', label: '运动与体能', short_label: '运动', description: '', weight: 0.3,
      score: 81.26, rating: '比较健康', status: 'partial', factor_weight_coverage: 0.64, data_coverage: 1,
      valid_factor_count: 3, missing_factor_count: 1, summary: '', caveats: [general],
    },
    factors: [...scored, ...unscored],
    caveats: [general],
    ...over,
  }
}

afterEach(() => {
  vi.restoreAllMocks()
  /* the dimension reader caches for the whole visit, and a test is not a visit */
  resetDimensionCache()
})

describe('DimensionFactors', () => {
  it('shows the three heaviest scored factors and hides the rest behind one control', async () => {
    vi.spyOn(v3, 'fetchV3Dimension').mockResolvedValue(detail())
    const wrapper = mount(DimensionFactors, { props: { dimensionKey: 'exercise' } })
    await flushPromises()

    const names = wrapper.findAll('.factor-name').map((n) => n.text())
    expect(names).toEqual(['步数', '锻炼时间', '活动能量'])
    expect(wrapper.findAll('.factor-score strong').map((s) => s.text())).toEqual(['7.8', '9.2', '8.1'])

    const more = wrapper.findAll('button.btn').at(-1)
    expect(more?.text()).toContain('查看全部 5 个因子')
    await more?.trigger('click')

    // expanding adds the two that did not score, each saying why
    expect(wrapper.findAll('.factor-name').map((n) => n.text())).toEqual([
      '步数', '锻炼时间', '活动能量', '运动频率', '心率区间/运动强度',
    ])
    const states = wrapper.findAll('.factor-state').map((s) => s.text())
    expect(states.at(-2)).toBe('当前窗口没有有效数据')
    expect(states.at(-1)).toBe('规则未通过校验，仅展示')
  })

  it('keeps the backend order among factors of equal weight', async () => {
    // the same two factors, scores swapped: the list must not reshuffle
    const a = factor({ factor_key: 'a', factor_name: '甲', score: 9.9, weight: 3 })
    const b = factor({ factor_key: 'b', factor_name: '乙', score: 1.1, weight: 3 })
    vi.spyOn(v3, 'fetchV3Dimension').mockResolvedValue(detail({ factors: [a, b] }))
    const first = mount(DimensionFactors, { props: { dimensionKey: 'exercise' } })
    await flushPromises()
    expect(first.findAll('.factor-name').map((n) => n.text())).toEqual(['甲', '乙'])
    first.unmount()

    vi.spyOn(v3, 'fetchV3Dimension').mockResolvedValue(detail({ factors: [{ ...a, score: 1.1 }, { ...b, score: 9.9 }] }))
    const second = mount(DimensionFactors, { props: { dimensionKey: 'exercise' } })
    await flushPromises()
    expect(second.findAll('.factor-name').map((n) => n.text())).toEqual(['甲', '乙'])
  })

  it('fetches each dimension once and switches straight to a cached one', async () => {
    const spy = vi.spyOn(v3, 'fetchV3Dimension').mockImplementation(async (key) =>
      detail({ dimension: { ...detail().dimension, dimension_key: key } }),
    )
    const wrapper = mount(DimensionFactors, { props: { dimensionKey: 'exercise' } })
    await flushPromises()
    await wrapper.setProps({ dimensionKey: 'stress' })
    await flushPromises()
    await wrapper.setProps({ dimensionKey: 'exercise' })
    await flushPromises()

    expect(spy.mock.calls.map((c) => c[0])).toEqual(['exercise', 'stress'])
  })

  it('still shows three factors when none of them could be scored', async () => {
    const none = [0, 1, 2, 3].map((i) =>
      factor({
        factor_key: `f${i}`, factor_name: `因子${i}`, score: null, rating: null,
        included_in_dimension: false, exclusion_reason: 'no_valid_data', current_value: null,
      }),
    )
    vi.spyOn(v3, 'fetchV3Dimension').mockResolvedValue(detail({ factors: none }))
    const wrapper = mount(DimensionFactors, { props: { dimensionKey: 'exercise' } })
    await flushPromises()

    expect(wrapper.findAll('.factor-name').map((n) => n.text())).toEqual(['因子0', '因子1', '因子2'])
    expect(wrapper.findAll('.factor-unscored').map((n) => n.text())).toEqual(['未评分', '未评分', '未评分'])
    expect(wrapper.findAll('.factor-state').map((s) => s.text())).toEqual([
      '当前窗口没有有效数据', '当前窗口没有有效数据', '当前窗口没有有效数据',
    ])
    // no figure anywhere: a factor without data never shows a zero
    expect(wrapper.findAll('.factor-score').length).toBe(0)
    expect(wrapper.text()).not.toMatch(/0\.0/)
  })

  it('says so when the request fails, and shows nothing invented', async () => {
    vi.spyOn(v3, 'fetchV3Dimension').mockRejectedValue(new Error('后端不可用'))
    const wrapper = mount(DimensionFactors, { props: { dimensionKey: 'recovery' } })
    await flushPromises()

    expect(wrapper.find('[role="alert"]').text()).toContain('后端不可用')
    expect(wrapper.findAll('.factor').length).toBe(0)
  })

  it('shows only the caveats that belong to this dimension', async () => {
    vi.spyOn(v3, 'fetchV3Dimension').mockResolvedValue(
      detail({
        dimension: { ...detail().dimension, dimension_key: 'stress', caveats: [general, own] },
        caveats: [general, own],
      }),
    )
    const wrapper = mount(DimensionFactors, { props: { dimensionKey: 'stress' } })
    await flushPromises()

    const notices = wrapper.findAll('.notice-warning').map((n) => n.text())
    expect(notices).toEqual([own])
  })

  it('does not print a composite factor\'s value twice', async () => {
    // a composite factor's current value is its own score, in the unit "分"
    const composite = factor({
      factor_key: 'stress_autonomic', factor_name: 'HRV + 静息心率组合',
      method: 'inferred_composite', score: 4.62, current_value: 4.62, unit: '分', metric: null,
      sources: ['hrv_sdnn', 'resting_heart_rate'],
    })
    const measured = factor({ factor_key: 'hrv_sdnn', factor_name: 'HRV', current_value: 39.79706, unit: 'ms' })
    vi.spyOn(v3, 'fetchV3Dimension').mockResolvedValue(detail({ factors: [composite, measured] }))
    const wrapper = mount(DimensionFactors, { props: { dimensionKey: 'stress' } })
    await flushPromises()

    const cards = wrapper.findAll('.factor')
    expect(cards[0]?.find('.factor-score strong').text()).toBe('4.6')
    expect(cards[0]?.find('.factor-value').exists()).toBe(false)
    // a measured factor still shows what was measured
    expect(cards[1]?.find('.factor-value').text()).toContain('39.8')
  })

  it('opens the metric page for a factor that has one, and the factor page otherwise', async () => {
    vi.spyOn(v3, 'fetchV3Dimension').mockResolvedValue(detail())
    const wrapper = mount(DimensionFactors, { props: { dimensionKey: 'exercise' } })
    await flushPromises()

    await wrapper.findAll('.factor')[0]?.trigger('click')
    expect(window.location.hash).toContain('#/metric/steps')

    await wrapper.findAll('button.btn').at(-1)?.trigger('click')
    const composite = wrapper.findAll('.factor').find((f) => f.text().includes('心率区间/运动强度'))
    await composite?.trigger('click')
    expect(window.location.hash).toContain('#/factor/exercise/heart_rate_intensity')
  })
})
