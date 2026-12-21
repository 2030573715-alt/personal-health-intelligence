<script setup lang="ts">
/* ══ Energy bar ══════════════════════════════════════════════════════════
   One bar for one dimension's score. The length is the score (72 → 72 %), the
   colour is the dimension's own. It fills with transform: scaleX from the
   left, never with width, so the charge costs no layout.

   The bar is always mounted and its length is whatever the score is right
   now: it starts empty, charges when a dimension is picked, slides to the
   new length when another is picked, and drains when the ring goes back to
   rest. Nothing is remounted, so none of that is a cut. */

const props = withDefaults(
  defineProps<{
    /** 0–100, or null when there is no score to show */
    value: number | null
    color: string
    label: string
    /** true while the panel is appearing: the charge starts after it */
    charging?: boolean
  }>(),
  { charging: false },
)

function fraction(): number {
  if (props.value === null || !Number.isFinite(props.value)) return 0
  return Math.min(1, Math.max(0, props.value / 100))
}
</script>

<template>
  <div class="energy">
    <div
      class="energy-track"
      role="meter"
      :aria-label="label"
      :aria-valuemin="0"
      :aria-valuemax="100"
      :aria-valuenow="props.value === null ? undefined : Math.round(props.value)"
      :aria-valuetext="props.value === null ? '数据不足' : `${props.value.toFixed(1)} 分`"
    >
      <div
        class="energy-fill"
        :class="{ 'is-charging': props.charging }"
        :style="{ transform: `scaleX(${fraction()})`, background: props.color }"
      />
    </div>
    <div class="energy-scale" aria-hidden="true">
      <span>0</span>
      <span>100</span>
    </div>
  </div>
</template>

<style scoped>
.energy {
  display: grid;
  gap: var(--space-1);
}

.energy-track {
  position: relative;
  height: 10px;
  overflow: hidden;
  border-radius: var(--radius-pill);
  background: var(--color-surface-muted);
  box-shadow: inset 0 0 0 1px var(--color-border);
}

.energy-fill {
  position: absolute;
  inset: 0;
  border-radius: var(--radius-pill);
  transform-origin: left center;
  transition: transform var(--duration-slow) var(--ease-out);
}

/* the charge starts once the panel has begun to appear */
.energy-fill.is-charging {
  transition-delay: 140ms;
}

.energy-scale {
  display: flex;
  justify-content: space-between;
  color: var(--color-text-tertiary);
  font-size: var(--font-size-xs);
  font-variant-numeric: tabular-nums;
}

@media (prefers-reduced-motion: reduce) {
  .energy-fill {
    transition: none;
  }
}
</style>
