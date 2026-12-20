<script setup lang="ts">
withDefaults(defineProps<{ score?: number | null; rating?: string | null; label?: string; large?: boolean }>(), {
  score: null, rating: null, label: '', large: false,
})
</script>

<template>
  <span class="score-badge" :class="{ large }" :aria-label="score !== null && score !== undefined ? `${label || '评分'} ${score} 分 ${rating || ''}` : '数据不足'">
    <strong v-if="score !== null && score !== undefined">{{ score.toFixed(1) }}</strong>
    <strong v-else>—</strong>
    <small>{{ rating || '数据不足' }}</small>
  </span>
</template>

<style scoped>
.score-badge {
  display: inline-flex;
  align-items: baseline;
  gap: var(--space-2);
  padding: var(--space-1) var(--space-3);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-pill);
  background: var(--color-surface-muted);
  color: var(--color-text-primary);
  line-height: 1;
  white-space: nowrap;
}
.score-badge strong { font-size: 15px; font-variant-numeric: tabular-nums; }
.score-badge small { color: var(--color-text-secondary); font-size: 11px; }
.score-badge.large { padding: 8px 14px; }
.score-badge.large strong { font-size: 28px; }
.score-badge.large small { font-size: 14px; }
</style>
