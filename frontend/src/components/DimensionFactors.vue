<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { ChevronRight } from 'lucide-vue-next'

import { asApiError, type ApiError } from '../api/client'
import { fetchV3Dimension, type V3DimensionDetail, type V3DimensionKey, type V3Factor } from '../api/v3'
import { navigate } from '../router'
import { formatMetricValue } from '../utils/format'
import { exclusionLabel } from '../v3Constants'

/* The factors of the picked dimension, shown under the ring in place of the
   overview cards. Everything is read from the stored factor results: the
   frontend does not compute, rescale or fill in a score. */

const props = defineProps<{ dimensionKey: V3DimensionKey }>()

/* a dimension already looked at this visit is not fetched again */
const cache = new Map<string, V3DimensionDetail>()
const detail = ref<V3DimensionDetail | null>(null)
const loading = ref(false)
const error = ref<ApiError | null>(null)
const expanded = ref(false)
let sequence = 0

async function load(): Promise<void> {
  const key = props.dimensionKey
  const cached = cache.get(key)
  if (cached) {
    detail.value = cached
    error.value = null
    loading.value = false
    return
  }
  const requestId = ++sequence
  loading.value = true
  error.value = null
  try {
    const data = await fetchV3Dimension(key)
    if (requestId !== sequence) return
    cache.set(key, data)
    detail.value = data
  } catch (caught) {
    if (requestId !== sequence) return
    error.value = asApiError(caught)
    detail.value = null
  } finally {
    if (requestId === sequence) loading.value = false
  }
}

watch(
  () => props.dimensionKey,
  () => {
    expanded.value = false
    void load()
  },
  { immediate: true },
)

/* Scored factors first, heaviest first. Factors of equal weight keep the order
   the backend declares them in, so the list does not reshuffle when a score
   moves: Array.prototype.sort is stable and no other key is compared. */
const ordered = computed<V3Factor[]>(() => {
  const items = [...(detail.value?.factors ?? [])]
  return items.sort(
    (a, b) =>
      Number(b.included_in_dimension) - Number(a.included_in_dimension) ||
      b.weight - a.weight,
  )
})

/* the three that carry the most weight, scored ones first. A dimension whose
   factors all failed to score still shows three, each with its reason, which
   is more use than an empty message */
const shown = computed(() => (expanded.value ? ordered.value : ordered.value.slice(0, 3)))
const hiddenCount = computed(() => ordered.value.length - shown.value.length)

/* only what is specific to this dimension; the general notes are on the page */
const ownCaveats = computed(() => {
  const general = new Set(detail.value?.evaluation.caveats ?? [])
  return (detail.value?.dimension.caveats ?? []).filter((c) => !general.has(c))
})

function open(factor: V3Factor): void {
  if (factor.metric) navigate(`/metric/${factor.metric}`)
  else navigate(`/factor/${props.dimensionKey}/${factor.factor_key}`)
}

/* A composite factor's current value is its score in the unit "分", so
   printing both would show the same number twice. A factor without data has
   nothing to print either. */
function showsValue(factor: V3Factor): boolean {
  return factor.method !== 'inferred_composite' && factor.current_value !== null && factor.current_value !== undefined
}
</script>

<template>
  <section class="factors" :aria-label="`${detail?.dimension.label ?? '维度'}的因子`" :aria-busy="loading">
    <p v-if="error" class="notice notice-danger" role="alert">{{ error.message }}</p>

    <template v-else-if="detail">
      <ul v-if="shown.length" class="factor-list">
        <li v-for="factor in shown" :key="factor.factor_key">
          <button type="button" class="factor glass-card" @click="open(factor)">
            <span class="factor-name">{{ factor.factor_name }}</span>

            <span v-if="factor.score !== null" class="factor-score">
              <strong>{{ factor.score.toFixed(1) }}</strong><small>/ 10</small>
            </span>
            <span v-else class="factor-unscored">未评分</span>

            <span v-if="showsValue(factor)" class="factor-value">
              {{ formatMetricValue(factor.current_value, factor.unit) }}
            </span>

            <span class="factor-state">
              {{ factor.score !== null ? factor.rating : exclusionLabel(factor.exclusion_reason) }}
            </span>

            <ChevronRight class="factor-go" :size="16" :stroke-width="1.75" aria-hidden="true" />
          </button>
        </li>
      </ul>
      <p v-else class="muted">这个维度没有可展示的因子。</p>

      <button v-if="hiddenCount > 0" type="button" class="btn btn-small more" @click="expanded = true">
        查看全部 {{ ordered.length }} 个因子
      </button>
      <button v-else-if="expanded && ordered.length > 3" type="button" class="btn btn-small more" @click="expanded = false">
        收起
      </button>

      <p v-for="caveat in ownCaveats" :key="caveat" class="notice notice-warning">{{ caveat }}</p>
    </template>

    <p v-else-if="loading" class="muted" role="status">正在读取这个维度的因子…</p>
  </section>
</template>

<style scoped>
.factors {
  display: grid;
  gap: var(--space-3);
}

.factor-list {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: var(--space-4);
  margin: 0;
  padding: 0;
  list-style: none;
}

/* a control in a grid stretches to the column by default; this one is as wide
   as its label */
.more {
  justify-self: start;
}

.factor {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  align-items: center;
  gap: var(--space-1) var(--space-3);
  width: 100%;
  padding: var(--space-4) var(--space-5);
  text-align: left;
  cursor: pointer;
  transition: transform var(--duration-base) var(--ease-out),
    border-color var(--duration-base) var(--ease-out);
}

.factor:hover {
  transform: translateY(-2px);
  border-color: color-mix(in srgb, var(--color-accent) 45%, transparent);
}

.factor-name {
  grid-column: 1;
  color: var(--color-text-primary);
  font-size: var(--font-size-md);
  font-weight: var(--font-weight-semibold);
  line-height: var(--line-tight);
}

.factor-score {
  grid-column: 1;
  display: flex;
  align-items: baseline;
  gap: var(--space-1);
  color: var(--color-text-primary);
  font-variant-numeric: tabular-nums;
}

.factor-score strong {
  font-size: var(--font-size-xl);
  font-weight: var(--font-weight-semibold);
  line-height: var(--line-tight);
}

.factor-score small,
.factor-value,
.factor-state {
  color: var(--color-text-secondary);
  font-size: var(--font-size-sm);
  line-height: var(--line-normal);
}

.factor-value {
  grid-column: 1;
  font-variant-numeric: tabular-nums;
}

.factor-state {
  grid-column: 1;
  color: var(--color-text-tertiary);
  font-size: var(--font-size-xs);
}

.factor-unscored {
  grid-column: 1;
  color: var(--color-text-tertiary);
  font-size: var(--font-size-sm);
  font-weight: var(--font-weight-medium);
}

.factor-go {
  grid-column: 2;
  grid-row: 1 / span 4;
  align-self: center;
  color: var(--color-text-tertiary);
}

@media (max-width: 980px) {
  .factor-list {
    grid-template-columns: 1fr;
  }
}
</style>
