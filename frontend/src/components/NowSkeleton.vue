<script setup lang="ts">
/* ══ The Now page before its data arrives ═════════════════════════════════
   The page used to show a spinner, so the content below it appeared 924px
   further down the moment the scores arrived. This holds the same space the
   real page will take: the sk-ring's box, its key row, the date line and the
   change cards, so nothing moves when the data lands.

   Nothing here looks like a score. The sk-ring is an empty track and the cards
   are empty blocks: a placeholder must never be mistaken for a figure that
   has been read. */
import { RING_MAX } from '../healthLayout'
import { H, W } from '../ringGeometry'

/* how many change cards the page shows at rest. The backend sends two or
   three; three is the most, so the space for three is reserved. */
const CARDS = 3
</script>

<template>
  <div class="view-stack v3-home now-skeleton" aria-busy="true">
    <p class="skeleton-line sk-headline" aria-hidden="true"></p>

    <section class="sk-overview">
      <div class="sk-card glass-card">
        <div class="sk-stage">
          <div class="sk-ring">
            <div
              class="sk-ring-stage"
              :style="{ width: `min(${RING_MAX}px, 100%)`, aspectRatio: `${W} / ${H}` }"
            >
              <div class="sk-ring-track" aria-hidden="true"></div>
            </div>
            <div class="sk-ring-keys" aria-hidden="true">
              <span v-for="n in 4" :key="n" class="sk-ring-key"></span>
            </div>
            <p class="sk-ring-date" aria-hidden="true"></p>
          </div>
        </div>
      </div>

      <div class="sk-change-grid" aria-hidden="true">
        <div v-for="n in CARDS" :key="n" class="sk-change-card glass-card"></div>
      </div>
    </section>

    <p class="sr-only" role="status">正在读取当前状态…</p>
  </div>
</template>

<style scoped>
/* the same stack the real page uses, so its gaps are the same */
.now-skeleton {
  gap: var(--space-6);
}

.sk-overview {
  display: grid;
  gap: var(--space-6);
}

.sk-card {
  padding: var(--space-5) clamp(var(--space-4), 3vw, var(--space-8)) var(--space-4);
}

.sk-stage {
  position: relative;
  display: grid;
}

.sk-ring {
  display: grid;
  justify-items: center;
  gap: var(--space-3);
  min-width: 0;
}

/* the sk-ring is drawn at min(RING_MAX, the stage's width) and keeps its own
   proportions. Both are bound on the element: a `v-bind()` inside a `min()`
   in scoped CSS does not resolve, and the box collapsed to its content
   (58.5px wide instead of 400px). */
.sk-ring-stage {
  max-width: 100%;
}

.sk-ring-track {
  width: 100%;
  height: 100%;
  border-radius: 50%;
  border: 26px solid color-mix(in srgb, var(--color-text-primary) 7%, var(--color-surface-solid));
  box-sizing: border-box;
}

.sk-ring-keys {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: var(--space-2) var(--space-1);
}

/* a key is a dot and a two-character name at 14px with this padding.
   Measured at 1440, 820 and 390: every real key is 105px wide and 32px tall,
   so the placeholder is that size and the row wraps the same way. */
.sk-ring-key {
  width: 105px;
  min-height: 32px;
  border-radius: var(--radius-pill);
  background: color-mix(in srgb, var(--color-text-primary) 6%, var(--color-surface-solid));
}

.sk-ring-date {
  width: 132px;
  height: 20px;
  margin: 0;
  border-radius: var(--radius-sm);
  background: color-mix(in srgb, var(--color-text-primary) 6%, var(--color-surface-solid));
}

.skeleton-line {
  margin: 0;
  border-radius: var(--radius-sm);
  background: color-mix(in srgb, var(--color-text-primary) 6%, var(--color-surface-solid));
}

/* Measured: 45px at 1440 (34px type), 32px at 820 (24px type), 63px at 390
   where it wraps to two lines. The breakpoint is the page's own. */
.sk-headline {
  height: 32px;
  width: min(100%, 720px);
}

@media (min-width: 1200px) {
  .sk-headline {
    height: 45px;
  }
}

.sk-change-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: var(--space-4);
}

.sk-change-card {
  height: 144px;
}

.sr-only {
  position: absolute;
  width: 1px;
  height: 1px;
  margin: -1px;
  padding: 0;
  overflow: hidden;
  clip-path: inset(50%);
  white-space: nowrap;
}

@media (max-width: 980px) {
  .sk-change-grid {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 560px) {
  .sk-headline {
    height: 63px;
  }
}
</style>
