<script setup lang="ts">
import { computed } from 'vue'

import { ApiError } from '../api/client'

type StateKind = 'loading' | 'empty' | 'error' | 'permission'

const props = withDefaults(
  defineProps<{
    kind?: StateKind
    title?: string
    message?: string
    error?: unknown
    actionLabel?: string
  }>(),
  { kind: 'empty', title: '', message: '', actionLabel: '' },
)

const emit = defineEmits<{ retry: [] }>()

const permission = computed(
  () => props.kind === 'permission' || (props.error instanceof ApiError && props.error.isPermissionError),
)
const resolvedTitle = computed(() => {
  if (props.title) return props.title
  if (props.kind === 'loading') return '正在加载数据'
  if (permission.value) return '无权访问此数据'
  if (props.kind === 'empty') return '暂无数据'
  return '加载失败'
})
const resolvedMessage = computed(() => {
  if (props.message) return props.message
  if (props.error instanceof Error) return props.error.message
  if (props.kind === 'empty') return '当前时间窗口或筛选条件下没有可显示的数据。'
  if (props.kind === 'loading') return '正在从后端获取真实数据，请稍候。'
  return '请稍后重试。'
})
const showAction = computed(() => Boolean(props.actionLabel) && props.kind !== 'loading')
</script>

<template>
  <div
    class="state-panel"
    :class="[`kind-${props.kind}`, { 'state-permission': permission }]"
    :role="props.kind === 'error' || permission ? 'alert' : 'status'"
  >
    <div v-if="props.kind === 'loading'" class="state-spinner" aria-hidden="true" />
    <div v-else class="state-glyph" aria-hidden="true">{{ permission ? '!' : props.kind === 'empty' ? '∅' : '!' }}</div>
    <div class="state-copy">
      <h2>{{ permission ? '无权访问此数据' : resolvedTitle }}</h2>
      <p>{{ resolvedMessage }}</p>
      <p v-if="permission" class="state-hint">当前浏览器或账户没有读取该数据的权限（HTTP 401/403）。请检查登录状态后重试。</p>
    </div>
    <button v-if="showAction" type="button" class="state-action" @click="emit('retry')">
      {{ props.actionLabel }}
    </button>
  </div>
</template>

<style scoped>
.state-panel {
  display: flex;
  align-items: center;
  gap: var(--space-4);
  min-width: 0;
  padding: var(--space-6) var(--space-6);
  border: 1px dashed var(--color-border);
  border-radius: var(--radius-md);
  background: var(--color-surface-muted);
}

.state-panel.kind-error,
.state-panel.state-permission {
  border-color: color-mix(in srgb, var(--color-danger) 26%, transparent);
  background: var(--tone-danger-bg);
}

.kind-empty {
  background: var(--color-surface-muted);
}

.state-spinner {
  width: 26px;
  height: 26px;
  flex: 0 0 auto;
  border: 3px solid var(--color-border);
  border-top-color: var(--color-accent);
  border-radius: 50%;
  animation: spin 0.8s linear infinite;
}

.state-glyph {
  display: grid;
  place-items: center;
  width: 30px;
  height: 30px;
  flex: 0 0 auto;
  border-radius: 50%;
  color: var(--color-text-secondary);
  background: var(--color-accent-soft);
  font-weight: var(--font-weight-bold);
}

.state-permission .state-glyph,
.kind-error .state-glyph {
  color: var(--tone-danger-text);
  background: var(--tone-danger-bg);
}

.state-copy {
  min-width: 0;
  flex: 1;
}

.state-copy h2 {
  margin: 0;
  color: var(--color-text-primary);
  font-size: var(--font-size-md);
}

.state-copy p {
  margin: var(--space-1) 0 0;
  color: var(--color-text-secondary);
  font-size: var(--font-size-sm);
  line-height: var(--line-normal);
  overflow-wrap: anywhere;
}

.state-copy .state-hint {
  color: var(--tone-danger-text);
}

.state-action {
  border: 1px solid var(--color-border);
  border-radius: var(--radius-sm);
  padding: var(--space-2) var(--space-3);
  background: var(--color-surface-solid);
  color: var(--color-accent-strong);
  font-weight: var(--font-weight-semibold);
  cursor: pointer;
}

.state-action:hover {
  background: var(--color-accent-soft);
}

@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}

@media (max-width: 560px) {
  .state-panel {
    align-items: flex-start;
    flex-wrap: wrap;
  }
}
</style>
