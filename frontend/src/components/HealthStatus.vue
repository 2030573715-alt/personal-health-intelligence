<script setup lang="ts">
import { onMounted, ref } from 'vue'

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
  <section class="health-card plain-card" aria-labelledby="health-card-title">
    <header class="card-header">
      <h2 id="health-card-title">后端连接</h2>
      <button type="button" class="btn btn-small" :disabled="loading" @click="refresh">
        {{ loading ? '检查中…' : '重新检查' }}
      </button>
    </header>

    <p v-if="error" class="notice notice-danger" role="alert">{{ error }}</p>
    <dl v-else-if="health" class="health-grid">
      <div>
        <dt>状态</dt>
        <dd>
          <span class="health-dot" :class="{ down: health.status !== 'ok' }" aria-hidden="true" />
          {{ health.status === 'ok' ? '服务正常' : health.status }}
        </dd>
      </div>
      <div><dt>服务</dt><dd>{{ health.service }}</dd></div>
      <div><dt>版本</dt><dd>{{ health.version }}</dd></div>
      <div><dt>环境</dt><dd>{{ health.environment }}</dd></div>
      <div class="wide"><dt>检查时间</dt><dd>{{ formatTime(health.time) }}</dd></div>
    </dl>
    <p v-else class="muted" role="status">正在检查后端…</p>
  </section>
</template>

<style scoped>
.health-card {
  display: grid;
  gap: var(--space-4);
}

.card-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-4);
}

.card-header h2 {
  font-size: var(--font-size-lg);
}

.health-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: var(--space-3) var(--space-6);
}

.health-grid div {
  min-width: 0;
}

.health-grid .wide {
  grid-column: 1 / -1;
}

.health-grid dt {
  color: var(--color-text-tertiary);
  font-size: var(--font-size-xs);
}

.health-grid dd {
  margin-top: var(--space-1);
  font-size: var(--font-size-sm);
  overflow-wrap: anywhere;
}

.health-dot {
  display: inline-block;
  width: 8px;
  height: 8px;
  margin-right: var(--space-2);
  border-radius: 50%;
  background: var(--color-success);
  vertical-align: baseline;
}

.health-dot.down {
  background: var(--color-danger);
}

@media (max-width: 600px) {
  .card-header {
    align-items: flex-start;
    flex-direction: column;
  }

  .health-grid {
    grid-template-columns: 1fr;
  }
}
</style>
