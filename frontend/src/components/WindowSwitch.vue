<script setup lang="ts">
import { WINDOWS, WINDOW_LABELS } from '../constants'
import type { TrendWindow } from '../api/types'

withDefaults(defineProps<{ modelValue: TrendWindow; disabled?: boolean; label?: string }>(), {
  disabled: false,
  label: '时间范围',
})
const emit = defineEmits<{ 'update:modelValue': [value: TrendWindow] }>()
</script>

<template>
  <div class="window-switch" role="group" :aria-label="label">
    <button
      v-for="windowValue in WINDOWS"
      :key="windowValue"
      type="button"
      class="window-option"
      :class="{ active: windowValue === modelValue }"
      :aria-pressed="windowValue === modelValue"
      :disabled="disabled"
      @click="emit('update:modelValue', windowValue)"
    >
      {{ WINDOW_LABELS[windowValue] }}
    </button>
  </div>
</template>

<style scoped>
.window-switch {
  display: inline-flex;
  flex-wrap: wrap;
  gap: 4px;
  padding: 4px;
  border: 1px solid #dce6f2;
  border-radius: 12px;
  background: #f5f8fc;
}

.window-option {
  border: 0;
  background: transparent;
  color: #5d6d83;
  padding: 7px 11px;
  border-radius: 8px;
  font-size: 12px;
  font-weight: 700;
  cursor: pointer;
  transition: background 0.15s ease, color 0.15s ease;
}

.window-option:hover:not(:disabled) {
  color: #17458e;
  background: #e8effb;
}

.window-option.active {
  color: #ffffff;
  background: #235ecf;
  box-shadow: 0 3px 8px rgba(35, 94, 207, 0.22);
}

.window-option:disabled {
  cursor: not-allowed;
  opacity: 0.55;
}
</style>
