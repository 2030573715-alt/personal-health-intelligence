import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'

import HealthFlower from './HealthFlower.vue'
import type { V3Dimension } from '../api/v3'

const dims: V3Dimension[] = [
  { dimension_key: 'recovery', label: '基础生命体征与恢复', short_label: '恢复', description: '', weight: 0.4, score: 65.42, rating: '一般', status: 'sufficient', factor_weight_coverage: 0.75, data_coverage: 0.98, valid_factor_count: 5, missing_factor_count: 0, summary: '恢复维度摘要' },
  { dimension_key: 'exercise', label: '运动与体能', short_label: '运动', description: '', weight: 0.3, score: 81.26, rating: '比较健康', status: 'partial', factor_weight_coverage: 0.64, data_coverage: 1, valid_factor_count: 4, missing_factor_count: 1, summary: '运动维度摘要' },
  { dimension_key: 'behavior', label: '日常行为与生活环境', short_label: '行为', description: '', weight: 0.2, score: 62.53, rating: '一般', status: 'sufficient', factor_weight_coverage: 0.78, data_coverage: 0.99, valid_factor_count: 4, missing_factor_count: 0, summary: '行为维度摘要' },
  { dimension_key: 'stress', label: '心理与压力状态', short_label: '压力', description: '', weight: 0.1, score: null, rating: null, status: 'insufficient_data', factor_weight_coverage: 0, data_coverage: 0, valid_factor_count: 0, missing_factor_count: 3, summary: '压力维度数据不足' },
]

describe('HealthFlower', () => {
  it('draws four accessible petals, uses text and gray hatch for insufficient data, and centres the overall score', () => {
    const wrapper = mount(HealthFlower, { props: { dimensions: dims, overallScore: 68.99, overallRating: '一般', overallStatus: 'sufficient' } })
    const buttons = wrapper.findAll('[role="button"]')
    expect(buttons).toHaveLength(4)
    expect(wrapper.text()).toContain('69.0')
    expect(wrapper.text()).toContain('恢复')
    expect(wrapper.text()).toContain('数据不足')
    expect(wrapper.find('svg').attributes('aria-label')).toBe('四瓣花健康总览')
    expect(wrapper.findAll('path.petal-shape')[3]?.attributes('fill')).toContain('flower-insufficient')
    expect(buttons[0]?.attributes('aria-label')).toContain('65.4 分')
  })

  it('emits select on click and keyboard activation, not hover-only', async () => {
    const wrapper = mount(HealthFlower, { props: { dimensions: dims, overallScore: 68.99, overallRating: '一般', overallStatus: 'sufficient' } })
    await wrapper.findAll('[role="button"]')[0]?.trigger('click')
    expect(wrapper.emitted('select')?.[0]).toEqual(['recovery'])
    await wrapper.findAll('[role="button"]')[1]?.trigger('keydown', { key: 'Enter' })
    expect(wrapper.emitted('select')?.[1]).toEqual(['exercise'])
    await wrapper.findAll('[role="button"]')[2]?.trigger('mouseenter')
    expect(wrapper.find('.flower-tooltip').text()).toContain('日常行为与生活环境')
  })
})
