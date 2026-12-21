<script setup lang="ts">
/* ══ Data sources, coverage and limits ════════════════════════════════════
   This is where the record says what it is built from and where it falls
   short. Every source the backend knows is listed, including the small
   ones; every limit is stated in the backend's own words.

   Each fact is stated once. The scoring versions, the date the data runs to
   and the AI setting are shown here and not again elsewhere on the page. */
import { computed, onMounted, ref } from 'vue'

import { Layers, Smartphone, Watch, type LucideIcon } from 'lucide-vue-next'

import StatusPill from './StatusPill.vue'
import { asApiError, type ApiError } from '../api/client'
import { fetchV3Coverage, fetchV3Devices, type V3Coverage, type V3Devices } from '../api/v3'
import type { AiStatus } from '../api/types'
import { fetchAiStatus } from '../api/ai'
import {
  coverageSummary,
  groupSources,
  kindLabel,
  limitationOf,
  limitedComparability,
  sourceDetail,
  type SourceGroup,
} from '../recordModel'
import { formatDate, formatDateRange, formatCount, formatPercentRatio } from '../utils/format'

const coverage = ref<V3Coverage | null>(null)
const devices = ref<V3Devices | null>(null)
const ai = ref<AiStatus | null>(null)
const loading = ref(true)
const error = ref<ApiError | null>(null)
/* the device list is the slow call and nothing above it depends on it, so
   the facts show as soon as the coverage arrives and the sources follow */
const sourcesPending = ref(false)
const sourcesError = ref<ApiError | null>(null)

const summary = computed(() => coverageSummary(coverage.value))
const sources = computed(() => groupSources(devices.value))
const limited = computed(() => limitedComparability(devices.value))
const transitions = computed(() => devices.value?.watch_transitions ?? [])
const totalRecords = computed(() => sources.value.reduce((sum, group) => sum + group.records, 0))

const aiText = computed(() => {
  if (!ai.value?.enabled) return '未启用'
  if (!ai.value.configured) return '已启用，未配置模型'
  return '已启用'
})

/* A source the backend does not classify as a watch or a phone is drawn
   neutrally. Guessing a glyph for it would claim more than the data says. */
function kindIcon(group: SourceGroup): LucideIcon {
  if (group.kind === 'watch') return Watch
  if (group.kind === 'iphone') return Smartphone
  return Layers
}

async function load(): Promise<void> {
  loading.value = true
  error.value = null
  sourcesError.value = null
  sourcesPending.value = true
  try {
    /* the two fast calls first: the record's own facts depend on them alone */
    const [cov, aiStatus] = await Promise.all([fetchV3Coverage(), fetchAiStatus()])
    coverage.value = cov
    ai.value = aiStatus
  } catch (caught) {
    error.value = asApiError(caught)
  } finally {
    loading.value = false
  }
  /* the devices call is slow and independent; a failure there must not hide
     the facts that are already on screen */
  try {
    devices.value = await fetchV3Devices()
  } catch (caught) {
    sourcesError.value = asApiError(caught)
  } finally {
    sourcesPending.value = false
  }
}

onMounted(load)
</script>

<template>
  <section class="record glass-card">
    <div class="section-head">
      <div>
        <h2>数据来源与覆盖</h2>
        <p>档案由哪些设备写入、覆盖到哪天、哪些指标不够。</p>
      </div>
    </div>

    <p v-if="loading" class="muted" role="status">正在读取数据来源与覆盖…</p>
    <p v-else-if="error" class="notice notice-danger" role="alert">数据来源暂不可用：{{ error.message }}</p>

    <template v-else-if="summary">
      <!-- the record's own facts, each once -->
      <dl class="record-facts">
        <div>
          <dt>数据截至</dt>
          <dd>{{ formatDate(summary.asOf) }}</dd>
        </div>
        <div>
          <dt>近 {{ summary.windowDays }} 天数据充分</dt>
          <dd>{{ summary.sufficient }} / {{ summary.total }} 项</dd>
        </div>
        <div>
          <dt>记录总数</dt>
          <!-- the count comes from the slow device list: no figure until it
               has arrived, rather than a zero that looks like a real count -->
          <dd>{{ sourcesPending || sourcesError ? '—' : formatCount(totalRecords) }}</dd>
        </div>
        <div>
          <dt>评分算法</dt>
          <dd>{{ coverage?.algorithm_version }} · {{ coverage?.rule_version }}</dd>
        </div>
        <div>
          <dt>AI</dt>
          <dd>{{ aiText }}</dd>
        </div>
      </dl>
      <p v-if="ai?.privacy_notice" class="muted">AI 读取范围：{{ ai.privacy_notice }}</p>

      <!-- every source, including the ones with three records -->
      <div class="record-block">
        <h3>数据来源<template v-if="!sourcesPending && !sourcesError">（{{ sources.length }} 个）</template></h3>
        <p v-if="sourcesError" class="notice notice-danger" role="alert">
          数据来源暂不可用：{{ sourcesError.message }}。上方的数据截至与覆盖不受影响。
        </p>
        <p v-else-if="sourcesPending" class="muted" role="status">正在读取数据来源…</p>
        <ul class="source-list">
          <li v-for="group in sources" :key="group.name" class="source-row">
            <component :is="kindIcon(group)" class="source-icon" :size="16" :stroke-width="1.75" aria-hidden="true" />
            <div class="source-main">
              <span class="source-name">{{ group.name }}</span>
              <span class="source-meta">
                {{ kindLabel(group.kind) }}<template v-if="sourceDetail(group)"> · {{ sourceDetail(group) }}</template>
              </span>
            </div>
            <span class="source-records">{{ formatCount(group.records) }} 条</span>
            <span class="source-dates">{{ formatDateRange(group.firstDate, group.lastDate) }}</span>
          </li>
        </ul>
      </div>

      <!-- what the data cannot tell: never filled in, never hidden -->
      <div v-if="summary.limited.length" class="record-block">
        <h3>数据不足或稀疏的指标（{{ summary.limited.length }} 项）</h3>
        <div class="table-wrap">
          <table class="record-table">
            <thead>
              <tr>
                <th>指标</th>
                <th class="numeric">近 {{ summary.windowDays }} 天</th>
                <th class="numeric">累计天</th>
                <th class="numeric">最低要求</th>
                <th>状态</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="item in summary.limited" :key="item.metric">
                <td>{{ item.label }}</td>
                <td class="numeric">{{ item.recent_valid_days }} / {{ item.recent_window_days }}（{{ formatPercentRatio(item.recent_coverage_ratio) }}）</td>
                <td class="numeric">{{ formatCount(item.total_valid_days) }}</td>
                <td class="numeric">{{ item.minimum_valid_days }}</td>
                <td>
                  <StatusPill :text="limitationOf(item)" :tone="item.sufficient ? 'muted' : 'warning'" />
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>

      <!-- history that cannot be compared across the record, and why -->
      <div v-if="limited.length || transitions.length" class="record-block">
        <h3>设备变化与可比性</h3>
        <ul class="note-list">
          <li v-for="t in transitions" :key="`${t.from}-${t.to}`">
            <strong>{{ t.from }} → {{ t.to }}</strong>：{{ formatDate(t.to_first_date) }} 起，共存 {{ formatDate(t.overlap_start) }} – {{ formatDate(t.overlap_end) }}。{{ t.note }}
          </li>
          <li v-for="item in limited" :key="item.metric">
            <strong>{{ item.metric }}</strong>：{{ item.note }}
          </li>
        </ul>
        <p v-if="devices?.watch_device_handover_note" class="muted">{{ devices.watch_device_handover_note }}</p>
      </div>
    </template>
  </section>
</template>

<style scoped>
.record {
  display: grid;
  gap: var(--space-5);
  min-width: 0;
}

.record-facts {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(170px, 1fr));
  gap: var(--space-3) var(--space-5);
  margin: 0;
}

.record-facts div {
  min-width: 0;
}

.record-facts dt {
  color: var(--color-text-secondary);
  font-size: var(--font-size-xs);
}

.record-facts dd {
  margin: var(--space-1) 0 0;
  color: var(--color-text-primary);
  font-size: var(--font-size-sm);
  font-weight: var(--font-weight-semibold);
  overflow-wrap: anywhere;
}

.record-block {
  display: grid;
  gap: var(--space-3);
  padding-top: var(--space-4);
  border-top: 1px solid var(--color-border);
}

.record-block h3 {
  margin: 0;
  color: var(--color-text-primary);
  font-size: var(--font-size-md);
}

.source-list,
.note-list {
  display: grid;
  gap: var(--space-2);
  margin: 0;
  padding: 0;
  list-style: none;
  color: var(--color-text-secondary);
  font-size: var(--font-size-sm);
  line-height: var(--line-normal);
}

.source-row {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr) auto auto;
  align-items: center;
  gap: var(--space-3);
}

.source-icon {
  color: var(--color-text-tertiary);
}

.source-main {
  display: grid;
  min-width: 0;
}

.source-name {
  color: var(--color-text-primary);
  overflow-wrap: anywhere;
}

.source-meta {
  color: var(--color-text-secondary);
  font-size: var(--font-size-xs);
  overflow-wrap: anywhere;
}

.source-records,
.source-dates {
  color: var(--color-text-secondary);
  font-size: var(--font-size-xs);
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
}

.table-wrap {
  overflow-x: auto;
}

.record-table {
  width: 100%;
  min-width: 640px;
  border-collapse: collapse;
  font-size: var(--font-size-sm);
}

.record-table th,
.record-table td {
  padding: var(--space-2) var(--space-3);
  border-bottom: 1px solid var(--color-border);
  text-align: left;
}

.record-table th {
  color: var(--color-text-secondary);
  font-size: var(--font-size-xs);
  font-weight: var(--font-weight-semibold);
}

.record-table .numeric {
  text-align: right;
  font-variant-numeric: tabular-nums;
}

.muted {
  margin: 0;
  color: var(--color-text-secondary);
  font-size: var(--font-size-sm);
  line-height: var(--line-normal);
}

@media (max-width: 640px) {
  .source-row {
    grid-template-columns: auto minmax(0, 1fr);
  }

  .source-records,
  .source-dates {
    grid-column: 2;
  }
}
</style>
