<script setup lang="ts">
import { onMounted, ref } from 'vue'
import {
  ElAlert,
  ElButton,
  ElCard,
  ElDescriptions,
  ElDescriptionsItem,
  ElTag,
} from 'element-plus'

import { fetchHealth, type HealthResponse } from '../api/health'

const health = ref<HealthResponse | null>(null)
const loading = ref(false)
const error = ref<string | null>(null)

function formatTime(value: string): string {
  const date = new Date(value)
  return Number.isNaN(date.getTime())
    ? value
    : date.toLocaleString('zh-CN', { hour12: false })
}

async function refresh(): Promise<void> {
  loading.value = true
  error.value = null
  try {
    health.value = await fetchHealth()
  } catch (err) {
    health.value = null
    error.value = err instanceof Error ? err.message : '无法连接后端'
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  void refresh()
})
</script>

<template>
  <el-card class="health-card" shadow="never">
    <template #header>
      <div class="card-header">
        <div>
          <p class="card-eyebrow">BACKEND STATUS</p>
          <h2>后端连接检查</h2>
        </div>
        <el-button :loading="loading" @click="refresh">重新检查</el-button>
      </div>
    </template>

    <el-alert
      v-if="error"
      :title="error"
      type="error"
      :closable="false"
      show-icon
    />
    <el-descriptions v-else-if="health" :column="2" border>
      <el-descriptions-item label="状态">
        <el-tag type="success" effect="dark">
          {{ health.status === 'ok' ? '服务正常' : health.status }}
        </el-tag>
      </el-descriptions-item>
      <el-descriptions-item label="服务">{{ health.service }}</el-descriptions-item>
      <el-descriptions-item label="版本">{{ health.version }}</el-descriptions-item>
      <el-descriptions-item label="环境">{{ health.environment }}</el-descriptions-item>
      <el-descriptions-item label="检查时间" :span="2">
        {{ formatTime(health.time) }}
      </el-descriptions-item>
    </el-descriptions>
    <div v-else class="loading-state">
      <el-tag type="info">正在检查后端</el-tag>
    </div>
  </el-card>
</template>

<style scoped>
.health-card {
  border: 1px solid #e3eaf5;
  border-radius: 18px;
}

.card-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
}

.card-eyebrow {
  color: #6b7a99;
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.16em;
  margin-bottom: 4px;
}

.card-header h2 {
  font-size: 18px;
  font-weight: 700;
}

.loading-state {
  padding: 24px 0;
}

@media (max-width: 600px) {
  .card-header {
    align-items: flex-start;
    flex-direction: column;
  }
}
</style>
