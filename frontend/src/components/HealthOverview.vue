<script setup lang="ts">
/* ══ Health overview ══════════════════════════════════════════════════════
   The ring, the detail panel beside it, and what sits under both.

   The ring slides and turns, the connector follows, the panel opens and the
   area below changes: all four read the same two numbers, computed here.
   Which dimension is picked, and the angle the ring has to be at for that
   dimension to face three o'clock. The ring and the connector are then drawn
   from those numbers in the same frame, so the line never trails the segment
   it belongs to.

   The angle is kept as a running total rather than recomputed from zero:
   switching from one dimension to another turns the short way round instead
   of unwinding first, and a burst of clicks ends on the last one because
   every click retargets from where the ring already is. */

import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'

import DimensionDetailPanel from './DimensionDetailPanel.vue'
import OverviewSummary from './OverviewSummary.vue'
import RingConnector from './RingConnector.vue'
import WeightedHealthRing from './WeightedHealthRing.vue'
import { useDimensionDetail } from '../composables/useDimensionDetail'
import { dimensionColor } from '../dimensionColors'
import { orderedFactors } from '../factorOrder'
import { connectorEnds, overviewLayout, ringHeight } from '../healthLayout'
import { restTurn, spansFor, turnFor } from '../ringGeometry'
import type { ConnectorPoint } from '../connectorGeometry'
import type { V3Dimension, V3DimensionKey, V3Highlight } from '../api/v3'

/* How far above the ring's centre line the panel's top edge sits. Fixed, so
   the panel's top never moves when its content arrives or changes; the
   connector lands on its left edge level with the ring's centre, which is
   always inside the panel. */
const PANEL_ANCHOR = 44

const props = defineProps<{
  dimensions: V3Dimension[]
  overallScore: number | null
  /** the picked dimension's key, or null */
  selected: V3DimensionKey | null
  /** the changes shown under the ring while nothing is picked */
  changes: V3Highlight[]
  /** the day the scores are from */
  date: string
}>()

const emit = defineEmits<{ 'update:selected': [key: V3DimensionKey | null] }>()

/* ── how wide the stage is ─────────────────────────────────────────────── */
const stage = ref<HTMLElement | null>(null)
const width = ref(0)

function measure(): void {
  const box = stage.value?.getBoundingClientRect()
  if (box && box.width > 0) width.value = box.width
}

let observer: ResizeObserver | null = null
onMounted(() => {
  measure()
  if (typeof ResizeObserver === 'undefined' || !stage.value) return
  observer = new ResizeObserver(measure)
  observer.observe(stage.value)
})
onBeforeUnmount(() => observer?.disconnect())

/* ── what is picked, and where the ring has to turn to ─────────────────── */
const spans = computed(() => spansFor(props.dimensions.map((d) => d.weight)))
/* a key the backend does not know is no selection, not an empty one */
const index = computed(() => {
  if (!props.selected) return null
  const i = props.dimensions.findIndex((d) => d.dimension_key === props.selected)
  return i < 0 ? null : i
})
const picked = computed<V3Dimension | null>(() =>
  index.value === null ? null : props.dimensions[index.value] ?? null,
)
const open = computed(() => picked.value !== null)

const turn = ref(0)
watch(
  index,
  (i) => {
    if (i === null) {
      turn.value = restTurn(turn.value)
      return
    }
    const span = spans.value[i]
    if (span) turn.value = turnFor(span, turn.value)
  },
  /* synchronous: the ring must never be drawn with one dimension picked and
     another one's angle */
  { immediate: true, flush: 'sync' },
)

/* ── what stays on screen while the panel closes ───────────────────────── */
/* Closing is a fade, not a cut, so the last dimension and the last line are
   kept until the next pick replaces them. */
const shown = ref<V3Dimension | null>(null)
watch(picked, (d) => { if (d) shown.value = d }, { immediate: true, flush: 'sync' })

const layout = computed(() => overviewLayout(width.value))
const ends = computed(() => (open.value ? connectorEnds(width.value, layout.value) : null))
const shownEnds = ref<{ from: ConnectorPoint; to: ConnectorPoint } | null>(null)
watch(ends, (v) => { if (v) shownEnds.value = v }, { immediate: true, flush: 'sync' })

/* The panel's factor digest and the factor cards below read the same payload
   through one request per dimension. */
const { detail } = useDimensionDetail(computed<V3DimensionKey | null>(() => props.selected))
const digest = computed(() =>
  orderedFactors(detail.value?.factors ?? []).filter((f) => f.score !== null).slice(0, 3),
)

/* Beside the ring the panel floats at the right edge, clear of the flow, so
   opening it costs no layout at all and the ring's slide is the only thing
   that moves. Under the ring it is in the flow while it is open and folds
   away when it closes. */
const panelStyle = computed(() =>
  layout.value.sideBySide
    ? { width: `${layout.value.panelWidth}px`, top: `${ringHeight(layout.value) / 2 - PANEL_ANCHOR}px` }
    : undefined,
)
</script>

<template>
  <div class="overview">
    <section class="overview-card glass-card" aria-label="四维评分">
      <div ref="stage" class="overview-stage" :class="{ 'is-side': layout.sideBySide }">
        <WeightedHealthRing
          :dimensions="props.dimensions"
          :overall-score="props.overallScore"
          :selected="props.selected"
          :turn="turn"
          :shift="layout.shift"
          :ring-width="layout.ringWidth"
          @update:selected="emit('update:selected', $event)"
        >
          <template #foot>
            <p class="ring-date">数据截至 {{ props.date }}</p>
          </template>
        </WeightedHealthRing>

        <div v-if="shown" class="overview-panel" :class="{ 'is-open': open, 'is-side': layout.sideBySide }" :style="panelStyle">
          <div class="overview-clip">
            <DimensionDetailPanel class="overview-body" :dimension="shown" :factors="digest" :open="open" />
          </div>
        </div>

        <RingConnector
          v-if="shownEnds && layout.sideBySide"
          :from="shownEnds.from"
          :to="shownEnds.to"
          :color="dimensionColor(shown?.dimension_key)"
          :open="open"
        />
      </div>
    </section>

    <OverviewSummary :changes="props.changes" :dimension-key="props.selected" />
  </div>
</template>

<style scoped>
.overview {
  display: grid;
  gap: var(--space-6);
}

.overview-card {
  padding: var(--space-5) clamp(var(--space-4), 3vw, var(--space-8)) var(--space-4);
}

.overview-stage {
  position: relative;
  display: grid;
}

.overview-panel.is-side {
  position: absolute;
  right: 0;
  /* the connector's dot lands on this edge, so the text starts a little
     inside it rather than under the dot */
  padding-left: var(--space-3);
}

/* under the ring the panel takes room only while it is open, and gives it
   back at once.

   Measured: animating `grid-template-rows` here changed the stage's height
   on 12 frames in 188 ms while the panel closed, so every frame of that
   motion reflowed the page under it. A fold that is not animated costs one
   layout instead of twelve; the content still fades, and the ring's own
   motion is on transform and opacity as before. */
.overview-panel:not(.is-side) {
  display: grid;
  grid-template-rows: 0fr;
}

.overview-panel:not(.is-side).is-open {
  grid-template-rows: 1fr;
}

.overview-clip {
  min-height: 0;
  overflow: hidden;
}

/* the same gap the layout leaves between ring and panel beside it */
.overview-panel:not(.is-side) .overview-body {
  margin-top: var(--space-6);
}

.ring-date {
  margin: 0;
  color: var(--color-text-secondary);
  font-size: var(--font-size-sm);
  font-weight: var(--font-weight-semibold);
}
</style>
