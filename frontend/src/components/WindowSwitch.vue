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
  <!-- the same segmented control as the Trends and metric pages: one control,
       one look. Its styling is the global .window-tabs in style.css -->
  <div class="window-tabs" role="group" :aria-label="label">
    <button
      v-for="windowValue in WINDOWS"
      :key="windowValue"
      type="button"
      class="window-tab"
      :class="{ active: windowValue === modelValue }"
      :aria-pressed="windowValue === modelValue"
      :disabled="disabled"
      @click="emit('update:modelValue', windowValue)"
    >
      {{ WINDOW_LABELS[windowValue] }}
    </button>
  </div>
</template>
