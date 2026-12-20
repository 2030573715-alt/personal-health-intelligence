<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'

import HealthStatus from '../components/HealthStatus.vue'
import PageHeading from '../components/PageHeading.vue'
import StatePanel from '../components/StatePanel.vue'
import V3RecordSummary from '../components/V3RecordSummary.vue'
import StatusPill from '../components/StatusPill.vue'
import { asApiError, type ApiError } from '../api/client'
import { fetchMetrics } from '../api/healthData'
import { fetchImports, uploadAppleHealth } from '../api/imports'
import type { ImportBatch, ImportBatchList, MetricDefinition } from '../api/types'
import { DIMENSION_BY_CODE, dimensionForMetric } from '../constants'
import {
  formatBytes,
  formatCount,
  formatDate,
  formatDateRange,
  formatDateTime,
  formatPercentRatio,
  parseBackendDateTime,
  unitLabel,
} from '../utils/format'
import { importStatusLabel, importStatusTone } from '../utils/labels'

const metrics = ref<MetricDefinition[]>([])
const imports = ref<ImportBatchList | null>(null)
const loading = ref(true)
const error = ref<ApiError | null>(null)
let sequence = 0

const fileInput = ref<HTMLInputElement | null>(null)
const selectedFile = ref<File | null>(null)
const uploading = ref(false)
const uploadError = ref<ApiError | null>(null)
const uploadMessage = ref('')
const uploadSuccess = ref<ImportBatch | null>(null)

const availableMetrics = computed(() => metrics.value.filter((item) => item.available))
const coreMetrics = computed(() => metrics.value.filter((item) => item.is_core))
const availableCore = computed(() => availableMetrics.value.filter((item) => item.is_core))
const totalSamples = computed(() => metrics.value.reduce((sum, item) => sum + item.sample_count, 0))
const metricDays = computed(() => metrics.value.reduce((sum, item) => sum + item.valid_days, 0))
const coverageRatio = computed(() =>
  metrics.value.length ? availableMetrics.value.length / metrics.value.length : 0,
)
const coverageLabel = computed(() => formatPercentRatio(coverageRatio.value))

const sortedImports = computed(() => {
  const items = imports.value?.items ?? []
  return [...items].sort((a, b) => {
    const aTime = parseBackendDateTime(a.started_at)?.getTime() ?? 0
    const bTime = parseBackendDateTime(b.started_at)?.getTime() ?? 0
    return bTime - aTime
  })
})
const latestImport = computed(() => sortedImports.value[0] ?? null)
const firstDataDate = computed(() => {
  const dates = metrics.value.map((item) => item.first_date).filter((value): value is string => Boolean(value)).sort()
  return dates[0] ?? null
})
const latestDataDate = computed(() => {
  const dates = metrics.value.map((item) => item.latest_date).filter((value): value is string => Boolean(value)).sort()
  return dates[dates.length - 1] ?? null
})

const latestImportTime = computed(() => {
  if (!latestImport.value) return '—'
  return formatDateTime(latestImport.value.finished_at ?? latestImport.value.started_at)
})

function dimensionName(metric: string): string {
  const code = dimensionForMetric(metric)
  return code ? DIMENSION_BY_CODE[code].label : '其他'
}

function onFileChange(event: Event): void {
  const input = event.target as HTMLInputElement
  selectedFile.value = input.files?.[0] ?? null
  uploadError.value = null
  uploadMessage.value = ''
  uploadSuccess.value = null
}

function batchIdOf(errorValue: ApiError | null): number | null {
  const value = errorValue?.details?.batch_id
  return typeof value === 'number' ? value : null
}

async function loadData(showBusy = true): Promise<void> {
  const requestId = ++sequence
  if (showBusy) {
    loading.value = true
    error.value = null
  }
  try {
    const [metricResponse, importResponse] = await Promise.all([
      fetchMetrics(),
      fetchImports(100, 0),
    ])
    if (requestId !== sequence) return
    metrics.value = metricResponse.items
    imports.value = importResponse
    error.value = null
  } catch (caught) {
    if (requestId !== sequence) return
    error.value = asApiError(caught)
  } finally {
    if (requestId === sequence) loading.value = false
  }
}

async function submitUpload(): Promise<void> {
  if (!selectedFile.value || uploading.value) return
  uploading.value = true
  uploadError.value = null
  uploadMessage.value = ''
  uploadSuccess.value = null
  try {
    const batch = await uploadAppleHealth(selectedFile.value)
    uploadSuccess.value = batch
    uploadMessage.value = `导入批次 #${batch.id} 已完成：读取 ${formatCount(batch.records_seen)} 条，新增 ${formatCount(batch.records_inserted)} 条，跳过重复 ${formatCount(batch.records_skipped_duplicate)} 条。`
    selectedFile.value = null
    if (fileInput.value) fileInput.value.value = ''
    await loadData(false)
  } catch (caught) {
    uploadError.value = asApiError(caught)
  } finally {
    uploading.value = false
  }
}

onMounted(() => {
  void loadData()
})
</script>

<template>
  <div class="view-stack">
    <PageHeading
      eyebrow="V3.0 · HEALTH RECORD"
      title="健康档案"
      description="查看数据档案、指标覆盖和导入历史，并把新的 Apple Health ZIP/XML 交给后端导入。档案只展示本地已有数据，不填写虚构的个人资料。"
    />

    <StatePanel v-if="loading" kind="loading" title="正在加载健康档案" />
    <StatePanel v-else-if="error" kind="error" :error="error" action-label="重新加载" @retry="loadData" />

    <template v-else>
      <V3RecordSummary />

      <section class="panel profile-hero">
        <div class="profile-copy">
          <p class="section-kicker">LOCAL HEALTH PROFILE</p>
          <h2>基于 Apple Health 的个人数据档案</h2>
          <p>
            当前档案由本地后端保存的每日指标、个人基线与趋势评估组成。数据只在本地使用；
            AI 仅在用户主动请求时读取任务所需的结构化摘要。
          </p>
        </div>
        <dl class="profile-meta">
          <div>
            <dt>数据日期范围</dt>
            <dd>{{ formatDateRange(firstDataDate, latestDataDate) }}</dd>
          </div>
          <div>
            <dt>最后数据日期</dt>
            <dd>{{ formatDate(latestDataDate) }}</dd>
          </div>
          <div>
            <dt>最后导入时间</dt>
            <dd>{{ latestImportTime }}</dd>
          </div>
        </dl>
      </section>

      <div class="stat-grid profile-stats">
        <div class="stat-card">
          <div class="stat-label">可用指标</div>
          <div class="stat-value">{{ availableMetrics.length }} / {{ metrics.length }}</div>
          <div class="stat-note">指标目录覆盖率 {{ coverageLabel }}</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">核心指标</div>
          <div class="stat-value">{{ availableCore.length }} / {{ coreMetrics.length }}</div>
          <div class="stat-note">其余为扩展指标</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">累计指标日记录</div>
          <div class="stat-value">{{ formatCount(metricDays) }}</div>
          <div class="stat-note">按 24 个指标的 daily_metrics 有值天数相加</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">指标日级样本合计</div>
          <div class="stat-value">{{ formatCount(totalSamples) }}</div>
          <div class="stat-note">按 metrics.items 的 sample_count 相加</div>
        </div>
      </div>

      <section class="panel">
        <div class="section-head">
          <div>
            <h2>指标档案</h2>
            <p>指标可用性与覆盖来自后端 /api/v1/metrics；这里的“可用”仅表示有历史记录，窗口是否充分请在趋势页查看。</p>
          </div>
        </div>
        <StatePanel
          v-if="!metrics.length"
          kind="empty"
          title="尚无指标档案"
          message="请先导入 Apple Health 数据并运行每日指标/评估重建。"
        />
        <div v-else class="table-scroll">
          <table class="data-table">
            <thead>
              <tr>
                <th>指标</th>
                <th>维度</th>
                <th>类型</th>
                <th>可用性</th>
                <th class="numeric">有效天</th>
                <th class="numeric">样本数</th>
                <th>最早数据</th>
                <th>最新数据</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="item in metrics" :key="item.key">
                <td>
                  <strong>{{ item.label }}</strong>
                  <div class="metric-key">{{ item.key }} · {{ unitLabel(item.unit) }}</div>
                </td>
                <td>{{ dimensionName(item.key) }}</td>
                <td>{{ item.is_core ? '核心' : '扩展' }}</td>
                <td>
                  <StatusPill
                    :text="item.available ? '可用' : '不可用'"
                    :tone="item.available ? 'positive' : 'muted'"
                  />
                </td>
                <td class="numeric">{{ formatCount(item.valid_days) }}</td>
                <td class="numeric">{{ formatCount(item.sample_count) }}</td>
                <td>{{ formatDate(item.first_date) }}</td>
                <td>{{ formatDate(item.latest_date) }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <section class="panel import-panel">
        <div class="section-head">
          <div>
            <h2>导入数据</h2>
            <p>通过后端真实导入接口上传 Apple Health ZIP/XML；导入是同步的，完成后会显示批次和记录数。</p>
          </div>
        </div>
        <div class="import-form">
          <label class="file-label" for="health-file">Apple Health 文件（.zip / .xml）</label>
          <div class="file-row">
            <input
              id="health-file"
              ref="fileInput"
              type="file"
              accept=".zip,.xml,application/zip,application/xml,text/xml"
              class="file-input"
              :disabled="uploading"
              @change="onFileChange"
            />
            <button
              type="button"
              class="btn btn-primary"
              :disabled="!selectedFile || uploading"
              @click="submitUpload"
            >
              {{ uploading ? '正在上传并导入…' : '上传并导入' }}
            </button>
          </div>
          <p v-if="selectedFile" class="file-meta">已选择：{{ selectedFile.name }} · {{ formatBytes(selectedFile.size) }}</p>
          <p class="import-note">
            浏览器上传适合较小的 ZIP/XML。大型导出包请使用项目 README 中的 CLI 导入命令；重复文件会按 source_hash 幂等跳过。
          </p>
        </div>

        <div v-if="uploadMessage" class="notice upload-success" role="status">
          {{ uploadMessage }}
        </div>
        <div v-if="uploadError" class="notice notice-danger upload-error" role="alert">
          <div>
            <strong>导入失败 · {{ uploadError.code }}：{{ uploadError.message }}</strong>
            <p v-if="batchIdOf(uploadError) !== null">失败批次 #{{ batchIdOf(uploadError) }}；历史列表保留了失败记录。</p>
          </div>
        </div>
        <div v-if="uploadSuccess" class="upload-summary">
          <StatusPill text="本次导入完成" tone="positive" />
          <span>读取 {{ formatCount(uploadSuccess.records_seen) }} · 新增 {{ formatCount(uploadSuccess.records_inserted) }} · 跳过重复 {{ formatCount(uploadSuccess.records_skipped_duplicate) }}</span>
          <span v-if="uploadSuccess.records_failed">失败 {{ formatCount(uploadSuccess.records_failed) }}</span>
        </div>
      </section>

      <section class="panel">
        <div class="section-head">
          <div>
            <h2>导入历史</h2>
            <p>共 {{ imports?.total ?? 0 }} 个批次；按开始时间倒序显示。</p>
          </div>
        </div>
        <StatePanel
          v-if="!sortedImports.length"
          kind="empty"
          title="尚无导入批次"
          message="上传 Apple Health 文件后，导入记录会显示在这里。"
        />
        <div v-else class="table-scroll">
          <table class="data-table imports-table">
            <thead>
              <tr>
                <th>批次 / 文件</th>
                <th>状态</th>
                <th>开始 / 完成</th>
                <th class="numeric">读取</th>
                <th class="numeric">新增</th>
                <th class="numeric">跳过重复</th>
                <th>错误摘要</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="item in sortedImports" :key="item.id">
                <td class="wrap-cell">
                  <strong>#{{ item.id }} · {{ item.file_name ?? '未知文件' }}</strong>
                  <div class="metric-key">{{ item.source_kind ?? '—' }} · {{ formatBytes(item.file_size_bytes) }}</div>
                </td>
                <td><StatusPill :text="importStatusLabel(item.status)" :tone="importStatusTone(item.status)" /></td>
                <td class="wrap-cell">
                  {{ formatDateTime(item.started_at) }}
                  <div class="metric-key">{{ item.finished_at ? formatDateTime(item.finished_at) : '—' }}</div>
                </td>
                <td class="numeric">{{ formatCount(item.records_seen) }}</td>
                <td class="numeric">{{ formatCount(item.records_inserted) }}</td>
                <td class="numeric">{{ formatCount(item.records_skipped_duplicate) }}</td>
                <td class="wrap-cell">{{ item.error_summary ?? '—' }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <HealthStatus />
    </template>
  </div>
</template>

<style scoped>
.profile-hero {
  display: grid;
  grid-template-columns: minmax(0, 1.35fr) minmax(250px, 1fr);
  gap: var(--space-5);
  align-items: start;
  border-color: var(--color-border);
  background: var(--color-surface-muted);
}

.profile-copy h2 {
  color: var(--color-text-primary);
  font-size: clamp(var(--font-size-xl), 2.5vw, var(--font-size-xl));
  letter-spacing: -0.02em;
}

.profile-copy p:last-child {
  margin-top: var(--space-3);
  color: var(--color-text-secondary);
  font-size: var(--font-size-sm);
  line-height: var(--line-relaxed);
}

.profile-meta {
  display: grid;
  gap: var(--space-3);
  margin: 0;
  padding: var(--space-4) var(--space-4);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  background: var(--color-surface-muted);
}

.profile-meta div {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  gap: var(--space-3);
  padding-bottom: var(--space-3);
  border-bottom: 1px solid var(--color-border);
}

.profile-meta div:last-child {
  padding-bottom: 0;
  border-bottom: 0;
}

.profile-meta dt {
  color: var(--color-text-secondary);
  font-size: var(--font-size-xs);
}

.profile-meta dd {
  margin: 0;
  color: var(--color-text-secondary);
  font-size: var(--font-size-sm);
  font-weight: var(--font-weight-semibold);
  text-align: right;
}

.profile-stats {
  grid-template-columns: repeat(4, minmax(0, 1fr));
}

.metric-key {
  margin-top: var(--space-1);
  color: var(--color-text-secondary);
  font-size: var(--font-size-xs);
  line-height: var(--line-normal);
}

.import-panel {
  border-color: var(--color-border);
}

.file-label {
  display: block;
  margin-bottom: var(--space-2);
  color: var(--color-text-secondary);
  font-size: var(--font-size-sm);
  font-weight: var(--font-weight-semibold);
}

.file-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-3);
}

.file-input {
  max-width: 100%;
  min-width: 0;
  color: var(--color-text-secondary);
  font-size: var(--font-size-sm);
}

.file-meta {
  margin-top: var(--space-2);
  color: var(--color-text-secondary);
  font-size: var(--font-size-sm);
}

.import-note {
  margin-top: var(--space-3);
  color: var(--color-text-secondary);
  font-size: var(--font-size-xs);
  line-height: var(--line-normal);
}

.upload-success {
  margin-top: var(--space-4);
  border-color: color-mix(in srgb, var(--color-success) 26%, transparent);
  background: var(--tone-good-bg);
  color: var(--tone-good-text);
}

.upload-error {
  margin-top: var(--space-4);
}

.upload-error p {
  margin-top: var(--space-1);
}

.upload-summary {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-2) var(--space-3);
  margin-top: var(--space-3);
  color: var(--color-text-secondary);
  font-size: var(--font-size-sm);
}

.imports-table {
  min-width: 960px;
}

@media (max-width: 960px) {
  .profile-hero {
    grid-template-columns: 1fr;
  }

  .profile-stats {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 560px) {
  .profile-stats {
    grid-template-columns: 1fr;
  }

  .profile-meta div {
    flex-direction: column;
    gap: 3px;
  }

  .profile-meta dd {
    text-align: left;
  }
}
</style>
