<script setup lang="ts">
/* ══ Weighted health ring ═════════════════════════════════════════════════
   Four segments, one a health dimension. A segment's angle is that
   dimension's weight; its colour is that dimension's colour. The two are kept
   apart on purpose: the ring says how much each dimension counts, the centre
   says how it scored.

   Pick a segment and the ring turns it to three o'clock while the whole ring
   slides left, both in one motion, to make room for the detail panel on its
   right. Pick another and the ring turns on from where it is, by the short
   way round. Pick the same one again, or the empty space, and it settles
   back.

   ── DRAWN, NOT 3D ───────────────────────────────────────────────────────
   Plain SVG, and every path is built once from the weights. Picking moves the
   whole ring with a CSS transform, so nothing is rebuilt while it animates
   and the browser can keep the motion on the compositor.

   The ring owns no state of its own: which dimension is picked, and how far
   the ring has turned to get there, both come from the page. That is what
   lets the connector beside the ring be worked out in the same frame as the
   turn it belongs to.

   The outline maths is ported from Bencho "Budget donut" (MIT,
   bencho.dev/licence); the springs of the original are replaced by CSS
   transitions with a slight overshoot. The 3D view is deliberately left out:
   the ring stays flat. */

import { computed, onMounted, ref } from 'vue'

import RollingFigure from './RollingFigure.vue'
import { dimensionColor } from '../dimensionColors'
import { CX, CY, EMPHASIS, H, W, hitPath, segmentPath, spansFor } from '../ringGeometry'
import type { V3Dimension, V3DimensionKey } from '../api/v3'

const props = defineProps<{
  dimensions: V3Dimension[]
  overallScore: number | null
  /** the picked dimension's key, or null. The ring shows what it is given. */
  selected: V3DimensionKey | null
  /** the angle the ring is turned to, in degrees */
  turn: number
  /** how far the ring slides left while a dimension is picked, in px */
  shift: number
  /** the width the ring is drawn at, in px */
  ringWidth: number
}>()

const emit = defineEmits<{ 'update:selected': [key: V3DimensionKey | null] }>()

const spans = computed(() => spansFor(props.dimensions.map((d) => d.weight)))
/* a key the backend does not know is no selection, not an empty one */
const index = computed(() => {
  if (!props.selected) return null
  const i = props.dimensions.findIndex((d) => d.dimension_key === props.selected)
  return i < 0 ? null : i
})

const picked = computed(() => (index.value === null ? null : props.dimensions[index.value] ?? null))
const shownScore = computed(() => (picked.value ? picked.value.score : props.overallScore))
const shownText = computed(() => {
  if (picked.value && picked.value.score === null) return '数据不足'
  return shownScore.value === null || shownScore.value === undefined ? '—' : shownScore.value.toFixed(1)
})
const shownName = computed(() => (picked.value ? picked.value.short_label || picked.value.label : '总分'))
/* The rating belongs to the detail panel, which sits beside the figure: one
   word per concept, and no number or rating printed twice on one screen. The
   overall rating is the headline's word and stays out of the ring for the
   same reason. */
const shownLabel = computed(() =>
  picked.value ? `${picked.value.label} ${shownText.value}`.trim() : `总分 ${shownText.value}`.trim(),
)

/* The slide is on the whole ring, keys included, so the keys stay under the
   figure they belong to; the turn is on the drawn ring alone, so the figure
   in the middle stays upright. Both are one property each, with the same
   duration and curve, so they leave and arrive together. */
const moved = computed(() => index.value !== null && props.shift > 0)
const slideStyle = computed(() => ({
  transform: `translateX(${moved.value ? -props.shift : 0}px)`,
}))
const ringStyle = computed(() => ({ transform: `rotate(${props.turn}deg)` }))
const segmentStyle = (i: number) => ({
  transform: `scale(${index.value === i ? EMPHASIS : 1})`,
  transformOrigin: `${CX}px ${CY}px`,
})

function segmentLabel(d: V3Dimension | undefined): string {
  if (!d) return ''
  const score = d.score === null ? '数据不足' : `${d.score.toFixed(1)} 分`
  return `${d.label}，权重 ${Math.round(d.weight * 100)}%，${score}`
}

/* The pick happens on the PRESS, not on the click.
   A click is dispatched to the nearest common ancestor of the element under
   the pointer when it went down and the one under it when it came up. The
   ring turns as soon as it is picked, so a press that lands on one segment
   and releases over the next one — which is what a second press in a burst
   does — has its click delivered to the ring's own background, and the
   selection is reset instead of changed. Measured: a press on segment 1
   released over segment 2 left the ring showing the overall score, with the
   press lost entirely.

   Picking on the press means the segment under the reader's finger is the
   one that is picked, wherever the ring has turned to by the time they let
   go. */
function pick(i: number): void {
  const key = props.dimensions[i]?.dimension_key ?? null
  emit('update:selected', index.value === i ? null : key)
}

/* a press on the ring's own background: the hole, or the air between segments */
function pickNothing(): void {
  if (index.value !== null) emit('update:selected', null)
}

function onKey(event: KeyboardEvent, i: number): void {
  if (event.key === 'Enter' || event.key === ' ') {
    event.preventDefault()
    pick(i)
  }
}

/* the entrance: the ring rises and fades in once, the first time it is seen */
const root = ref<HTMLElement | null>(null)
const entered = ref(false)
onMounted(() => {
  const el = root.value
  if (!el || typeof IntersectionObserver === 'undefined') {
    entered.value = true
    return
  }
  const observer = new IntersectionObserver(
    (entries) => {
      if (!entries.some((e) => e.isIntersecting)) return
      entered.value = true
      observer.disconnect()
    },
    { threshold: 0.2 },
  )
  observer.observe(el)
})
</script>

<template>
  <div ref="root" class="ring" :class="{ 'is-entered': entered }" :style="slideStyle">
    <div class="ring-stage" :style="{ width: `${props.ringWidth}px` }" @pointerdown="pickNothing">
      <svg class="ring-svg" :viewBox="`0 0 ${W} ${H}`" role="group" aria-label="四维评分圆环">
        <g class="ring-turn" :style="ringStyle">
          <g
            v-for="(d, i) in props.dimensions"
            :key="d.dimension_key"
            class="ring-segment"
            :class="{
              'is-picked': index === i,
              'is-dim': index !== null && index !== i,
              'is-empty': d.score === null,
            }"
            :style="{ ...segmentStyle(i), '--c': dimensionColor(d.dimension_key) }"
          >
            <path class="ring-shape" :d="segmentPath(spans[i] ?? [0, 0])" />
            <path
              class="ring-hit"
              :d="hitPath(spans[i] ?? [0, 0])"
              role="button"
              tabindex="0"
              :aria-pressed="index === i"
              :aria-label="segmentLabel(d)"
              @pointerdown.stop="pick(i)"
              @keydown="onKey($event, i)"
            />
          </g>
        </g>
      </svg>

      <!-- the centre is HTML over the ring, so it does not turn with it and the
           figure stays selectable and readable -->
      <div class="ring-centre">
        <span class="ring-figure" role="img" :aria-label="shownLabel">
          <RollingFigure :value="shownText" />
        </span>
        <span class="ring-name">{{ shownName }}</span>
      </div>
    </div>

    <div class="ring-keys" role="radiogroup" aria-label="选择维度">
      <button
        v-for="(d, i) in props.dimensions"
        :key="d.dimension_key"
        type="button"
        role="radio"
        :aria-checked="index === i"
        class="ring-key"
        :class="{ 'is-dim': index !== null && index !== i }"
        :style="{ '--c': dimensionColor(d.dimension_key) }"
        @click="pick(i)"
      >
        <span class="ring-dot" :class="{ 'is-empty': d.score === null }" aria-hidden="true" />
        <span class="ring-key-name">{{ d.short_label || d.label }}</span>
        <!-- the picked key's figure is the one in the middle now -->
        <span v-if="index !== i" class="ring-key-score">{{ d.score === null ? '—' : d.score.toFixed(1) }}</span>
      </button>
    </div>

    <!-- anything that belongs under the ring travels with it -->
    <slot name="foot" />
  </div>
</template>

<style scoped>
.ring {
  display: grid;
  justify-items: center;
  gap: var(--space-3);
  min-width: 0;
  transition: transform var(--duration-ring) var(--ease-spring);
}

.ring-stage {
  position: relative;
  max-width: 100%;
}

/* the ring's own entrance: it rises into place once, on opacity and
   transform, so it never asks for a layout pass */
.ring-svg {
  display: block;
  width: 100%;
  height: auto;
  opacity: 0;
  translate: 0 14px;
  transition: opacity var(--duration-slow) var(--ease-out),
    translate var(--duration-slow) var(--ease-out);
}

.ring.is-entered .ring-svg {
  opacity: 1;
  translate: 0 0;
}

/* the drawing turns about the ring's centre, in the drawing's own units */
.ring-turn {
  transform-box: view-box;
  transform-origin: 50% 50%;
  transition: transform var(--duration-ring) var(--ease-spring);
}

.ring-segment {
  transform-box: view-box;
  transition: opacity var(--duration-base) var(--ease-out),
    transform var(--duration-ring) var(--ease-spring);
}

.ring-shape {
  fill: var(--c);
}

.ring-segment:hover .ring-shape {
  filter: brightness(1.05);
}

/* the hit area is invisible and larger than the drawn band */
.ring-hit {
  fill: transparent;
  stroke: none;
  cursor: pointer;
  outline: none;
}

.ring-segment.is-picked .ring-shape {
  filter: brightness(1.06) saturate(1.08);
}

/* with one picked, the rest step back to a single grey: the picked one keeps
   the only colour on the ring */
.ring-segment.is-dim .ring-shape {
  fill: color-mix(in srgb, var(--color-text-primary) 9%, var(--color-surface-solid));
}

.ring-segment.is-dim:hover .ring-shape {
  fill: color-mix(in srgb, var(--color-text-primary) 16%, var(--color-surface-solid));
}

/* no data: a dashed edge, never a fake colour */
.ring-segment.is-empty .ring-shape {
  fill: color-mix(in srgb, var(--color-text-primary) 9%, var(--color-surface-solid));
  stroke: var(--color-text-tertiary);
  stroke-width: 1.5;
  stroke-dasharray: 4 4;
}

.ring-segment.is-empty.is-picked .ring-shape {
  fill: color-mix(in srgb, var(--color-text-primary) 14%, var(--color-surface-solid));
}

/* the ring's focus mark shows only for a keyboard user: a pointer click
   leaves the segment focused too, and a dark outline round the picked
   segment is a heavy stroke the ring is not meant to carry. The hit path is
   drawn over the shape so that it takes the pointer, hence :has() rather
   than a sibling selector. */
.ring-segment:has(.ring-hit:focus-visible) .ring-shape {
  stroke: var(--color-text-primary);
  stroke-width: 3;
  stroke-dasharray: none;
}

.ring-centre {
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

.ring-figure {
  color: var(--color-text-primary);
  font-size: 44px;
  font-weight: var(--font-weight-semibold);
  line-height: 50px;
  letter-spacing: -0.02em;
}

.ring-name {
  margin-top: var(--space-1);
  color: var(--color-text-secondary);
  font-size: var(--font-size-sm);
  font-weight: var(--font-weight-semibold);
}

.ring-keys {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: var(--space-2) var(--space-1);
}

.ring-key {
  display: inline-flex;
  align-items: center;
  gap: var(--space-2);
  min-height: 32px;
  padding: 0 var(--space-3);
  border: 0;
  border-radius: var(--radius-pill);
  background: none;
  color: var(--color-text-primary);
  font-size: var(--font-size-sm);
  font-weight: var(--font-weight-semibold);
  cursor: pointer;
  transition: background var(--duration-fast) var(--ease-out),
    color var(--duration-fast) var(--ease-out);
}

.ring-key:hover {
  background: var(--color-surface-muted);
}

.ring-key:focus-visible {
  outline: 2px solid var(--color-accent);
  outline-offset: 2px;
}

.ring-key[aria-checked='true'] {
  background: var(--color-surface-muted);
}

.ring-key.is-dim {
  color: var(--color-text-tertiary);
}

.ring-dot {
  width: 9px;
  height: 9px;
  border-radius: 50%;
  background: var(--c);
}

.ring-dot.is-empty {
  background: transparent;
  border: 1.5px dashed var(--color-text-tertiary);
}

.ring-key.is-dim .ring-dot {
  background: color-mix(in srgb, var(--color-text-primary) 20%, var(--color-surface-solid));
  border-color: transparent;
}

.ring-key-score {
  color: var(--color-text-secondary);
  font-variant-numeric: tabular-nums;
}

@media (prefers-reduced-motion: reduce) {
  .ring,
  .ring-svg,
  .ring-turn,
  .ring-segment,
  .ring-key {
    transition: none;
  }
}
</style>
