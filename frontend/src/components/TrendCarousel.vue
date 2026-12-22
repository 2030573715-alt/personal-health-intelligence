<script setup lang="ts">
/* ══ A section's cards on a ring ═════════════════════════════════════════
   A section with more than three cards puts them on a turntable instead of a
   grid: the front card is read, the others go round behind it, and a drag or
   an arrow key brings the next one forward.

   NOTHING EVER LEAVES THE FRAME, and that is the whole arrangement. A row has
   a first card and a last one, and has to decide what happens at each end; a
   ring has neither, so the drag never runs out and never rubber-bands.

   THE ANGLE IS NOT TAKEN MODULO ANYTHING. `turn` counts up and down without
   limit and the angle is `(i - turn) * step`. Wrapping it to 0..360 would
   send a card the long way round the moment it crossed the seam, which is the
   one visible bug this arrangement can have.

   THREE MOTIONS, THREE ELEMENTS, ONE TRANSFORM EACH. The slot carries where
   the card is on the ring, the floater carries the drift, and the card itself
   carries the press. They are nested rather than composed into one string
   because they are owned by three different things — the drag, a CSS
   animation and the pointer — and a single element cannot be written by three
   authors without one of them losing.

   The ring geometry is ported from Bencho "Carousel" (MIT, bencho.dev/licence);
   the card is this project's own trend card, so the numbers below are sized
   for a card that carries a chart rather than a photograph. */
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'

import TrendCardItem from './TrendCardItem.vue'
import type { TrendCard } from '../trendModel'

const props = defineProps<{ cards: readonly TrendCard[] }>()
const emit = defineEmits<{ open: [metric: string] }>()

/* the card's own size, and how far round the ring reaches */
const CARD_H = 356
/* ── how far back the ring leans ───────────────────────────────────────────
   A card at the back sits this much higher than one at the front. Scale alone
   says smaller, which the eye can read as further away OR as literally
   smaller; a card that also rides UP as it recedes is unmistakably going
   back, because that is what a ring seen from slightly above does.

   The lean has to clear the front card's top edge by more than nothing: a
   card at the back is CARD_H * scale tall, so it is hidden unless the lean
   exceeds CARD_H * (1 - scale) / 2. At 356 tall and 0.725 scale that is 49,
   and 38 would leave the back of the ring invisible. 64 clears it by
   fifteen, which is what makes the ring read as a ring. */
const LEAN = 64
/* how much smaller the back of the ring is: 55 puts it at 0.725 */
const DEPTH = 55
/** px of drag that turn the ring one position */
const PULL = 180
/** how far ahead of the release the throw looks, in ms of travel */
const TOSS = 150
/** and how many positions it may skip */
const MOST = 2
const BASE = 620

/* ── every card sits at its own angle ────────────────────────────────────
   Numbers that are not a pattern: no two the same, no symmetry to spot, and
   they do not alternate. A ring where the angles went -4, +4, -4, +4 is an
   arrangement somebody made; numbers that are merely different are a handful
   of cards somebody put down. There is one per card, because `i % ANGLE.length`
   would wrap a ninth card onto the first one's angle. */
const ANGLE = [-4.2, 2.6, -1.4, 3.8, 1.7, -2.9, 3.1, -3.4, 2.2, -3.7, 1.1, -1.9]

/* the drift's periods, deliberately awkward so no two cards are ever doing
   the same thing */
const PERIOD = [4.7, 5.9, 6.7, 5.3, 7.1, 6.1, 5.5, 6.9, 4.3, 7.3, 5.1, 6.3]

const clamp = (v: number, lo: number, hi: number): number => Math.min(hi, Math.max(lo, v))
const mix = (a: number, b: number, t: number): number => a + (b - a) * t
const out = (t: number): number => 1 - (1 - t) ** 4

const still = typeof window !== 'undefined' && !!window.matchMedia?.('(prefers-reduced-motion: reduce)').matches

const host = ref<HTMLDivElement | null>(null)
const slots = ref<(HTMLDivElement | null)[]>([])
const boxWidth = ref(0)

/* the card narrows with the column, and the ring reaches only as far as the
   column allows, so nothing ever paints outside the page */
const cardW = computed(() => clamp(boxWidth.value * 0.62, 200, 360))
const orbit = computed(() => clamp((boxWidth.value - cardW.value) / 2 - 12, 40, cardW.value * 0.85))
const stageW = computed(() => Math.min(boxWidth.value, 2 * (orbit.value + cardW.value / 2) + 24))
const stageH = CARD_H + LEAN + 32

/** Where the ring is: a continuous position in card-steps. It changes every
    frame of a drag, which is exactly the value that must not be state — the
    ring is painted, not rendered. It is not clamped and not wrapped. */
let turn = 0
let raf = 0
let drag: { x0: number; t0: number; last: number; t: number; vx: number; moved: boolean } | null = null
/* a drag that moved is not a click on the card under it */
let suppressOpen = false

const count = computed(() => props.cards.length)

/** Where a card sits, given where the ring is. `f` is 1 at the front and 0 at
    the back, and it drives the size, the lean and the paint order together. */
function spotOf(i: number): { x: number; y: number; s: number; z: number } {
  const n = Math.max(1, count.value)
  const th = (i - turn) * ((Math.PI * 2) / n)
  const f = (Math.cos(th) + 1) / 2
  return {
    x: Math.sin(th) * orbit.value,
    /* a card that rides up as it recedes is unmistakably going back: scale
       alone reads as smaller rather than further away */
    y: -(1 - f) * LEAN,
    s: mix(1 - DEPTH / 200, 1, f),
    /* everything is 2D, so nothing sorts itself and a card would otherwise
       paint in DOM order over the one in front of it */
    z: Math.round(f * 100),
  }
}

/** One function, read by the first paint and by the drag both. The drag writes
    transforms straight to the nodes, so there are two callers and they must
    not be two pieces of code. */
function paint(): void {
  const angle = ANGLE
  slots.value.forEach((el, i) => {
    if (!el) return
    const sp = spotOf(i)
    el.style.transform =
      `translate(-50%, -50%) translate(${sp.x.toFixed(2)}px, ${sp.y.toFixed(2)}px) ` +
      `rotate(${(angle[i % angle.length] ?? 0).toFixed(2)}deg) scale(${sp.s.toFixed(4)})`
    el.style.zIndex = String(sp.z)
  })
}

/* ── the settle ──────────────────────────────────────────────────────────
   Quart-out from wherever the ring currently is to a whole position. It reads
   its start from the live value rather than from where the drag began, so a
   second swipe during one turns the ring further instead of snapping back. */
function glide(to: number): void {
  cancelAnimationFrame(raf)
  const from = turn
  if (still || from === to) {
    turn = to
    paint()
    return
  }
  const t0 = performance.now()
  const tick = (now: number): void => {
    const p = Math.min(1, (now - t0) / BASE)
    turn = mix(from, to, out(p))
    paint()
    if (p < 1) raf = requestAnimationFrame(tick)
  }
  raf = requestAnimationFrame(tick)
}

const go = (d: number): void => glide(Math.round(turn) + d)

function onDown(event: PointerEvent): void {
  cancelAnimationFrame(raf)
  suppressOpen = false
  drag = { x0: event.clientX, t0: turn, last: event.clientX, t: event.timeStamp, vx: 0, moved: false }
  window.addEventListener('pointermove', onMove)
  window.addEventListener('pointerup', onUp)
  window.addEventListener('pointercancel', onUp)
}

function onMove(event: PointerEvent): void {
  const g = drag
  if (!g) return
  const dx = event.clientX - g.x0
  if (!g.moved && Math.abs(dx) > 3) g.moved = true
  /* px per ms, smoothed against the previous reading so one jittery frame
     cannot fake a flick — and measured from the LAST position rather than
     from the grab, because the speed at release is the only part of a swipe
     that says how far it meant to go */
  const dt = Math.max(1, event.timeStamp - g.t)
  g.vx = (g.vx + (event.clientX - g.last) / dt) / 2
  g.last = event.clientX
  g.t = event.timeStamp
  /* no rubber band, because there is no end */
  turn = g.t0 - dx / PULL
  paint()
}

function onUp(): void {
  const g = drag
  drag = null
  window.removeEventListener('pointermove', onMove)
  window.removeEventListener('pointerup', onUp)
  window.removeEventListener('pointercancel', onUp)
  if (!g) return
  if (g.moved) suppressOpen = true
  /* where it would come to rest if it kept going, capped so a hard flick
     cannot spin the ring past where you can follow it */
  const carry = clamp((-g.vx * TOSS) / PULL, -MOST, MOST)
  glide(Math.round(turn + carry))
}

function onKey(event: KeyboardEvent): void {
  const d = event.key === 'ArrowRight' ? 1 : event.key === 'ArrowLeft' ? -1 : 0
  if (!d) return
  event.preventDefault()
  go(d)
}

/** A card that is not at the front comes forward; the one at the front opens
    the metric's daily values, the way it does in a grid. */
function onCardOpen(index: number, metric: string): void {
  if (suppressOpen) return
  if (index !== Math.round(turn)) {
    glide(index)
    return
  }
  emit('open', metric)
}

const slotStyle = computed(() => ({ width: `${cardW.value}px`, height: `${CARD_H}px` }))

function floatStyle(i: number): Record<string, string> {
  return {
    animationDuration: `${PERIOD[i % PERIOD.length]}s`,
    '--lift': '4px',
    '--sway': '0.6deg',
  }
}

/* the column is measured on the host, which fills the section. The stage
   is sized from it, so it must not be measured on the stage itself. */
onMounted(() => {
  paint()
  const el = host.value
  if (!el || typeof ResizeObserver === 'undefined') return
  boxWidth.value = el.clientWidth
  const observer = new ResizeObserver(() => {
    boxWidth.value = el.clientWidth
    paint()
  })
  observer.observe(el)
  onBeforeUnmount(() => observer.disconnect())
})

/* The ring opens on the first card that has something to show: a card with
   no data at the front would be the first thing read, and it says nothing.
   A new window brings new cards, so it opens again the same way. */
function firstWithData(): number {
  const i = props.cards.findIndex((card) => card.kind !== 'unavailable')
  return i < 0 ? 0 : i
}

watch(
  () => props.cards,
  () => {
    cancelAnimationFrame(raf)
    turn = firstWithData()
    paint()
  },
  { immediate: true, flush: 'post' },
)

onBeforeUnmount(() => {
  cancelAnimationFrame(raf)
  window.removeEventListener('pointermove', onMove)
  window.removeEventListener('pointerup', onUp)
  window.removeEventListener('pointercancel', onUp)
})
</script>

<template>
  <div ref="host" class="car-host">
    <div class="car" :style="{ width: `${stageW}px`, height: `${stageH}px` }">
    <div
      class="car-track"
      role="group"
      aria-roledescription="carousel"
      :aria-label="`${count} 张卡片，拖动或按左右方向键切换`"
      tabindex="0"
      @keydown="onKey"
      @pointerdown="onDown"
    >
      <div
        v-for="(card, i) in props.cards"
        :key="card.key"
        :ref="(el) => { slots[i] = el as HTMLDivElement | null }"
        class="car-slot"
        :style="slotStyle"
      >
        <!-- the drift: its own element, so the keyframes own this transform
             outright and the ring never writes it -->
        <div class="car-float" :style="floatStyle(i)">
          <TrendCardItem :card="card" @open="onCardOpen(i, $event)" />
        </div>
      </div>
    </div>
  </div>
  </div>
</template>

<style scoped>
/* ── the frame, and it is only a frame ───────────────────────────────────
   No box, no clip, no mask. Nothing here hides its overflow, which is what
   makes the ring's geometry affordable: a card is fitted by its bounding box,
   so air inside a box is the card being drawn smaller. */
.car-host {
  width: 100%;
  min-width: 0;
}

.car {
  position: relative;
  margin: 0 auto;
}

.car-track {
  position: absolute;
  inset: 0;
  touch-action: pan-y;
  cursor: grab;
  outline: none;
}

.car-track:active {
  cursor: grabbing;
}

.car-track:focus-visible {
  border-radius: var(--radius-md);
  box-shadow: 0 0 0 2px var(--color-focus);
}

/* the slot holds WHERE on the ring and the card's own resting ANGLE, written
   per frame by the component — so it carries no transition of its own, or the
   easing and the drag would re-interpolate against each other */
.car-slot {
  position: absolute;
  left: 50%;
  top: 50%;
  transform-origin: center;
}

/* ── the drift ────────────────────────────────────────────────────────────
   Keyframes rather than a loop: a rAF per card would be a permanent loop for
   motion nobody is watching. This runs on the compositor and pauses itself
   when the tab hides. */
.car-float {
  width: 100%;
  height: 100%;
  animation: car-bob 5s ease-in-out infinite;
}

.car-float :deep(.trend-card) {
  height: 100%;
}

@media (prefers-reduced-motion: reduce) {
  .car-float {
    animation: none;
  }
}

@keyframes car-bob {
  0%,
  100% {
    transform: translateY(calc(var(--lift, 4px) * -1)) rotate(calc(var(--sway, 1deg) * -1));
  }
  50% {
    transform: translateY(var(--lift, 4px)) rotate(var(--sway, 1deg));
  }
}
</style>
