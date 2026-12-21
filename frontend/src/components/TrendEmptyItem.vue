<script setup lang="ts">
/* ══ A card with no data ═════════════════════════════════════════════════
   These are gathered at the end of their section rather than spread through
   the grid: a card that has nothing to show should not take the place of one
   that has. Each says why it is empty, so the reader knows the data is
   missing rather than the page broken. */
import { computed } from 'vue'

import { metricIcon } from '../metricIcons'
import type { UnavailableCard } from '../trendModel'

const props = defineProps<{ card: UnavailableCard }>()

const icon = computed(() => metricIcon(props.card.key))
</script>

<template>
  <article class="trend-empty glass-card" :aria-label="`${props.card.label}：${props.card.reason}`">
    <component :is="icon" class="empty-icon" :size="15" :stroke-width="1.75" aria-hidden="true" />
    <div class="empty-copy">
      <h3>{{ props.card.label }}</h3>
      <p>{{ props.card.reason }}</p>
    </div>
  </article>
</template>

<style scoped>
.trend-empty {
  display: flex;
  align-items: flex-start;
  gap: var(--space-2);
  min-width: 0;
  padding: var(--space-3) var(--space-4);
}

.empty-icon {
  flex: none;
  margin-top: 1px;
  color: var(--color-text-tertiary);
}

.empty-copy {
  min-width: 0;
}

.empty-copy h3 {
  margin: 0;
  color: var(--color-text-primary);
  font-size: var(--font-size-sm);
  font-weight: var(--font-weight-semibold);
  line-height: var(--line-tight);
}

.empty-copy p {
  margin: var(--space-1) 0 0;
  color: var(--color-text-secondary);
  font-size: var(--font-size-xs);
  line-height: var(--line-normal);
  overflow-wrap: anywhere;
}
</style>
