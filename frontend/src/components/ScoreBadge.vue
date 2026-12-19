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
  gap: 6px;
  padding: 4px 10px;
  border: 1px solid var(--v3-line, #d5e2f2);
  border-radius: 999px;
  background: var(--v3-surface-soft, #f7fbff);
  color: var(--v3-ink, #15243b);
  line-height: 1;
  white-space: nowrap;
}
.score-badge strong { font-size: 15px; font-variant-numeric: tabular-nums; }
.score-badge small { color: var(--v3-muted, #60728a); font-size: 11px; }
.score-badge.large { padding: 8px 14px; }
.score-badge.large strong { font-size: 28px; }
.score-badge.large small { font-size: 14px; }
</style>
