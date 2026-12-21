<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'

import PageHeading from '../components/PageHeading.vue'
import StatePanel from '../components/StatePanel.vue'
import TrendCardItem from '../components/TrendCardItem.vue'
import TrendEmptyItem from '../components/TrendEmptyItem.vue'
import { apiGet, asApiError, type ApiError } from '../api/client'
import { fetchBaselineBands, hasBaselineWindow, type BaselineBand } from '../api/baselines'
import { fetchV3Longevity, fetchV3Overview, type V3Dimension, type V3Longevity, type V3Window } from '../api/v3'
import { navigate, useRoute } from '../router'
import { buildTrendSections } from '../trendModel'
import { chartKindFor, type SeriesPoint } from '../trendCharts'
import { formatNumber } from '../utils/format'
import { V3_WINDOWS, V3_WINDOW_LABELS, normalizeV3Window } from '../v3Constants'

const route = useRoute()
const windowKey = computed<V3Window>(() => normalizeV3Window(route.value.query.window, '90'))
const payload = ref<V3Longevity | null>(null)
const dimensions = ref<V3Dimension[]>([])
const bands = ref<Map<string, BaselineBand | null>>(new Map())
const bandsPending = ref(false)
const sleepReference = ref<SeriesPoint[]>([])
const loading = ref(true)
const error = ref<ApiError | null>(null)
let sequence = 0

function setWindow(value: V3Window): void {
  navigate('/longevity', { window: value })
}

/* The sleep card shows the average sleep per day, so the window before this
   one has to be measured the same way. The backend's reference figure is a
   median, which is a different statistic, so the previous window's daily
   values are fetched and averaged the same way. */
async function fetchSleepReference(data: V3Longevity, window: string): Promise<SeriesPoint[]> {
  const sleep = data.groups.flatMap((group) => group.cards).find((card) => card.metric === 'sleep_total')
  if (!sleep?.period_start || sleep.reference_value === null) return []
  const end = new Date(`${sleep.period_start}T00:00:00Z`)
  end.setUTCDate(end.getUTCDate() - 1)
  const response = await apiGet<{ points: Array<{ local_date: string; value: number | null }> }>(
    '/api/v1/metrics/sleep_total/series',
    { window, end_date: end.toISOString().slice(0, 10) },
  )
  return response.points.map((point) => ({ date: point.local_date, value: point.value }))
}

/* The cards come from the data, and the bands are fetched after them: the
   page shows as soon as the metrics arrive, and each line picks up its band
   when it lands. A band is the reader's own range, not a figure on the card,
   so a line without one is still a true chart. */
async function load(): Promise<void> {
  const requestId = ++sequence
  loading.value = true
  error.value = null
  bandsPending.value = false
  sleepReference.value = []
  let metrics: string[] = []
  try {
    const [data, overview] = await Promise.all([fetchV3Longevity(windowKey.value), fetchV3Overview()])
    if (requestId !== sequence) return
    payload.value = data
    dimensions.value = overview.dimensions
    loading.value = false
    /* only a line carries a band, so only a line's metric is worth a
       baselines request: bars, dots and the stack would fetch one and never
       draw it */
    metrics = data.groups
      .flatMap((group) => group.cards)
      .filter((card) => chartKindFor(card.metric, card.sparkline) === 'line')
      .map((card) => card.metric)
    /* the sleep card's comparison; the page does not wait for it */
    void fetchSleepReference(data, windowKey.value)
      .then((points) => { if (requestId === sequence) sleepReference.value = points })
      .catch(() => { if (requestId === sequence) sleepReference.value = [] })
  } catch (caught) {
    if (requestId !== sequence) return
    error.value = asApiError(caught)
    payload.value = null
    loading.value = false
    return
  }

  if (!hasBaselineWindow(windowKey.value) || metrics.length === 0) {
    bands.value = new Map()
    bandsPending.value = false
    return
  }
  bandsPending.value = true
  const resolved = await fetchBaselineBands(metrics, windowKey.value)
  if (requestId !== sequence) return
  bands.value = new Map(metrics.map((metric, index) => [metric, resolved[index] ?? null]))
  bandsPending.value = false
}

watch(windowKey, () => void load(), { immediate: true })
onMounted(() => {
  if (!payload.value && !loading.value) void load()
})

const sections = computed(() => {
  if (!payload.value) return []
  return buildTrendSections({
    payload: payload.value,
    window: windowKey.value,
    dimensions: dimensions.value,
    bands: bands.value,
    bandsPending: bandsPending.value,
    sleepReference: sleepReference.value,
  })
})

const annualByMetric = computed(() => {
  const map = new Map<string, { label: string; unit: string; years: Array<{ year: number; value: number; median: number; days: number; complete: boolean; statistic: string }> }>()
  for (const row of payload.value?.annual_trends ?? []) {
    const item = map.get(row.metric) ?? { label: row.label, unit: row.unit, years: [] }
    item.years.push({ year: row.year, value: row.value, median: row.median, days: row.valid_days, complete: row.is_complete, statistic: row.statistic })
    map.set(row.metric, item)
  }
  return [...map.entries()]
})

function openMetric(metric: string): void {
  navigate(`/metric/${metric}`, { window: windowKey.value })
}
</script>

<template>
  <div class="view-stack">
    <PageHeading title="长期趋势" />

    <div class="window-tabs" role="group" aria-label="长期趋势时间窗口">
      <button
        v-for="item in V3_WINDOWS"
        :key="item"
        type="button"
        class="window-tab"
        :class="{ active: item === windowKey }"
        :aria-pressed="item === windowKey"
        @click="setWindow(item)"
      >
        {{ V3_WINDOW_LABELS[item] }}
      </button>
    </div>

    <StatePanel v-if="loading" kind="loading" />
    <StatePanel v-else-if="error" kind="error" :error="error" action-label="重新加载" @retry="load" />

    <template v-else-if="payload">
      <section v-for="section in sections" :key="section.key" class="trend-group">
        <div class="group-head">
          <h2>{{ section.label }}</h2>
          <span>{{ section.cards.length }} 张卡片</span>
        </div>
        <div class="card-grid">
          <TrendCardItem
            v-for="card in section.cards"
            :key="card.key"
            :card="card"
            @open="openMetric"
          />
        </div>
        <!-- the metrics with nothing to show are gathered at the end, so they
             do not take the place of the ones that have something -->
        <div v-if="section.emptyCards.length" class="empty-strip">
          <span class="empty-strip-label">{{ section.emptyCards.length }} 项无记录</span>
          <div class="empty-strip-items">
            <TrendEmptyItem v-for="card in section.emptyCards" :key="card.key" :card="card" />
          </div>
        </div>
      </section>

      <section class="annual-panel glass-card">
        <div class="section-head">
          <div>
            <h2>年度独立复算（2024–2026）</h2>
            <p>年度值按日历年独立计算；不完整年度与设备切换均已标注。</p>
          </div>
        </div>
        <div class="annual-scroll">
          <table class="annual-table">
            <thead>
              <tr><th>指标</th><th>年</th><th>统计</th><th>年度值</th><th>中位</th><th>有效天</th><th>年度完整性</th></tr>
            </thead>
            <tbody>
              <template v-for="[metric, item] in annualByMetric" :key="metric">
                <tr v-for="year in item.years" :key="year.year">
                  <td>{{ item.label }}</td>
                  <td>{{ year.year }}</td>
                  <td>{{ year.statistic === 'sum' ? '日值之和' : '日均值 mean' }}</td>
                  <td>{{ formatNumber(year.value, 2) }} {{ item.unit }}</td>
                  <td>{{ formatNumber(year.median, 2) }}</td>
                  <td>{{ year.days }}</td>
                  <td>
                    <span class="completeness" :class="{ partial: !year.complete }">
                      {{ year.complete ? '完整年度' : '不完整年度' }}
                    </span>
                  </td>
                </tr>
              </template>
            </tbody>
          </table>
        </div>
        <ul class="notes">
          <li v-for="note in payload.annual_notes" :key="note">{{ note }}</li>
          <li>{{ payload.device_note }}</li>
        </ul>
      </section>
    </template>
  </div>
</template>

<style scoped>
.trend-group {
  display: grid;
  gap: var(--space-3);
}

.group-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: var(--space-4);
}

.group-head h2 {
  margin: 0;
  color: var(--color-text-primary);
  font-size: var(--font-size-lg);
  font-weight: var(--font-weight-semibold);
}

.group-head span {
  color: var(--color-text-tertiary);
  font-size: var(--font-size-xs);
}

.card-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: var(--space-4);
}

.empty-strip {
  display: flex;
  align-items: flex-start;
  gap: var(--space-3);
  padding-top: var(--space-3);
  border-top: 1px dashed var(--color-border);
}

.empty-strip-label {
  flex: none;
  padding-top: var(--space-3);
  color: var(--color-text-tertiary);
  font-size: var(--font-size-xs);
  white-space: nowrap;
}

.empty-strip-items {
  display: grid;
  flex: 1;
  min-width: 0;
  /* auto-fill, not auto-fit: an empty track keeps its width, so one item
     stays the size of one item instead of stretching across the row */
  grid-template-columns: repeat(auto-fill, minmax(220px, 1fr));
  gap: var(--space-3);
}

.annual-panel {
  display: grid;
  gap: var(--space-3);
}

.annual-scroll {
  overflow-x: auto;
}

.annual-table {
  width: 100%;
  min-width: 720px;
  border-collapse: collapse;
  font-size: var(--font-size-sm);
}

.annual-table th {
  padding: var(--space-2);
  border-bottom: 1px solid var(--color-border);
  color: var(--color-text-secondary);
  font-size: var(--font-size-xs);
  font-weight: var(--font-weight-medium);
  text-align: left;
}

.annual-table td {
  padding: var(--space-2);
  border-bottom: 1px solid var(--color-border);
  font-variant-numeric: tabular-nums;
}

.completeness {
  display: inline-block;
  padding: 2px 7px;
  border-radius: var(--radius-pill);
  background: var(--tone-good-bg);
  color: var(--tone-good-text);
  font-size: var(--font-size-xs);
  white-space: nowrap;
}

.completeness.partial {
  background: var(--tone-warn-bg);
  color: var(--tone-warn-text);
}

.notes {
  display: grid;
  gap: var(--space-1);
  margin: 0;
  padding-left: var(--space-4);
  color: var(--color-text-tertiary);
  font-size: var(--font-size-xs);
  line-height: var(--line-relaxed);
}

@media (max-width: 1100px) {
  .card-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 650px) {
  .card-grid {
    grid-template-columns: minmax(0, 1fr);
  }

  .empty-strip {
    flex-direction: column;
    gap: var(--space-2);
  }
}
</style>
