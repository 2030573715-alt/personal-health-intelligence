<script setup lang="ts">
/* ══ Score donut ═════════════════════════════════════════════════════════
   Four health dimensions as a ring of slices around the overall score. The
   angle of each slice is that dimension's weight (recovery 40, exercise 30,
   behavior 20, stress 10), so the ring itself says how much each one counts
   and no legend has to. Colour is the score: red → amber → green, deeper as
   it rises.

   Tap a slice and it comes forward, the others step back, and the figure in
   the middle rolls to that dimension's score. Tap it again, or the hole, and
   it settles back. The keys under the ring do the same thing and are the
   keyboard path; "打开…详情" goes on to the dimension page.

   ── DRAWN, NOT 3D ───────────────────────────────────────────────────────
   Plain SVG: each slice is an annular sector with rounded corners, rebuilt
   per frame while a spring is moving. The middle figure is real text, so the
   number is selectable and screen-reader readable.

   ── SPRINGS ─────────────────────────────────────────────────────────────
   Lift (the picked slice), hover (a small extra swell), dim (the others
   stepping back) and drop (the entrance) are integrated by hand on one rAF
   loop that only runs while something is moving. Lift is slightly
   under-damped, so a slice comes out a touch past its mark and settles.

   Ported from Bencho "Budget donut" (MIT, bencho.dev/licence): same outline
   maths, same spring constants, same roll; React + framer-motion replaced by
   Vue reactivity + requestAnimationFrame + CSS transitions. The 3D view of
   the original is deliberately left out: the ring stays flat. */

import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'

import RollingFigure from './RollingFigure.vue'
import {
  BACK,
  BIG,
  CX,
  CY,
  DROP,
  DROP_C,
  DROP_K,
  FALL,
  H,
  HOLE_R,
  HOV_C,
  HOV_K,
  LIFT_C,
  LIFT_K,
  POP,
  ROUND,
  SWELL,
  W,
  outline,
  rad,
  scoreColor,
  slicePath,
  spansFor,
  stepSpring,
  type Spring,
} from '../donutGeometry'
import type { V3Dimension } from '../api/v3'

const props = defineProps<{
  dimensions: V3Dimension[]
  overallScore: number | null
  /* the picked dimension's key when the page owns the selection, e.g. from a
     deep link. Left undefined the ring keeps its own. */
  selected?: string | null
}>()

const emit = defineEmits<{ 'update:selected': [key: string | null] }>()

const plot = ref<HTMLElement | null>(null)
const sel = ref<number | null>(null)
const hot = ref<number | null>(null)
/* a frame counter the springs write to; the slices are computed from it */
const frame = ref(0)

let lift: Spring[] = []
let hov: Spring[] = []
let dim: Spring[] = []
let drop: Spring[] = []
let raf = 0
let seen = false
let timers: number[] = []
let observer: IntersectionObserver | null = null
/* the slice drawn on top: the picked one, and still the last one picked on
   its way back into the ring, so it never sinks under its neighbours */
let lastTop: number | null = null

function resetSprings(): void {
  lift = props.dimensions.map(() => ({ x: 0, v: 0, to: 0 }))
  hov = props.dimensions.map(() => ({ x: 0, v: 0, to: 0 }))
  dim = props.dimensions.map(() => ({ x: 0, v: 0, to: 0 }))
  drop = props.dimensions.map(() => ({ x: 1, v: 0, to: 1 }))
}
resetSprings()

function reduced(): boolean {
  return typeof window !== 'undefined' && typeof window.matchMedia === 'function'
    ? window.matchMedia('(prefers-reduced-motion: reduce)').matches
    : false
}

/* reduced motion: no spring and no roll, the end state is simply placed */
function finish(): void {
  lift.forEach((s) => { s.x = s.to; s.v = 0 })
  hov.forEach((s) => { s.x = s.to; s.v = 0 })
  dim.forEach((s) => { s.x = s.to; s.v = 0 })
  drop.forEach((s) => { s.x = s.to; s.v = 0 })
  frame.value += 1
}

function kick(): void {
  if (reduced()) {
    finish()
    return
  }
  if (raf) return
  let last = performance.now()
  const step = (now: number) => {
    /* clamp the step: a background tab hands back one huge frame, and a
       stiff spring would overshoot wildly on it */
    const dt = Math.min(1 / 30, (now - last) / 1000)
    last = now
    let moving = false
    const run = (s: Spring, k: number, c: number) => {
      if (stepSpring(s, k, c, dt)) moving = true
    }
    lift.forEach((s) => run(s, LIFT_K, LIFT_C))
    hov.forEach((s) => run(s, HOV_K, HOV_C))
    dim.forEach((s) => run(s, LIFT_K, LIFT_C))
    drop.forEach((s) => run(s, DROP_K, DROP_C))
    frame.value += 1
    raf = moving ? requestAnimationFrame(step) : 0
  }
  raf = requestAnimationFrame(step)
}

const spans = computed(() => spansFor(props.dimensions.map((d) => d.weight)))

/* one slice as it is this frame */
function slice(i: number): { d: string; opacity: number; color: string; empty: boolean } {
  const [s0, s1] = spans.value[i] ?? [0, 0]
  const mid = rad((s0 + s1) / 2)
  const L = lift[i]?.x ?? 0
  /* hover adds a little swell, but never on top of a lifted slice */
  const up = (hov[i]?.x ?? 0) * (1 - Math.min(1, Math.max(0, L)))
  const back = dim[i]?.x ?? 0
  const d = drop[i]?.x ?? 0
  const ro = BIG + L * SWELL + up * 2 - back * BACK - d * FALL
  const ri = Math.max(8, HOLE_R - d * FALL * 0.4)
  const pts = outline(s0, s1, ri, ro, ROUND)
  const ox = CX + Math.cos(mid) * L * POP
  const oy = CY + Math.sin(mid) * L * POP - d * DROP
  const item = props.dimensions[i]
  const score = item?.score ?? null
  return {
    d: slicePath(pts, ox, oy),
    opacity: Math.min(1, Math.max(0, 1 - d) ** 2),
    color: scoreColor(score),
    empty: score === null,
  }
}

/* frame is read here so the computed re-evaluates on every spring tick */
const slices = computed(() => {
  void frame.value
  return props.dimensions.map((_, i) => slice(i))
})

const selected = computed(() => (sel.value === null ? null : props.dimensions[sel.value] ?? null))
const shownScore = computed(() => (selected.value ? selected.value.score : props.overallScore))
const shownRating = computed(() => (selected.value ? selected.value.rating : null))
const shownText = computed(() => {
  if (selected.value && selected.value.score === null) return '数据不足'
  return shownScore.value === null || shownScore.value === undefined ? '—' : shownScore.value.toFixed(1)
})
const shownName = computed(() => (selected.value ? selected.value.short_label || selected.value.label : '总分'))
/* the rating shows in the centre only while a dimension is picked: on the
   page the overall rating is the headline's word, and one word per concept
   goes for the accessibility tree too */
const shownLabel = computed(() =>
  selected.value
    ? `${selected.value.label} ${shownText.value} ${shownRating.value ?? ''}`.trim()
    : `总分 ${shownText.value}`.trim(),
)

function pick(i: number | null): void {
  const next = i === sel.value ? null : i
  lift.forEach((s, k) => { s.to = k === next ? 1 : 0 })
  dim.forEach((s, k) => { s.to = next !== null && k !== next ? 1 : 0 })
  if (next !== null) lastTop = next
  sel.value = next
  emit('update:selected', next === null ? null : props.dimensions[next]?.dimension_key ?? null)
  kick()
}

/* a selection made outside the ring (a link, the address bar) lands here.
   It moves the same springs a click would, and says nothing back, so the
   page's own value is not echoed around in a loop. */
function selectIndex(i: number | null): void {
  lift.forEach((s, k) => { s.to = k === i ? 1 : 0 })
  dim.forEach((s, k) => { s.to = i !== null && k !== i ? 1 : 0 })
  if (i !== null) lastTop = i
  sel.value = i
  kick()
}

watch(
  () => props.selected,
  (key) => {
    if (key === undefined) return
    const i = key === null ? null : props.dimensions.findIndex((d) => d.dimension_key === key)
    const next = i === null || i === undefined || i < 0 ? null : i
    if (next !== sel.value) selectIndex(next)
  },
  { immediate: true },
)

/* the slice that sits on top is drawn twice: once in its own place in the
   document, where it keeps its focus, its place in the tab order and its
   click target, and once over the ring, to cover the neighbours it now
   overlaps. Reordering the paths themselves would move what is under the
   pointer, and a click could land on a different slice than the one the
   pointer went down on. */
const capIndex = computed(() => {
  void frame.value
  if (sel.value !== null) return sel.value
  return lastTop !== null && (lift[lastTop]?.x ?? 0) > 0.08 ? lastTop : null
})

function point(i: number | null): void {
  if (i === hot.value) return
  hov.forEach((s, k) => { s.to = k === i ? 1 : 0 })
  hot.value = i
  kick()
}

function onSliceKey(event: KeyboardEvent, i: number): void {
  if (event.key === 'Enter' || event.key === ' ') {
    event.preventDefault()
    pick(i)
  }
}

onMounted(() => {
  const root = plot.value
  if (!root || typeof IntersectionObserver === 'undefined') {
    drop.forEach((s) => { s.to = 0 })
    kick()
    return
  }
  observer = new IntersectionObserver((entries) => {
    if (!entries.some((e) => e.isIntersecting) || seen) return
    seen = true
    if (reduced()) {
      drop.forEach((s) => { s.to = 0 })
      finish()
      return
    }
    /* first view: the slices fall into the ring one after another */
    props.dimensions.forEach((_, i) => {
      timers.push(window.setTimeout(() => { drop[i].to = 0; kick() }, 120 + i * 90))
    })
  })
  observer.observe(root)
})

/* reset only when the figures themselves change, not on every parent render */
watch(
  () => props.dimensions.map((d) => `${d.dimension_key}:${d.weight}:${d.score}`).join('|'),
  () => {
    resetSprings()
    hot.value = null
    timers.forEach(clearTimeout)
    timers = []
    if (seen) {
      drop.forEach((s) => { s.to = 0 })
      kick()
    }
    frame.value += 1
    /* a page-owned selection survives new figures: the reader picked a
       dimension, and a refresh must not silently drop it */
    const i = props.selected === undefined || props.selected === null
      ? null
      : props.dimensions.findIndex((d) => d.dimension_key === props.selected)
    selectIndex(i === null || i < 0 ? null : i)
  },
)

onBeforeUnmount(() => {
  if (raf) cancelAnimationFrame(raf)
  timers.forEach(clearTimeout)
  observer?.disconnect()
})
</script>

<template>
  <div class="donut">
    <div ref="plot" class="donut-plot" @pointerleave="point(null)" @click="sel !== null && pick(null)">
      <svg :viewBox="`0 0 ${W} ${H}`" role="group" aria-label="四维评分圆环">
        <path
          v-for="(s, i) in slices"
          :key="props.dimensions[i]?.dimension_key ?? i"
          class="donut-slice"
          :class="{ 'is-empty': s.empty, 'is-dim': sel !== null && sel !== i }"
          :d="s.d"
          :style="{ '--c': s.color, opacity: s.opacity }"
          role="button"
          tabindex="0"
          :aria-pressed="sel === i"
          :aria-label="`${props.dimensions[i]?.label} ${props.dimensions[i]?.score === null ? '数据不足' : props.dimensions[i]?.score?.toFixed(1)}`"
          @pointerenter="point(i)"
          @click.stop="pick(i)"
          @keydown="onSliceKey($event, i)"
        />
        <path
          v-if="capIndex !== null && slices[capIndex]"
          class="donut-cap"
          :class="{ 'is-empty': slices[capIndex]?.empty }"
          :d="slices[capIndex]?.d"
          :style="{ '--c': slices[capIndex]?.color, opacity: slices[capIndex]?.opacity }"
          aria-hidden="true"
          @pointerenter="point(capIndex)"
          @click.stop="pick(capIndex)"
        />
      </svg>

      <div class="donut-mid">
        <span class="donut-fig" role="img" :aria-label="shownLabel">
          <RollingFigure :value="shownText" />
        </span>
        <span class="donut-name">{{ shownName }}</span>
        <!-- the rating only appears here while a dimension is picked; in the
             default state it is the headline's word, so it is never shown twice -->
        <span v-if="shownRating" class="donut-rating">{{ shownRating }}</span>
      </div>
    </div>

    <div class="donut-keys" role="radiogroup" aria-label="选择维度">
      <button
        v-for="(d, i) in props.dimensions"
        :key="d.dimension_key"
        type="button"
        role="radio"
        :aria-checked="sel === i"
        class="donut-key"
        :class="{ 'is-dim': sel !== null && sel !== i }"
        :style="{ '--c': scoreColor(d.score) }"
        @click="pick(i)"
        @pointerenter="point(i)"
        @pointerleave="point(null)"
      >
        <span class="donut-dot" :class="{ 'is-empty': d.score === null }" />
        <span class="donut-key-name">{{ d.short_label || d.label }}</span>
        <!-- the picked key's figure is the one in the middle now -->
        <span v-if="sel !== i" class="donut-key-score">{{ d.score === null ? '—' : d.score.toFixed(1) }}</span>
      </button>
    </div>
  </div>
</template>

<style scoped>
.donut {
  /* Bencho's tokens mapped to this project's own: ink, card ground, UI font.
     Nothing new leaks out of the component. */
  --on: var(--color-text-primary);
  --sl: var(--color-surface-solid);
  --mute: color-mix(in srgb, var(--on) 50%, var(--sl));
  --donut-empty: color-mix(in srgb, var(--on) 16%, var(--sl));
  --signal: var(--color-accent);
  min-width: 0;
  color: var(--on);
  font-family: inherit;
}

.donut-plot {
  position: relative;
  width: min(100%, 400px);
  margin-inline: auto;
  cursor: pointer;
  -webkit-tap-highlight-color: transparent;
}

.donut-plot svg {
  display: block;
  width: 100%;
  height: auto;
  overflow: visible;
}

.donut-slice {
  fill: var(--c);
  outline: none;
  transition: fill 260ms ease;
}

/* the lifted slice, drawn again so it sits over its neighbours. It takes the
   clicks and the hover too: what the pointer is over is what it gets. */
.donut-cap {
  fill: var(--c);
  transition: fill 260ms ease;
}

/* no data: a low-contrast slab with a dashed edge, never a fake colour */
.donut-slice.is-empty,
.donut-cap.is-empty {
  stroke: var(--mute);
  stroke-width: 1.5;
  stroke-dasharray: 4 4;
}

/* with one picked, the rest go to a single grey, none of their own colour */
.donut-slice.is-dim {
  fill: color-mix(in srgb, var(--on) 10%, var(--sl));
  stroke: none;
}

.donut-slice:focus-visible {
  stroke: var(--on);
  stroke-width: 3;
}

.donut-mid {
  position: absolute;
  left: 50%;
  top: 50%;
  display: flex;
  flex-direction: column;
  align-items: center;
  translate: -50% -50%;
  pointer-events: none;
  text-align: center;
}

.donut-fig {
  font-size: 44px;
  line-height: 50px;
  font-weight: var(--font-weight-semibold);
  letter-spacing: -0.02em;
}

.donut-name {
  margin-top: 2px;
  color: var(--mute);
  font-size: var(--font-size-sm);
  font-weight: var(--font-weight-semibold);
}

.donut-rating {
  margin-top: 2px;
  color: var(--on);
  font-size: var(--font-size-sm);
  font-weight: var(--font-weight-bold);
}

.donut-key:focus-visible {
  outline: 2px solid var(--signal);
  outline-offset: 2px;
}

.donut-keys {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: var(--space-2) 2px;
  margin-top: var(--space-2);
}

.donut-key {
  display: inline-flex;
  align-items: center;
  gap: var(--space-2);
  height: 30px;
  padding: 0 var(--space-3);
  border: 0;
  border-radius: var(--radius-pill);
  background: none;
  color: var(--on);
  font-size: var(--font-size-sm);
  font-weight: var(--font-weight-semibold);
  cursor: pointer;
  transition: color 150ms ease, background 150ms ease, scale 160ms ease;
}

@media (hover: hover) and (pointer: fine) {
  .donut-key:hover {
    background: color-mix(in srgb, var(--on) 5%, var(--sl));
  }
}

.donut-key:active {
  scale: 0.96;
}

.donut-key[aria-checked='true'] {
  background: color-mix(in srgb, var(--on) 8%, var(--sl));
}

.donut-key.is-dim {
  color: var(--mute);
}

.donut-dot {
  width: 9px;
  height: 9px;
  border-radius: 50%;
  background: var(--c);
  transition: background 260ms ease;
}

.donut-dot.is-empty {
  background: transparent;
  border: 1.5px dashed var(--mute);
}

.donut-key.is-dim .donut-dot {
  background: color-mix(in srgb, var(--on) 20%, var(--sl));
  border-color: transparent;
}

.donut-key-score {
  color: var(--mute);
  font-variant-numeric: tabular-nums;
}

@media (prefers-reduced-motion: reduce) {
  .donut-slice,
  .donut-dot,
  .donut-key {
    transition-duration: 1ms;
  }
}
</style>
