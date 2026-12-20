import { mount, type VueWrapper } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import ScoreDonut from './ScoreDonut.vue'
import type { V3Dimension } from '../api/v3'

const dims: V3Dimension[] = [
  { dimension_key: 'recovery', label: '基础生命体征与恢复', short_label: '恢复', description: '', weight: 0.4, score: 65.42, rating: '一般', status: 'sufficient', factor_weight_coverage: 0.75, data_coverage: 0.98, valid_factor_count: 5, missing_factor_count: 0, summary: '恢复维度摘要' },
  { dimension_key: 'exercise', label: '运动与体能', short_label: '运动', description: '', weight: 0.3, score: 81.26, rating: '比较健康', status: 'partial', factor_weight_coverage: 0.64, data_coverage: 1, valid_factor_count: 4, missing_factor_count: 1, summary: '运动维度摘要' },
  { dimension_key: 'behavior', label: '日常行为与生活环境', short_label: '行为', description: '', weight: 0.2, score: 62.53, rating: '一般', status: 'sufficient', factor_weight_coverage: 0.78, data_coverage: 0.99, valid_factor_count: 4, missing_factor_count: 0, summary: '行为维度摘要' },
  { dimension_key: 'stress', label: '心理与压力状态', short_label: '压力', description: '', weight: 0.1, score: null, rating: null, status: 'insufficient_data', factor_weight_coverage: 0, data_coverage: 0, valid_factor_count: 0, missing_factor_count: 3, summary: '压力维度数据不足' },
]

/* the ring's centre in the drawing's own units */
const CX = 180
const CY = 160
const BIG = 118
const SPANS = [
  [0, 144],
  [144, 252],
  [252, 324],
  [324, 360],
]

function build(reduced = false): VueWrapper {
  vi.stubGlobal(
    'matchMedia',
    vi.fn((query: string) => ({
      matches: reduced && query.includes('reduced-motion'),
      media: query,
      onchange: null,
      addListener: vi.fn(),
      removeListener: vi.fn(),
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
      dispatchEvent: vi.fn(),
    })),
  )
  return mount(ScoreDonut, {
    props: { dimensions: dims, overallScore: 68.99 },
    attachTo: document.body,
  })
}

function points(d: string): Array<[number, number]> {
  const numbers = d.match(/-?\d+(\.\d+)?/g)?.map(Number) ?? []
  const out: Array<[number, number]> = []
  for (let k = 0; k + 1 < numbers.length; k += 2) out.push([numbers[k] as number, numbers[k + 1] as number])
  return out
}

/** Clockwise from the top, in degrees. */
function turn([x, y]: [number, number]): number {
  return ((Math.atan2(y - CY, x - CX) * 180) / Math.PI + 90 + 360) % 360
}

function reach([x, y]: [number, number]): number {
  return Math.hypot(x - CX, y - CY)
}

function outerArc(d: string): [number, number] {
  const outer = points(d).filter((p) => reach(p) > BIG - 0.01).map(turn)
  return [Math.min(...outer), Math.max(...outer)]
}

function farthest(d: string): number {
  return Math.max(...points(d).map(reach))
}

function paths(wrapper: VueWrapper): string[] {
  return wrapper.findAll('.donut-slice').map((s) => s.attributes('d') ?? '')
}

function styles(wrapper: VueWrapper): string[] {
  return wrapper.findAll('.donut-slice').map((s) => s.attributes('style') ?? '')
}

/** The entrance drops the slices in; wait until they have all landed. */
async function landed(wrapper: VueWrapper): Promise<void> {
  await vi.waitFor(
    () => {
      const all = styles(wrapper)
      expect(all).toHaveLength(4)
      expect(all.every((style) => /opacity:\s*1(;|$)/.test(style))).toBe(true)
      // and the ring is at its full size
      paths(wrapper).forEach((d) => expect(farthest(d)).toBeCloseTo(BIG, 1))
    },
    { timeout: 4000, interval: 50 },
  )
}

/** The leaving glyphs of the rolling figure are in the DOM for a moment. */
async function settled(wrapper: VueWrapper, text: string): Promise<void> {
  await vi.waitFor(() => expect(wrapper.find('.donut-mid').text()).toContain(text), { timeout: 2000, interval: 20 })
}

describe('ScoreDonut', () => {
  beforeEach(() => {
    vi.unstubAllGlobals()
  })

  afterEach(() => {
    vi.unstubAllGlobals()
    document.body.innerHTML = ''
  })

  it('sizes every slice by its weight and shows the overall score once, in the middle', async () => {
    const wrapper = build()
    await landed(wrapper)

    const slices = wrapper.findAll('.donut-slice')
    expect(slices).toHaveLength(4)
    slices.forEach((slice, i) => {
      const span = SPANS[i] as number[]
      const [from, to] = outerArc(slice.attributes('d') ?? '')
      expect(from).toBeGreaterThanOrEqual(span[0] as number)
      expect(to).toBeLessThanOrEqual(span[1] as number)
      // the outer arc is the whole span less the two rounded corners
      expect(to - from).toBeGreaterThan((span[1] as number) - (span[0] as number) - 16)
      expect(slice.attributes('aria-label')).toContain(dims[i]?.label ?? '')
    })

    expect(wrapper.find('.donut-fig').attributes('aria-label')).toBe('总分 69.0')
    expect(wrapper.find('.donut-name').text()).toBe('总分')
    // the rating is the headline's word on the page, so the centre does not repeat it
    expect(wrapper.find('.donut-rating').exists()).toBe(false)
    // each dimension's own figure is on its key, and nowhere else
    expect(wrapper.findAll('.donut-key').map((k) => k.text())).toEqual(['恢复65.4', '运动81.3', '行为62.5', '压力—'])
  })

  it('lifts a picked slice, greys the rest, rolls the middle to that dimension and settles back', async () => {
    const wrapper = build()
    await landed(wrapper)

    await wrapper.findAll('.donut-slice')[1]?.trigger('click')
    expect(wrapper.find('.donut-fig').attributes('aria-label')).toBe('运动与体能 81.3 比较健康')
    await settled(wrapper, '81.3')
    expect(wrapper.find('.donut-name').text()).toBe('运动')
    expect(wrapper.find('.donut-rating').text()).toBe('比较健康')
    expect(wrapper.findAll('.donut-slice')[1]?.attributes('aria-pressed')).toBe('true')
    expect(wrapper.findAll('.donut-slice')[0]?.classes()).toContain('is-dim')
    expect(wrapper.findAll('.donut-slice')[2]?.classes()).toContain('is-dim')
    // the picked key hands its figure to the middle, so it is not shown twice
    expect(wrapper.findAll('.donut-key')[1]?.text()).toBe('运动')
    expect(wrapper.emitted('update:selected')?.[0]).toEqual(['exercise'])

    // the lifted slice ends further out than its resting radius
    await vi.waitFor(() => expect(farthest(paths(wrapper)[1] as string)).toBeGreaterThan(BIG + 5), { timeout: 2000 })

    await wrapper.findAll('.donut-slice')[1]?.trigger('click')
    expect(wrapper.find('.donut-fig').attributes('aria-label')).toBe('总分 69.0')
    await settled(wrapper, '69.0')
    expect(wrapper.find('.donut-name').text()).toBe('总分')
    expect(wrapper.emitted('update:selected')?.[1]).toEqual([null])
    expect(wrapper.findAll('.donut-slice').every((s) => !s.classes().includes('is-dim'))).toBe(true)
  })

  it('works from the keyboard and from the keys under the ring', async () => {
    const wrapper = build()
    await landed(wrapper)

    await wrapper.findAll('.donut-slice')[0]?.trigger('keydown', { key: 'Enter' })
    expect(wrapper.find('.donut-name').text()).toBe('恢复')
    await wrapper.findAll('.donut-slice')[0]?.trigger('keydown', { key: ' ' })
    expect(wrapper.find('.donut-name').text()).toBe('总分')

    await wrapper.findAll('.donut-key')[2]?.trigger('click')
    expect(wrapper.find('.donut-fig').attributes('aria-label')).toBe('日常行为与生活环境 62.5 一般')
    // a tap on the hole puts it back
    await wrapper.find('.donut-plot').trigger('click')
    expect(wrapper.find('.donut-name').text()).toBe('总分')
  })

  it('never invents a score for a dimension without data', async () => {
    const wrapper = build()
    await landed(wrapper)

    const empty = wrapper.findAll('.donut-slice')[3]
    expect(empty?.classes()).toContain('is-empty')
    expect(empty?.attributes('aria-label')).toContain('数据不足')
    // no hue of its own: the empty slice takes the neutral token, never a fake colour
    expect(empty?.attributes('style') ?? '').not.toContain('hsl(')

    await empty?.trigger('click')
    expect(wrapper.find('.donut-fig').attributes('aria-label')).toBe('心理与压力状态 数据不足')
    await vi.waitFor(() => expect(wrapper.find('.donut-mid').text()).not.toMatch(/\d/), { timeout: 2000 })
    expect(wrapper.find('.donut-mid').text()).toContain('数据不足')
    expect(wrapper.find('.donut-rating').exists()).toBe(false)
    // no figure of its own anywhere: the key keeps its dash
    expect(wrapper.findAll('.donut-key')[3]?.text()).toBe('压力')
    // and the page is told which dimension was picked, so it can show why
    expect(wrapper.emitted('update:selected')?.[0]).toEqual(['stress'])
  })

  it('follows a selection made by the page, and reports none back', async () => {
    const wrapper = build()
    await landed(wrapper)

    await wrapper.setProps({ selected: 'behavior' })
    await settled(wrapper, '62.5')
    expect(wrapper.find('.donut-name').text()).toBe('行为')
    expect(wrapper.findAll('.donut-slice')[2]?.attributes('aria-pressed')).toBe('true')
    // the page already knows: a page-driven change must not echo back
    expect(wrapper.emitted('update:selected')).toBeUndefined()

    await wrapper.setProps({ selected: null })
    await settled(wrapper, '69.0')
    expect(wrapper.find('.donut-name').text()).toBe('总分')
    expect(wrapper.emitted('update:selected')).toBeUndefined()

    // a key the backend does not know leaves the ring at rest
    await wrapper.setProps({ selected: 'nonsense' })
    await wrapper.vm.$nextTick()
    expect(wrapper.find('.donut-name').text()).toBe('总分')
  })

  it('shows the end state at once under reduced motion, with no spring frames', async () => {
    const wrapper = build(true)
    await wrapper.vm.$nextTick()

    // landed already: no entrance to wait for
    expect(styles(wrapper).every((style) => /opacity:\s*1(;|$)/.test(style))).toBe(true)
    paths(wrapper).forEach((d) => expect(farthest(d)).toBeCloseTo(BIG, 1))

    await wrapper.findAll('.donut-slice')[0]?.trigger('click')
    await wrapper.vm.$nextTick()
    const lifted = paths(wrapper)
    expect(farthest(lifted[0] as string)).toBeGreaterThan(BIG + 5)
    expect(wrapper.find('.donut-fig').attributes('aria-label')).toBe('基础生命体征与恢复 65.4 一般')

    // and it stays put: a spring would still be moving a moment later
    await new Promise((resolve) => setTimeout(resolve, 160))
    expect(paths(wrapper)).toEqual(lifted)
  })
})
