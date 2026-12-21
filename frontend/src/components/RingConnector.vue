<script setup lang="ts">
/* ══ Ring connector ═══════════════════════════════════════════════════════
   The line from the picked segment to the detail panel, and a dot where it
   lands. It is an overlay in the overview's own pixel space: both ends are
   worked out by the page from the layout and the turn the ring is heading
   for, so nothing here reads a transform that is still moving.

   It draws itself in by running a dash along its length while it fades up,
   and fades out when the ring goes back to rest. */

import { computed } from 'vue'

import { connectorPath, type ConnectorPoint } from '../connectorGeometry'

const props = defineProps<{
  from: ConnectorPoint
  to: ConnectorPoint
  /** the dimension's colour */
  color: string
  /** true while the ring has a dimension picked */
  open: boolean
}>()

const d = computed(() => connectorPath(props.from, props.to))
</script>

<template>
  <svg class="connector" :class="{ 'is-open': props.open }" aria-hidden="true" focusable="false">
    <path class="connector-line" :d="d" pathLength="1" :style="{ stroke: props.color }" />
    <circle class="connector-dot" :cx="props.to.x" :cy="props.to.y" r="3.5" :style="{ fill: props.color }" />
  </svg>
</template>

<style scoped>
.connector {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  overflow: visible;
  pointer-events: none;
  opacity: 0;
  transition: opacity var(--duration-base) var(--ease-out);
}

.connector.is-open {
  opacity: 1;
}

/* pathLength="1" makes the whole line one dash: pulling the offset back hides
   it, bringing it to zero draws it from the segment's edge */
.connector-line {
  fill: none;
  stroke-width: 1.5;
  stroke-opacity: 0.55;
  /* butt caps: with the dash pulled back to nothing, a round cap would still
     leave a dot at the start */
  stroke-linecap: butt;
  stroke-dasharray: 1;
  stroke-dashoffset: 1;
  transition: stroke-dashoffset var(--duration-slow) var(--ease-out);
}

.connector.is-open .connector-line {
  stroke-dashoffset: 0;
}

.connector-dot {
  fill-opacity: 0.9;
  opacity: 0;
  transition: opacity var(--duration-fast) var(--ease-out);
}

.connector.is-open .connector-dot {
  opacity: 1;
  transition-delay: var(--duration-slow);
}

@media (prefers-reduced-motion: reduce) {
  .connector,
  .connector-line,
  .connector-dot {
    transition: none;
  }
}
</style>
