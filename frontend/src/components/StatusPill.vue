<script setup lang="ts">
import type { Tone } from '../utils/labels'

withDefaults(defineProps<{ tone?: Tone; text: string; dot?: boolean }>(), {
  tone: 'neutral',
  dot: true,
})
</script>

<template>
  <span class="status-pill" :class="`tone-${tone}`">
    <span v-if="dot" class="pill-dot" aria-hidden="true"></span>
    {{ text }}
  </span>
</template>

<style scoped>
.status-pill {
  display: inline-flex;
  align-items: center;
  gap: var(--space-2);
  max-width: 100%;
  padding: var(--space-1) var(--space-3);
  border: 1px solid transparent;
  border-radius: var(--radius-pill);
  font-size: var(--font-size-xs);
  font-weight: var(--font-weight-semibold);
  line-height: var(--line-tight);
  white-space: nowrap;
}

.pill-dot {
  flex: 0 0 auto;
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: currentColor;
}

/* a tint to sit on, a darker ink to read, a hairline to bound it */
.tone-positive {
  color: var(--tone-good-text);
  background: var(--tone-good-bg);
  border-color: color-mix(in srgb, var(--color-success) 26%, transparent);
}

.tone-warning {
  color: var(--tone-warn-text);
  background: var(--tone-warn-bg);
  border-color: color-mix(in srgb, var(--color-warning) 30%, transparent);
}

.tone-danger {
  color: var(--tone-danger-text);
  background: var(--tone-danger-bg);
  border-color: color-mix(in srgb, var(--color-danger) 26%, transparent);
}

.tone-muted {
  color: var(--tone-neutral-text);
  background: var(--tone-neutral-bg);
  border-color: var(--color-border);
}

.tone-neutral {
  color: var(--tone-info-text);
  background: var(--tone-info-bg);
  border-color: color-mix(in srgb, var(--color-info) 24%, transparent);
}
</style>
