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
  gap: 16px;
  min-width: 0;
  padding: 22px 24px;
  border: 1px dashed #cbd9eb;
  border-radius: 16px;
  background: #fbfdff;
}

.state-panel.kind-error,
.state-panel.state-permission {
  border-color: #efc5cb;
  background: #fff8f9;
}

.kind-empty {
  background: #f9fbfe;
}

.state-spinner {
  width: 26px;
  height: 26px;
  flex: 0 0 auto;
  border: 3px solid #d6e3f5;
  border-top-color: #2d69d9;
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
  color: #5f7190;
  background: #e9f0fb;
  font-weight: 800;
}

.state-permission .state-glyph,
.kind-error .state-glyph {
  color: #a12d35;
  background: #ffe2e7;
}

.state-copy {
  min-width: 0;
  flex: 1;
}

.state-copy h2 {
  margin: 0;
  color: #1b2d48;
  font-size: 16px;
}

.state-copy p {
  margin: 5px 0 0;
  color: #66758c;
  font-size: 13px;
  line-height: 1.55;
  overflow-wrap: anywhere;
}

.state-copy .state-hint {
  color: #8b5864;
}

.state-action {
  border: 1px solid #c3d4ec;
  border-radius: 10px;
  padding: 8px 13px;
  background: #ffffff;
  color: #1c4da3;
  font-weight: 700;
  cursor: pointer;
}

.state-action:hover {
  background: #eef4ff;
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
