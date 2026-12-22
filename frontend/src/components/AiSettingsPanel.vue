<script setup lang="ts">
/* ══ AI 设置 ══════════════════════════════════════════════════════════════
   The AI's address, model and key can be changed here. The backend keeps
   the key and never sends it back: this form is told whether one is set and
   its last four characters, which is enough to tell two keys apart and not
   enough to use one. Leaving the key field empty keeps the key already
   stored, so the address and the model can be changed without typing the key
   again.

   The test button calls the model for real with what is in the form and
   shows what it answered. It sends no health data: the whole message is a
   ping asking for four characters back. */
import { computed, onMounted, ref } from 'vue'

import StatusPill from './StatusPill.vue'
import { asApiError, type ApiError } from '../api/client'
import { fetchAiSettings, saveAiSettings, testAiSettings } from '../api/ai'
import type { AiSettings, AiSettingsTestResult } from '../api/types'

const current = ref<AiSettings | null>(null)
const loading = ref(true)
const loadError = ref<ApiError | null>(null)

const enabled = ref(true)
const baseUrl = ref('')
const model = ref('')
const apiKey = ref('')
/** the reader asked for the stored key to be removed */
const clearingKey = ref(false)

const saving = ref(false)
const saveError = ref<ApiError | null>(null)
const saved = ref(false)

const testing = ref(false)
const result = ref<AiSettingsTestResult | null>(null)

const keyState = computed(() => {
  const settings = current.value
  if (!settings) return ''
  if (clearingKey.value) return '保存后将清除密钥'
  if (apiKey.value.trim()) return '将使用新填写的密钥'
  if (!settings.has_key) return '还没有密钥'
  const origin = settings.key_source === 'page' ? '页面上保存的' : '后端 .env 的'
  return `已设置（${origin}，尾号 ${settings.key_hint ?? '—'}）`
})

const dirty = computed(
  () =>
    enabled.value !== (current.value?.enabled ?? true) ||
    baseUrl.value.trim() !== (current.value?.base_url ?? '') ||
    model.value.trim() !== (current.value?.model ?? '') ||
    apiKey.value.trim() !== '' || clearingKey.value,
)

async function load(): Promise<void> {
  loading.value = true
  loadError.value = null
  try {
    const settings = await fetchAiSettings()
    current.value = settings
    enabled.value = settings.enabled
    baseUrl.value = settings.base_url
    model.value = settings.model
    apiKey.value = ''
    clearingKey.value = false
  } catch (caught) {
    loadError.value = asApiError(caught)
  } finally {
    loading.value = false
  }
}

/** What the backend is told about the key. Nothing typed and nothing asked
    for means "keep what is stored", and the field is left out of the request
    entirely. A cleared key is sent as an empty string, which the backend
    treats as "remove it". */
function keyPayload(): string | null {
  if (clearingKey.value) return ''
  const typed = apiKey.value.trim()
  return typed === '' ? null : typed
}

async function save(): Promise<void> {
  if (saving.value) return
  saving.value = true
  saveError.value = null
  saved.value = false
  try {
    const settings = await saveAiSettings({
      enabled: enabled.value,
      base_url: baseUrl.value.trim(),
      model: model.value.trim(),
      api_key: keyPayload(),
    })
    current.value = settings
    apiKey.value = ''
    clearingKey.value = false
    saved.value = true
  } catch (caught) {
    saveError.value = asApiError(caught)
  } finally {
    saving.value = false
  }
}

async function test(): Promise<void> {
  if (testing.value) return
  testing.value = true
  result.value = null
  saved.value = false
  try {
    result.value = await testAiSettings({
      base_url: baseUrl.value.trim(),
      model: model.value.trim(),
      api_key: keyPayload(),
    })
  } catch (caught) {
    const error = asApiError(caught)
    result.value = {
      ok: false,
      reply: null,
      model: model.value.trim() || null,
      latency_ms: 0,
      error_code: error.code,
      error_message: error.message,
    }
  } finally {
    testing.value = false
  }
}

/** Clearing is asked for, then saved: the backend removes the key it holds,
    and `.env`'s key is no longer used either. */
function clearKey(): void {
  apiKey.value = ''
  clearingKey.value = true
  void save()
}

onMounted(load)
</script>

<template>
  <section class="panel ai-settings" aria-labelledby="ai-settings-title">
    <div class="section-head">
      <div>
        <h2 id="ai-settings-title">AI 设置</h2>
      </div>
      <StatusPill
        v-if="current"
        :text="current.configured ? '已配置' : '未配置'"
        :tone="current.configured ? 'positive' : 'muted'"
      />
    </div>

    <p v-if="loading" class="muted" role="status">正在读取 AI 配置…</p>
    <p v-else-if="loadError" class="notice notice-danger" role="alert">
      AI 配置暂不可用：{{ loadError.message }}
    </p>

    <form v-else class="settings-form" @submit.prevent="save">
      <div class="field">
        <label for="ai-base-url">接口地址</label>
        <input
          id="ai-base-url"
          v-model="baseUrl"
          class="text-control"
          type="url"
          inputmode="url"
          autocomplete="off"
          spellcheck="false"
          placeholder="https://open.bigmodel.cn/api/paas/v4/"
        />
      </div>

      <div class="field">
        <label for="ai-model">模型</label>
        <input
          id="ai-model"
          v-model="model"
          class="text-control"
          type="text"
          autocomplete="off"
          spellcheck="false"
          placeholder="glm-4.7-flash"
        />
      </div>

      <div class="field">
        <label for="ai-key">API Key</label>
        <input
          id="ai-key"
          v-model="apiKey"
          class="text-control"
          type="password"
          autocomplete="off"
          spellcheck="false"
          placeholder="留空表示不修改"
          @input="clearingKey = false"
        />
        <p class="field-note">{{ keyState }}</p>
      </div>

      <label class="switch">
        <input v-model="enabled" type="checkbox" />
        <span>启用 AI</span>
      </label>

      <div class="actions">
        <button type="button" class="btn" :disabled="testing || saving" @click="test">
          {{ testing ? '正在测试…' : '测试连通性' }}
        </button>
        <button type="submit" class="btn btn-primary" :disabled="saving || testing || !dirty">
          {{ saving ? '正在保存…' : '保存' }}
        </button>
        <button
          v-if="current?.has_key"
          type="button"
          class="btn btn-quiet"
          :disabled="saving || testing"
          @click="clearKey"
        >
          清除密钥
        </button>
      </div>

      <p v-if="saveError" class="notice notice-danger" role="alert">
        保存失败 · {{ saveError.code }}：{{ saveError.message }}
      </p>
      <p v-else-if="saved" class="notice generation-success" role="status">已保存。</p>

      <!-- what the model actually answered -->
      <div
        v-if="result"
        class="notice"
        :class="result.ok ? 'generation-success' : 'notice-danger'"
        role="status"
      >
        <div v-if="result.ok">
          <strong>连通正常 · {{ result.model }} · {{ result.latency_ms }} ms</strong>
          <p v-if="result.reply">模型回应：{{ result.reply }}</p>
        </div>
        <div v-else>
          <strong>未连通 · {{ result.error_code ?? '未知错误' }}</strong>
          <p>{{ result.error_message ?? '没有可显示的原因。' }}</p>
        </div>
      </div>
    </form>
  </section>
</template>

<style scoped>
.ai-settings {
  display: grid;
  gap: var(--space-4);
}

.settings-form {
  display: grid;
  gap: var(--space-4);
  max-width: 640px;
}

.field {
  display: grid;
  gap: var(--space-1);
}

.field label {
  color: var(--color-text-secondary);
  font-size: var(--font-size-xs);
  font-weight: var(--font-weight-semibold);
}

.text-control {
  width: 100%;
  min-height: 36px;
  padding: var(--space-2) var(--space-3);
  border: 1px solid var(--color-border-strong);
  border-radius: var(--radius-sm);
  background: var(--color-surface-solid);
  color: var(--color-text-primary);
  font-size: var(--font-size-sm);
}

.text-control:focus-visible {
  outline: 2px solid var(--color-focus);
  outline-offset: 1px;
}

.field-note {
  margin: 0;
  color: var(--color-text-tertiary);
  font-size: var(--font-size-xs);
}

.switch {
  display: inline-flex;
  align-items: center;
  gap: var(--space-2);
  color: var(--color-text-primary);
  font-size: var(--font-size-sm);
  cursor: pointer;
}

.actions {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-2);
}

.btn-quiet {
  border-color: transparent;
  background: none;
  color: var(--color-text-secondary);
}

.muted {
  margin: 0;
  color: var(--color-text-secondary);
  font-size: var(--font-size-sm);
}
</style>
