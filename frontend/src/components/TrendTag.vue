<script setup lang="ts">
import { computed } from 'vue'

import StatusPill from './StatusPill.vue'
import { trendLabel, trendTone } from '../utils/labels'

const props = defineProps<{ label: string }>()
const text = computed(() => trendLabel(props.label))
const tone = computed(() => trendTone(props.label))
</script>

<template>
  <StatusPill :text="text" :tone="tone" />
</template>
