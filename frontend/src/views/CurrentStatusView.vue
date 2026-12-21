<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'

import HealthOverview from '../components/HealthOverview.vue'
import NowSkeleton from '../components/NowSkeleton.vue'
import StatePanel from '../components/StatePanel.vue'
import { asApiError, type ApiError } from '../api/client'
import { fetchV3CurrentStatus, type V3CurrentStatus, type V3DimensionKey } from '../api/v3'
import { replaceRoute, useRoute } from '../router'
import { isV3DimensionKey } from '../v3Constants'

/* ── 首页三层 ─────────────────────────────────────────────────────────────
   ① 一句话结论：状态 + 最值得关注的项，不复述分数
   ② 四维圆环：总分只在环心出现一次；选中维度后环心换成维度分，右侧展开详情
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
function selectDimension(key: V3DimensionKey | null): void {
  replaceRoute('/dashboard', { dimension: key })
}

onMounted(load)
</script>

<template>
  <div class="view-stack v3-home">
    <!-- the space the page will take, so nothing moves when the scores land -->
    <NowSkeleton v-if="loading" />
    <StatePanel v-else-if="error" kind="error" :error="error" action-label="重新加载" @retry="load" />

    <template v-else-if="status && evaluation">
      <!-- ① 结论 -->
      <h1 class="home-headline">{{ headline }}</h1>

      <!-- ② 圆环 + 详情面板；③ 环下：选中维度后是它的因子，否则是 2–3 条变化 -->
      <HealthOverview
        :dimensions="status.dimensions"
        :overall-score="evaluation.overall_score"
        :selected="selectedKey"
        :changes="status.top_changes"
        :date="evaluation.evaluation_date"
        @update:selected="selectDimension"
      />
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
</style>
