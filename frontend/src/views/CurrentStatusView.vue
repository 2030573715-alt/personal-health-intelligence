<script setup lang="ts">
import { computed, defineAsyncComponent, onMounted, ref } from 'vue'

import ScoreDonut from '../components/ScoreDonut.vue'
import StatePanel from '../components/StatePanel.vue'
import StatusPill from '../components/StatusPill.vue'
import { asApiError, type ApiError } from '../api/client'
import { fetchV3CurrentStatus, type V3CurrentStatus, type V3DimensionKey } from '../api/v3'
import { navigate, replaceRoute, useRoute } from '../router'
import { formatMetricValue, formatSignedNumber } from '../utils/format'
import { trendTone } from '../utils/labels'
import { isV3DimensionKey } from '../v3Constants'

/* the factor list is only needed once a dimension is picked, so its code is
   fetched with the first pick rather than with the page */
const DimensionFactorsAsync = defineAsyncComponent(() => import('../components/DimensionFactors.vue'))

/* ── 首页三层 ─────────────────────────────────────────────────────────────
   ① 一句话结论：状态 + 最值得关注的项，不复述分数
   ② 四维圆环：总分只在环心出现一次，维度分在环下小标签
   ③ 选中维度后是它的因子，否则是 2–3 条变化（数值、对比、方向）

   过程量（4/4 维度有效、数据覆盖 99%）与解释性长句不在首屏；覆盖率、算法
   版本与免责说明在健康档案与页脚。分数全部来自后端，前端不做任何换算。 */

const status = ref<V3CurrentStatus | null>(null)
const loading = ref(true)
const error = ref<ApiError | null>(null)
const route = useRoute()

const evaluation = computed(() => status.value?.evaluation ?? null)

/* Which dimension the ring shows is part of the address, so a selection can
   be linked, reloaded and restored. A key the backend does not know is
   dropped rather than shown as an empty selection. */
const selectedKey = computed<V3DimensionKey | null>(() => {
  const key = route.value.query.dimension ?? ''
  return isV3DimensionKey(key) ? key : null
})

/* 结论句：评级只在这里出现一次，环心因此不再重复它。
   沿用后端 headline_base 的说法（「一般」带引号），只去掉括号里的分数；
   直接拼成“当前整体状态一般”会在评级为“状态很好”时读成“状态状态很好”。
   有效维度数、覆盖率这类过程量不上首屏：缺维度时由圆环的灰色虚线扇区和
   环心的「数据不足」说明，数字在健康档案。 */
const headline = computed(() => {
  if (!status.value) return ''
  const rating = status.value.evaluation.overall_rating
  const state = rating ? `当前整体状态为「${rating}」` : '当前数据不足，无法给出整体评级'
  const item = status.value.top_changes[0]
  return item ? `${state}；最值得关注：${item.metric_label}${item.trend_label_cn}。` : `${state}。`
})

async function load(): Promise<void> {
  loading.value = true
  error.value = null
  try {
    status.value = await fetchV3CurrentStatus()
  } catch (caught) {
    error.value = asApiError(caught)
    status.value = null
  } finally {
    loading.value = false
  }
}

/* the address follows the ring, and the history does not: picking through
   four dimensions must not fill the back button with four entries */
function selectDimension(key: string | null): void {
  replaceRoute('/dashboard', { dimension: key })
}

function goMetric(metric: string): void {
  navigate(`/metric/${metric}`)
}

onMounted(load)
</script>

<template>
  <div class="view-stack v3-home">
    <StatePanel v-if="loading" kind="loading" />
    <StatePanel v-else-if="error" kind="error" :error="error" action-label="重新加载" @retry="load" />

    <template v-else-if="status && evaluation">
      <!-- ① 结论 -->
      <h1 class="home-headline">{{ headline }}</h1>

      <!-- ② 四维圆环：角度即权重，颜色即分数，环心是总分 -->
      <section class="donut-card glass-card" aria-label="四维评分">
        <ScoreDonut
          :selected="selectedKey"
          :dimensions="status.dimensions"
          :overall-score="evaluation.overall_score"
          @update:selected="selectDimension"
        />
        <p class="donut-date">数据截至 {{ evaluation.evaluation_date }}</p>
      </section>

      <!-- ③ 选中维度后是它的因子，否则是 2–3 条变化：数值、对比、方向 -->
      <DimensionFactorsAsync v-if="selectedKey" :dimension-key="selectedKey" />

      <section v-else class="change-grid" aria-label="最值得关注的变化">
        <article
          v-for="item in status.top_changes"
          :key="item.metric"
          class="change-card glass-card"
          role="button"
          tabindex="0"
          @click="goMetric(item.metric)"
          @keydown.enter.prevent="goMetric(item.metric)"
          @keydown.space.prevent="goMetric(item.metric)"
        >
          <div class="change-head">
            <h2>{{ item.metric_label }}</h2>
            <StatusPill :tone="trendTone(item.trend_label)" :text="item.trend_label_cn" :dot="false" />
          </div>
          <div class="change-values">
            <strong>{{ formatMetricValue(item.current_value, item.unit) }}</strong>
            <span v-if="item.reference_value !== null">
              上一周期 {{ formatMetricValue(item.reference_value, item.unit) }}
            </span>
          </div>
          <p v-if="item.difference !== null" class="change-delta">
            变化 {{ formatSignedNumber(item.difference, 2) }}
            <template v-if="item.difference_percent !== null">
              （{{ formatSignedNumber(item.difference_percent, 1) }}%）
            </template>
          </p>
        </article>
        <p v-if="!status.top_changes.length" class="change-empty">当前窗口没有达到阈值的重点变化。</p>
      </section>
    </template>
  </div>
</template>

<style scoped>
.v3-home {
  gap: var(--space-6);
}

.home-headline {
  margin: 0;
  color: var(--color-text-primary);
  font-size: clamp(var(--font-size-xl), 2.6vw, 34px);
  font-weight: var(--font-weight-semibold);
  line-height: 1.32;
  letter-spacing: -0.02em;
  text-wrap: balance;
}

.donut-card {
  display: grid;
  justify-items: center;
  gap: var(--space-1);
  padding: var(--space-5) clamp(var(--space-4), 3vw, var(--space-8)) var(--space-4);
}

.donut-date {
  margin: 0;
  color: var(--color-text-secondary);
  font-size: var(--font-size-sm);
  font-weight: var(--font-weight-semibold);
}

.change-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: var(--space-4);
}

.change-card {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
  min-width: 0;
  padding: var(--space-4) var(--space-5);
  cursor: pointer;
  outline: none;
  transition: transform 200ms ease, border-color 200ms ease, box-shadow 200ms ease;
}

.change-card:hover {
  transform: translateY(-2px);
  border-color: color-mix(in srgb, var(--color-accent) 45%, transparent);
}

.change-card:focus-visible {
  box-shadow: 0 0 0 3px color-mix(in srgb, var(--color-accent) 35%, transparent);
}

.change-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: var(--space-2);
}

.change-head h2 {
  margin: 0;
  color: var(--color-text-primary);
  font-size: var(--font-size-md);
  line-height: var(--line-tight);
}

.change-values {
  display: flex;
  flex-direction: column;
  gap: 3px;
}

.change-values strong {
  color: var(--color-text-primary);
  font-size: var(--font-size-xl);
  font-variant-numeric: tabular-nums;
  line-height: 1.15;
}

.change-values span,
.change-delta,
.change-empty {
  color: var(--color-text-secondary);
  font-size: var(--font-size-sm);
  font-variant-numeric: tabular-nums;
}

.change-delta,
.change-empty {
  margin: 0;
}

@media (max-width: 980px) {
  .change-grid {
    grid-template-columns: 1fr;
  }
}

@media (prefers-reduced-motion: reduce) {
  .change-card {
    transition: none;
  }
}
</style>
