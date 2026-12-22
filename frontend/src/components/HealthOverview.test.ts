import { flushPromises, mount } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { defineComponent, nextTick, ref } from 'vue'

import HealthOverview from './HealthOverview.vue'
import { resetDimensionCache } from '../composables/useDimensionDetail'
import { OVERVIEW_GAP, PANEL_MAX, RING_MAX } from '../healthLayout'
import { BIG, CX, EMPHASIS, H, W, midAngle, offTarget, spansFor, turnFor } from '../ringGeometry'
import * as v3 from '../api/v3'
import type { V3Dimension, V3DimensionDetail, V3DimensionKey, V3Factor, V3Highlight } from '../api/v3'

const STAGE = 1100 /* a wide desktop stage: ring and panel side by side */
const WEIGHTS = [0.4, 0.3, 0.2, 0.1]

function dimension(over: Partial<V3Dimension> = {}): V3Dimension {
  return {
    dimension_key: 'recovery', label: '基础生命体征与恢复', short_label: '恢复', description: '',
    weight: 0.4, score: 65.42, rating: '一般', status: 'sufficient', factor_weight_coverage: 0.75,
    data_coverage: 0.99, valid_factor_count: 5, missing_factor_count: 3, summary: '', ...over,
  }
}

const DIMENSIONS: V3Dimension[] = [
  dimension(),
  dimension({ dimension_key: 'exercise', label: '运动与体能', short_label: '运动', weight: 0.3, score: 81.26, rating: '比较健康', status: 'partial' }),
  dimension({ dimension_key: 'behavior', label: '日常行为与生活环境', short_label: '行为', weight: 0.2, score: 62.53, rating: '一般' }),
  dimension({ dimension_key: 'stress', label: '心理与压力状态', short_label: '压力', weight: 0.1, score: 59.39, rating: '一般' }),
]

function factor(over: Partial<V3Factor> = {}): V3Factor {
  return {
    factor_key: 'steps', factor_name: '去重后步数', dimension_key: 'exercise', weight: 3, unit: 'count',
    method: 'personal_baseline', direction: 'higher_is_better', metric: 'steps', value_source: null,
    sources: null, score: 7.75, rating: '比较健康', current_value: 8353.9, baseline: {},
    anchors: {}, coverage: { valid_days: 30, expected_days: 30, ratio: 1 }, comparison: null,
    included_in_dimension: true, exclusion_reason: null, explanation_code: null,
    explanation: {}, basis: '', rule_version: 'factor-rules-3.0.0', algorithm_version: '3.0.0', ...over,
  }
}

function detail(over: Partial<V3DimensionDetail> = {}): V3DimensionDetail {
  return {
    evaluation: {
      run_id: 1, evaluation_date: '2026-12-16', period_start: '2026-11-17', period_end: '2026-12-16',
      algorithm_version: '3.0.0', rule_version: 'factor-rules-3.0.0', overall_score: 68.99,
      overall_rating: '一般', overall_status: 'sufficient', valid_dimension_count: 4,
      valid_dimension_weight: 1, data_coverage: 0.99, headline_base: '', created_at: '',
      missing_dimensions: [], caveats: [],
    },
    dimension: DIMENSIONS[1] as V3Dimension,
    factors: [
      factor(),
      factor({ factor_key: 'exercise_time', factor_name: '锻炼时长', weight: 3, score: 9.21, metric: 'exercise_time', unit: 'min', current_value: 24 }),
      factor({ factor_key: 'active_energy', factor_name: '活动能量', weight: 2, score: 8.05, metric: 'active_energy', unit: 'kcal', current_value: 423.564 }),
      factor({ factor_key: 'workout_count', factor_name: '运动频率', weight: 2, score: null, rating: null, included_in_dimension: false, exclusion_reason: 'no_valid_data', current_value: null, metric: 'workout_count' }),
    ],
    caveats: [],
    ...over,
  }
}

const CHANGES: V3Highlight[] = [{
  metric: 'resting_heart_rate', metric_label: '静息心率', trend_label: 'declining', trend_label_cn: '走弱',
  window: '30', period_start: '2026-11-17', period_end: '2026-12-16', current_value: 67, reference_value: 60,
  difference: 7, difference_percent: 11.67, unit: 'count/min', deviation: null, direction: 'up',
  coverage: { valid_days: 30, calendar_days: 30, ratio: 1 }, consecutive_days: 3, consecutive_basis: '',
  why: '', attention: true,
}]

/* The page that owns the selection, the way the view does: the ring reports a
   pick and the page decides what is picked. */
const Harness = defineComponent({
  components: { HealthOverview },
  props: { changes: { type: Array, default: () => CHANGES } },
  setup() {
    const selected = ref<V3DimensionKey | null>(null)
    return { selected, DIMENSIONS, CHANGES }
  },
  template: `<HealthOverview
    :dimensions="DIMENSIONS" :overall-score="68.99" :selected="selected" :changes="changes" date="2026-12-16"
    @update:selected="selected = $event" />`,
})

/* Wait until nothing more is pending, rather than a fixed number of flushes.
   The dimension detail arrives through a promise chain with no timer in it,
   so a fixed count of flushes is a race: under load the chain needs one more
   turn than usual and an assertion reads the factors before they exist. This
   waits for the chain to stop changing, with a bound so a genuine hang still
   fails instead of waiting for ever. */
async function settle(): Promise<void> {
  let previous = -1
  for (let round = 0; round < 20; round += 1) {
    await flushPromises()
    await nextTick()
    await flushPromises()
    const pending = document.querySelectorAll('[aria-busy="true"]').length
    if (pending === previous) return
    previous = pending
  }
}

function turnOf(wrapper: ReturnType<typeof mount>): number {
  const style = wrapper.find('.ring-turn').attributes('style') ?? ''
  return Number(/rotate\((-?[\d.]+)deg\)/.exec(style)?.[1] ?? Number.NaN)
}

function connectorEnds(wrapper: ReturnType<typeof mount>): number[] {
  const d = wrapper.find('.connector-line').attributes('d') ?? ''
  return d.match(/-?\d+(\.\d+)?/g)?.map(Number) ?? []
}

beforeEach(() => {
  /* jsdom has no layout: give the stage a width, and an observer that reports
     at once, so the page can work out where the ring and the panel go */
  vi.spyOn(Element.prototype, 'getBoundingClientRect').mockReturnValue({
    x: 0, y: 0, left: 0, top: 0, right: STAGE, bottom: 400, width: STAGE, height: 400,
    toJSON: () => ({}),
  } as DOMRect)
  vi.stubGlobal('ResizeObserver', class {
    constructor(private readonly callback: () => void) {}
    observe(): void { this.callback() }
    unobserve(): void {}
    disconnect(): void {}
  })
})

afterEach(() => {
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
  resetDimensionCache()
})

describe('HealthOverview', () => {
  it('shows the ring alone at rest', async () => {
    vi.spyOn(v3, 'fetchV3Dimension').mockResolvedValue(detail())
    const wrapper = mount(Harness)
    await settle()

    expect(wrapper.find('.ring-turn').attributes('style')).toContain('rotate(0deg)')
    expect(wrapper.find('.ring').attributes('style')).toContain('translateX(0px)')
    expect(wrapper.find('.detail').exists()).toBe(false)
    expect(wrapper.find('.connector').exists()).toBe(false)
    expect(wrapper.find('.ring-date').text()).toBe('数据截至 2026-12-16')
    expect(wrapper.findAll('.change-card')).toHaveLength(1)
  })

  it('turns the picked segment to three o\'clock and slides the ring clear of the panel', async () => {
    vi.spyOn(v3, 'fetchV3Dimension').mockResolvedValue(detail())
    const wrapper = mount(Harness)
    await settle()
    await wrapper.findAll('.ring-hit')[1]?.trigger('pointerdown')
    await settle()

    const spans = spansFor(WEIGHTS)
    expect(offTarget(midAngle(spans[1] as [number, number]) + turnOf(wrapper))).toBeCloseTo(0, 6)
    expect(wrapper.find('.ring').attributes('style')).toContain(`translateX(-${PANEL_MAX / 2}px)`)
    expect(wrapper.find('.detail').classes()).toContain('is-open')
    expect(wrapper.find('.detail-name').text()).toBe('运动与体能')
    expect(wrapper.find('.detail-rating').text()).toBe('比较健康')
    // the bar is the score: 81.26 of 100
    expect(wrapper.find('.energy-fill').attributes('style')).toContain('scaleX(0.8126)')
    // and the change cards have made way for this dimension's factors
    expect(wrapper.findAll('.change-card')).toHaveLength(0)
    await settle()
    expect(wrapper.findAll('.factor-name').map((n) => n.text())).toEqual(['去重后步数', '锻炼时长', '活动能量'])
  })

  it('draws the connector from the segment\'s outer edge to the panel\'s left edge', async () => {
    vi.spyOn(v3, 'fetchV3Dimension').mockResolvedValue(detail())
    const wrapper = mount(Harness)
    await settle()
    await wrapper.findAll('.ring-hit')[1]?.trigger('pointerdown')
    await settle()

    const ends = connectorEnds(wrapper)
    expect(ends).toHaveLength(8)
    const scale = RING_MAX / W
    const ringLeft = (STAGE - RING_MAX) / 2 - PANEL_MAX / 2
    // three o'clock, on the picked segment's outer edge
    expect(ends[0]).toBeCloseTo(ringLeft + (CX + BIG * EMPHASIS) * scale, 1)
    expect(ends[1]).toBeCloseTo((H / 2) * scale, 1)
    // the panel's left edge, level with the ring's centre
    expect(ends[6]).toBeCloseTo(STAGE - PANEL_MAX, 1)
    expect(ends[7]).toBeCloseTo((H / 2) * scale, 1)
    // it runs to the right and never doubles back over the ring
    expect(ends[6]).toBeGreaterThan(ends[0] as number)
    expect(wrapper.find('.connector').classes()).toContain('is-open')
  })

  it('prints no figure a second time: the score is the one in the middle', async () => {
    vi.spyOn(v3, 'fetchV3Dimension').mockResolvedValue(detail())
    const wrapper = mount(Harness)
    await settle()
    await wrapper.findAll('.ring-hit')[1]?.trigger('pointerdown')
    await settle()

    const panel = wrapper.find('.detail')
    expect(panel.text()).not.toContain('81.3')
    expect(panel.text()).not.toContain('81.26')
    // the digest is names and lengths, the cards below carry the numbers
    expect(panel.findAll('.digest-name').map((n) => n.text())).toEqual(['去重后步数', '锻炼时长', '活动能量'])
    expect(panel.text()).not.toMatch(/\d+\.\d/)
    expect(wrapper.text().match(/81\.3/g)).toHaveLength(1)
  })

  it('reads the dimension once for the panel and the cards alike', async () => {
    const spy = vi.spyOn(v3, 'fetchV3Dimension').mockResolvedValue(detail())
    const wrapper = mount(Harness)
    await settle()
    await wrapper.findAll('.ring-hit')[1]?.trigger('pointerdown')
    await settle()
    await settle()

    expect(spy.mock.calls.map((c) => c[0])).toEqual(['exercise'])
    expect(wrapper.findAll('.digest-name')).toHaveLength(3)
    expect(wrapper.findAll('.factor-name')).toHaveLength(3)
  })

  it('switches straight from one dimension to another, the short way round', async () => {
    vi.spyOn(v3, 'fetchV3Dimension').mockResolvedValue(detail())
    const wrapper = mount(Harness)
    await settle()
    const spans = spansFor(WEIGHTS)

    let previous = 0
    for (const i of [0, 1, 2, 3, 2, 0, 3]) {
      await wrapper.findAll('.ring-hit')[i]?.trigger('pointerdown')
      await settle()
      const now = turnOf(wrapper)
      expect(offTarget(midAngle(spans[i] as [number, number]) + now)).toBeCloseTo(0, 6)
      // never unwinds first, never goes the long way
      expect(Math.abs(now - previous)).toBeLessThanOrEqual(180.0001)
      expect(wrapper.find('.detail-name').text()).toBe(DIMENSIONS[i]?.label)
      previous = now
    }
  })

  it('ends on the last segment of a burst, not on whichever was first', async () => {
    vi.spyOn(v3, 'fetchV3Dimension').mockResolvedValue(detail())
    const wrapper = mount(Harness)
    await settle()

    /* four picks with no pause between them, as fast as a click can come */
    for (const i of [0, 1, 2, 3]) {
      await wrapper.findAll('.ring-hit')[i]?.trigger('pointerdown')
      await nextTick()
    }
    await settle()

    const spans = spansFor(WEIGHTS)
    expect(wrapper.findAll('.ring-hit')[3]?.attributes('aria-pressed')).toBe('true')
    expect(offTarget(midAngle(spans[3] as [number, number]) + turnOf(wrapper))).toBeCloseTo(0, 6)
    expect(wrapper.find('.detail-name').text()).toBe('心理与压力状态')
    expect(wrapper.find('.ring-figure').attributes('aria-label')).toBe('心理与压力状态 59.4')
  })

  it('settles back without a cut: the last panel fades and its bar drains', async () => {
    vi.spyOn(v3, 'fetchV3Dimension').mockResolvedValue(detail())
    const wrapper = mount(Harness)
    await settle()
    await wrapper.findAll('.ring-hit')[1]?.trigger('pointerdown')
    await settle()
    await wrapper.find('.ring-stage').trigger('pointerdown')
    await settle()

    expect(wrapper.find('.ring-turn').attributes('style')).toContain('rotate(0deg)')
    expect(wrapper.find('.ring').attributes('style')).toContain('translateX(0px)')
    // still mounted, so it can fade rather than vanish
    expect(wrapper.find('.detail').exists()).toBe(true)
    expect(wrapper.find('.detail').classes()).not.toContain('is-open')
    expect(wrapper.find('.energy-fill').attributes('style')).toContain('scaleX(0)')
    expect(wrapper.find('.connector').classes()).not.toContain('is-open')
    expect(wrapper.findAll('.change-card')).toHaveLength(1)
    expect(wrapper.find('.ring-figure').attributes('aria-label')).toBe('总分 69.0')
  })

  it('comes back to rest at an upright ring however far it was turned', async () => {
    vi.spyOn(v3, 'fetchV3Dimension').mockResolvedValue(detail())
    const wrapper = mount(Harness)
    await settle()
    for (const i of [3, 0, 3, 0]) {
      await wrapper.findAll('.ring-hit')[i]?.trigger('pointerdown')
      await settle()
    }
    await wrapper.find('.ring-stage').trigger('pointerdown')
    await settle()
    expect(turnOf(wrapper) % 360).toBe(0)
  })

  it('puts the panel under the ring, with no connector, when they do not fit', async () => {
    vi.spyOn(v3, 'fetchV3Dimension').mockResolvedValue(detail())
    vi.spyOn(Element.prototype, 'getBoundingClientRect').mockReturnValue({
      x: 0, y: 0, left: 0, top: 0, right: 390, bottom: 400, width: 390, height: 400, toJSON: () => ({}),
    } as DOMRect)
    const wrapper = mount(Harness)
    await settle()
    await wrapper.findAll('.ring-hit')[1]?.trigger('pointerdown')
    await settle()

    expect(wrapper.find('.overview-stage').classes()).not.toContain('is-side')
    expect(wrapper.find('.ring').attributes('style')).toContain('translateX(0px)')
    expect(wrapper.find('.connector').exists()).toBe(false)
    expect(wrapper.find('.overview-panel').classes()).toContain('is-open')
    // the ring still turns its segment to three o'clock
    const spans = spansFor(WEIGHTS)
    expect(offTarget(midAngle(spans[1] as [number, number]) + turnOf(wrapper))).toBeCloseTo(0, 6)
    // and the gap under the ring is the one the layout uses beside it
    expect(wrapper.find('.overview-body').classes()).toContain('overview-body')
    expect(OVERVIEW_GAP).toBe(24)
  })

  it('keeps a dimension the backend does not know out of the ring', async () => {
    vi.spyOn(v3, 'fetchV3Dimension').mockResolvedValue(detail())
    const wrapper = mount(HealthOverview, {
      props: { dimensions: DIMENSIONS, overallScore: 68.99, selected: 'nonsense' as never, changes: CHANGES, date: '2026-12-16' },
    })
    await settle()
    expect(wrapper.find('.detail').exists()).toBe(false)
    expect(wrapper.find('.ring-name').text()).toBe('总分')
    expect(turnFor(spansFor(WEIGHTS)[0] as [number, number], 0)).toBe(18)
  })
})
