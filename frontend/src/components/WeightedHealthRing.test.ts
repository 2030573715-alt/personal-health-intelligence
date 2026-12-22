import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'

import WeightedHealthRing from './WeightedHealthRing.vue'
import type { V3Dimension } from '../api/v3'

function dimension(over: Partial<V3Dimension> = {}): V3Dimension {
  return {
    dimension_key: 'recovery', label: '基础生命体征与恢复', short_label: '恢复', description: '',
    weight: 0.4, score: 65.42, rating: '一般', status: 'sufficient', factor_weight_coverage: 0.75,
    data_coverage: 0.99, valid_factor_count: 5, missing_factor_count: 3, summary: '', ...over,
  }
}

const DIMENSIONS: V3Dimension[] = [
  dimension(),
  dimension({ dimension_key: 'exercise', label: '运动与体能', short_label: '运动', weight: 0.3, score: 81.26, rating: '比较健康' }),
  dimension({ dimension_key: 'behavior', label: '日常行为与生活环境', short_label: '行为', weight: 0.2, score: 62.53, rating: '一般' }),
  dimension({ dimension_key: 'stress', label: '心理与压力状态', short_label: '压力', weight: 0.1, score: 59.39, rating: '一般' }),
]

function ring(over: Record<string, unknown> = {}) {
  return mount(WeightedHealthRing, {
    props: { dimensions: DIMENSIONS, overallScore: 68.99, selected: null, turn: 0, shift: 220, ringWidth: 400, ...over },
  })
}

describe('WeightedHealthRing', () => {
  it('draws one segment per dimension, named with its weight and score', () => {
    const wrapper = ring()
    expect(wrapper.findAll('.ring-shape')).toHaveLength(4)
    expect(wrapper.findAll('.ring-hit').map((p) => p.attributes('aria-label'))).toEqual([
      '基础生命体征与恢复，权重 40%，65.4 分',
      '运动与体能，权重 30%，81.3 分',
      '日常行为与生活环境，权重 20%，62.5 分',
      '心理与压力状态，权重 10%，59.4 分',
    ])
    // the hit area is a separate, larger path: what the pointer is offered is
    // bigger than what is drawn
    expect(wrapper.findAll('.ring-hit').map((p) => p.attributes('role'))).toEqual(['button', 'button', 'button', 'button'])
    expect(wrapper.findAll('.ring-hit').every((p) => p.attributes('tabindex') === '0')).toBe(true)
  })

  it('shows the overall score once, in the middle, and each dimension on its own key', () => {
    const wrapper = ring()
    expect(wrapper.find('.ring-figure').attributes('aria-label')).toBe('总分 69.0')
    expect(wrapper.find('.ring-name').text()).toBe('总分')
    expect(wrapper.findAll('.ring-key').map((k) => k.text())).toEqual(['恢复65.4', '运动81.3', '行为62.5', '压力59.4'])
    // nowhere else on the ring
    expect(wrapper.text().match(/69\.0/g)).toHaveLength(1)
  })

  it('keeps the rating out of the ring: it is the headline\'s word', () => {
    const wrapper = ring()
    expect(wrapper.text()).not.toContain('一般')
    expect(wrapper.text()).not.toContain('比较健康')
  })

  it('never rebuilds a path: picking only moves the ring', async () => {
    const wrapper = ring()
    const before = wrapper.findAll('.ring-shape').map((p) => p.attributes('d'))
    await wrapper.setProps({ selected: 'exercise', turn: -108 })
    expect(wrapper.findAll('.ring-shape').map((p) => p.attributes('d'))).toEqual(before)
  })

  it('turns the drawing and slides the whole ring, keys included', async () => {
    const wrapper = ring({ selected: 'exercise', turn: -108 })
    expect(wrapper.find('.ring-turn').attributes('style')).toContain('rotate(-108deg)')
    expect(wrapper.find('.ring').attributes('style')).toContain('translateX(-220px)')
    // the figure in the middle does not turn with the drawing
    expect(wrapper.find('.ring-centre').attributes('style')).toBeUndefined()
  })

  it('hands the middle over to the picked dimension, and its key stops repeating it', async () => {
    const wrapper = ring({ selected: 'exercise', turn: -108 })
    expect(wrapper.find('.ring-figure').attributes('aria-label')).toBe('运动与体能 81.3')
    expect(wrapper.find('.ring-name').text()).toBe('运动')
    expect(wrapper.findAll('.ring-key').map((k) => k.text())).toEqual(['恢复65.4', '运动', '行为62.5', '压力59.4'])
    // 81.3 is on the page once
    expect(wrapper.text().match(/81\.3/g)).toHaveLength(1)
  })

  it('says so through semantics, not colour alone', async () => {
    const wrapper = ring({ selected: 'exercise', turn: -108 })
    const hits = wrapper.findAll('.ring-hit')
    expect(hits.map((p) => p.attributes('aria-pressed'))).toEqual(['false', 'true', 'false', 'false'])
    const segments = wrapper.findAll('.ring-segment')
    expect(segments[1]?.classes()).toContain('is-picked')
    expect([0, 2, 3].every((i) => segments[i]?.classes().includes('is-dim'))).toBe(true)
    expect(wrapper.findAll('.ring-key').map((k) => k.attributes('aria-checked'))).toEqual(['false', 'true', 'false', 'false'])
  })

  it('shows a dimension without a score as no data, never as a zero', () => {
    const dimensions = DIMENSIONS.map((d) => (d.dimension_key === 'stress' ? { ...d, score: null, rating: null, status: 'insufficient_data' } : d))
    const wrapper = ring({ dimensions })
    expect(wrapper.findAll('.ring-key')[3]?.text()).toBe('压力—')
    expect(wrapper.findAll('.ring-segment')[3]?.classes()).toContain('is-empty')
    expect(wrapper.text()).not.toContain('0.0')

    const picked = ring({ dimensions, selected: 'stress', turn: 108 })
    expect(picked.find('.ring-figure').attributes('aria-label')).toBe('心理与压力状态 数据不足')
  })

  it('asks the page to pick, to switch and to settle back', async () => {
    const wrapper = ring()
    await wrapper.findAll('.ring-hit')[1]?.trigger('pointerdown')
    expect(wrapper.emitted('update:selected')).toEqual([['exercise']])

    // the same segment again is the way back
    await wrapper.setProps({ selected: 'exercise', turn: -108 })
    await wrapper.findAll('.ring-hit')[1]?.trigger('pointerdown')
    expect(wrapper.emitted('update:selected')?.at(-1)).toEqual([null])

    // the ring's own background: the hole, or the air between segments
    await wrapper.find('.ring-stage').trigger('pointerdown')
    expect(wrapper.emitted('update:selected')?.at(-1)).toEqual([null])
  })

  it('does not ask for anything when nothing is picked and the background is clicked', async () => {
    const wrapper = ring()
    await wrapper.find('.ring-stage').trigger('pointerdown')
    expect(wrapper.emitted('update:selected')).toBeUndefined()
  })

  it('answers Enter and Space on a focused segment, and nothing else', async () => {
    const wrapper = ring()
    const hit = wrapper.findAll('.ring-hit')[0]
    await hit?.trigger('keydown', { key: 'Enter' })
    await hit?.trigger('keydown', { key: ' ' })
    await hit?.trigger('keydown', { key: 'a' })
    expect(wrapper.emitted('update:selected')).toEqual([['recovery'], ['recovery']])
  })

  it('picks from the keys under the ring too', async () => {
    const wrapper = ring()
    await wrapper.findAll('.ring-key')[3]?.trigger('click')
    expect(wrapper.emitted('update:selected')).toEqual([['stress']])
  })

  it('treats a key it does not know as no selection', () => {
    const wrapper = ring({ selected: 'nonsense' as never })
    expect(wrapper.findAll('.ring-hit').every((p) => p.attributes('aria-pressed') === 'false')).toBe(true)
    expect(wrapper.find('.ring-name').text()).toBe('总分')
  })

  it('carries whatever is put under it along with the slide', () => {
    const wrapper = mount(WeightedHealthRing, {
      props: { dimensions: DIMENSIONS, overallScore: 68.99, selected: null, turn: 0, shift: 220, ringWidth: 400 },
      slots: { foot: '<p class="under">数据截至 2026-12-16</p>' },
    })
    expect(wrapper.find('.ring > .under').exists()).toBe(true)
  })
})
