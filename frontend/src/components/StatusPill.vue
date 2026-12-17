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
  gap: 6px;
  max-width: 100%;
  padding: 4px 9px;
  border: 1px solid transparent;
  border-radius: 999px;
  font-size: 12px;
  line-height: 1.2;
  font-weight: 700;
  white-space: nowrap;
}

.pill-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: currentColor;
  flex: 0 0 auto;
}

.tone-positive {
  color: #17644a;
  background: #e8f6ef;
  border-color: #c7eadb;
}

.tone-warning {
  color: #8a5a00;
  background: #fff4db;
  border-color: #f1dca9;
}

.tone-danger {
  color: #a12d35;
  background: #ffedef;
  border-color: #f5cbd0;
}

.tone-muted {
  color: #5e6d82;
  background: #edf1f6;
  border-color: #d9e1ec;
}

.tone-neutral {
  color: #344765;
  background: #eef4ff;
  border-color: #d5e2f7;
}
</style>
