<script setup lang="ts">
/* ══ Dimension detail panel ═══════════════════════════════════════════════
   What the picked dimension is, beside the ring. It is deliberately thin: the
   name, the rating, the score as a bar, and the factors that carry the most
   weight. No figure is printed here: the score is the one in the middle of
   the ring and each factor's score is on its card below, so the panel shows
   the same things as lengths rather than as a second copy of the numbers.

   The panel stays mounted while it is closed, so it can fade out and the bar
   can drain instead of the whole thing being cut away. Closed, it is hidden
   from sight and from the accessibility tree. */

import EnergyBar from './EnergyBar.vue'
import { dimensionColor } from '../dimensionColors'
import { metricIcon } from '../metricIcons'
import { statusLabelV3 } from '../v3Constants'
import type { V3Dimension, V3Factor } from '../api/v3'

const props = defineProps<{
  dimension: V3Dimension
  /** the dimension's heaviest scored factors; empty until they are read */
  factors: V3Factor[]
  /** true while the ring has a dimension picked */
  open: boolean
}>()

/* a factor's score is out of ten; one that did not score has no bar at all,
   because a missing score is not a zero */
function share(factor: V3Factor): number {
  if (factor.score === null || !Number.isFinite(factor.score)) return 0
  return Math.min(1, Math.max(0, factor.score / 10))
}
</script>

<template>
  <div class="detail" :class="{ 'is-open': props.open }">
    <h2 class="detail-name">{{ props.dimension.label }}</h2>
    <p class="detail-rating">{{ props.dimension.rating ?? statusLabelV3(props.dimension.status) }}</p>
    <!-- closed, the bar is empty, so it drains on the way out and charges
         again on the next pick -->
    <EnergyBar
      :value="props.open ? props.dimension.score : null"
      :color="dimensionColor(props.dimension.dimension_key)"
      :label="`${props.dimension.label}得分`"
      :charging="props.open"
    />
    <p v-if="props.dimension.rating && props.dimension.status !== 'sufficient'" class="detail-note">
      {{ statusLabelV3(props.dimension.status) }}
    </p>

    <ul v-if="props.factors.length" class="digest">
      <li v-for="factor in props.factors" :key="factor.factor_key" class="digest-row">
        <component
          :is="metricIcon(factor.metric)"
          class="digest-icon"
          :size="14"
          :stroke-width="1.75"
          aria-hidden="true"
        />
        <span class="digest-name">{{ factor.factor_name }}</span>
        <span class="digest-bar" aria-hidden="true">
          <span
            class="digest-fill"
            :style="{
              transform: `scaleX(${share(factor)})`,
              background: dimensionColor(props.dimension.dimension_key),
            }"
          />
        </span>
      </li>
    </ul>
  </div>
</template>

<style scoped>
.detail {
  display: grid;
  gap: var(--space-2);
  min-width: 0;
  opacity: 0;
  visibility: hidden;
  translate: 0 6px;
  transition: opacity var(--duration-base) var(--ease-out),
    translate var(--duration-base) var(--ease-out),
    visibility 0s linear var(--duration-base);
}

.detail.is-open {
  opacity: 1;
  visibility: visible;
  translate: 0 0;
  transition: opacity var(--duration-base) var(--ease-out),
    translate var(--duration-base) var(--ease-out),
    visibility 0s linear 0s;
}

.detail-name {
  margin: 0;
  color: var(--color-text-primary);
  font-size: var(--font-size-lg);
  font-weight: var(--font-weight-semibold);
  line-height: var(--line-tight);
}

.detail-rating {
  margin: 0;
  color: var(--color-text-secondary);
  font-size: var(--font-size-sm);
  font-weight: var(--font-weight-semibold);
}

.detail-note {
  margin: 0;
  color: var(--color-text-tertiary);
  font-size: var(--font-size-xs);
}

.digest {
  display: grid;
  gap: var(--space-2);
  margin: var(--space-2) 0 0;
  padding: var(--space-3) 0 0;
  border-top: 1px solid var(--color-border);
  list-style: none;
}

.digest-row {
  display: grid;
  grid-template-columns: 14px minmax(0, 1fr) minmax(40px, 88px);
  align-items: center;
  gap: var(--space-2);
}

.digest-icon {
  color: var(--color-text-tertiary);
}

.digest-name {
  overflow: hidden;
  color: var(--color-text-secondary);
  font-size: var(--font-size-sm);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.digest-bar {
  position: relative;
  height: 4px;
  overflow: hidden;
  border-radius: var(--radius-pill);
  background: var(--color-surface-muted);
}

.digest-fill {
  position: absolute;
  inset: 0;
  border-radius: var(--radius-pill);
  transform-origin: left center;
  transition: transform var(--duration-slow) var(--ease-out);
}

@media (prefers-reduced-motion: reduce) {
  .detail,
  .detail.is-open,
  .digest-fill {
    transition: none;
  }
}
</style>
