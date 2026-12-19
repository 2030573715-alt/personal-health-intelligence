<script setup lang="ts">
import { computed, ref } from 'vue'

import type { V3Dimension } from '../api/v3'
import { formatPercentRatio } from '../utils/format'
import { V3_DIMENSION_BY_KEY } from '../v3Constants'

const props = defineProps<{
  dimensions: V3Dimension[]
  overallScore: number | null
  overallRating: string | null
  overallStatus: string
}>()
const emit = defineEmits<{ select: [key: string] }>()
const hovered = ref<string | null>(null)

const petalAngles = [0, 90, 180, 270]
const petalPath = 'M 160 150 C 133 128 120 88 145 38 C 151 26 169 26 175 38 C 200 88 187 128 160 150 Z'
const petals = computed(() =>
  props.dimensions.slice(0, 4).map((dim, index) => {
    const angle = petalAngles[index] ?? 0
    const rad = (angle * Math.PI) / 180
    const score = dim.score
    const hue = score === null ? 210 : Math.max(0, Math.min(120, score * 1.2))
    const fill = score === null ? 'url(#flower-insufficient)' : `hsl(${hue} 62% 70%)`
    const radius = 84
    const labelRadius = 108
    const meta = V3_DIMENSION_BY_KEY[dim.dimension_key]
    return {
      ...dim,
      angle,
      fill,
      x: 160 + Math.sin(rad) * radius,
      y: 160 - Math.cos(rad) * radius,
      labelX: 160 + Math.sin(rad) * labelRadius,
      labelY: 160 - Math.cos(rad) * labelRadius,
      short: dim.short_label || meta?.short || dim.label.slice(0, 2),
      aria: score === null ? `${dim.label}：数据不足，未参与评估。点击查看详情` : `${dim.label}：${score.toFixed(1)} 分，${dim.rating ?? '暂无评级'}；数据覆盖 ${formatPercentRatio(dim.data_coverage)}。点击查看详情`,
      cover: formatPercentRatio(dim.factor_weight_coverage),
    }
  }),
)
function onKey(event: KeyboardEvent, key: string) {
  if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); emit('select', key) }
}
</script>

<template>
  <div class="flower-wrap">
    <svg class="health-flower" viewBox="0 0 320 320" role="group" aria-label="四瓣花健康总览">
      <defs>
        <pattern id="flower-insufficient" patternUnits="userSpaceOnUse" width="8" height="8" patternTransform="rotate(35 160 160)">
          <rect width="8" height="8" fill="#cbd5e1" />
          <line x1="0" y1="0" x2="0" y2="8" stroke="#94a3b8" stroke-width="2" />
        </pattern>
        <filter id="flower-shadow" x="-20%" y="-20%" width="140%" height="140%">
          <feDropShadow dx="0" dy="4" stdDeviation="4" flood-color="#18335c" flood-opacity="0.14" />
        </filter>
      </defs>
      <g v-for="petal in petals" :key="petal.dimension_key" class="petal-group" :class="{ muted: petal.score === null }">
        <g
          class="petal-hit"
          role="button"
          tabindex="0"
          :aria-label="petal.aria"
          @click="emit('select', petal.dimension_key)"
          @keydown="onKey($event, petal.dimension_key)"
          @mouseenter="hovered = petal.dimension_key"
          @mouseleave="hovered = null"
          @focus="hovered = petal.dimension_key"
          @blur="hovered = null"
        >
          <path class="petal-shape" :d="petalPath" :fill="petal.fill" :transform="`rotate(${petal.angle} 160 160)`" filter="url(#flower-shadow)" />
          <text class="petal-score" :x="petal.x" :y="petal.y + 4" text-anchor="middle">{{ petal.score === null ? '数据不足' : petal.score.toFixed(0) }}</text>
          <text class="petal-label" :x="petal.labelX" :y="petal.labelY + 4" text-anchor="middle">{{ petal.short }}</text>
        </g>
      </g>
      <circle cx="160" cy="160" r="50" fill="#0f2744" />
      <text x="160" y="157" text-anchor="middle" class="center-score">{{ overallScore === null ? '—' : overallScore.toFixed(1) }}</text>
      <text x="160" y="178" text-anchor="middle" class="center-label">{{ overallRating ?? '数据不足' }}</text>
      <text x="160" y="194" text-anchor="middle" class="center-sub">总分 / 100</text>
    </svg>
    <div v-if="hovered" class="flower-tooltip" role="status">
      <template v-for="petal in petals" :key="petal.dimension_key">
        <template v-if="hovered === petal.dimension_key">
          <strong>{{ petal.label }}</strong>
          <span v-if="petal.score !== null">{{ petal.score.toFixed(1) }} 分 · {{ petal.rating }}</span>
          <span v-else>数据不足（不显示 0 分）</span>
          <span>因子权重覆盖 {{ petal.cover }} · 数据覆盖 {{ formatPercentRatio(petal.data_coverage) }}</span>
          <p>{{ petal.summary }}</p>
        </template>
      </template>
    </div>
    <ul class="sr-only">
      <li v-for="petal in petals" :key="petal.dimension_key">{{ petal.aria }}</li>
    </ul>
  </div>
</template>

<style scoped>
.flower-wrap { position: relative; width: min(100%, 430px); margin-inline: auto; }
.health-flower { display: block; width: 100%; height: auto; aspect-ratio: 1; overflow: visible; }
.petal-hit { cursor: pointer; outline: none; }
.petal-shape { transition: filter 0.22s ease, opacity 0.22s ease; transform-origin: 160px 160px; }
.petal-hit:hover .petal-shape, .petal-hit:focus-visible .petal-shape { filter: brightness(1.05) drop-shadow(0 6px 12px rgba(23, 62, 120, 0.22)); }
.petal-hit:focus-visible .petal-shape { stroke: #0b1b2d; stroke-width: 4px; }
.petal-score { font-size: 23px; font-weight: 800; fill: #12233c; font-variant-numeric: tabular-nums; pointer-events: none; }
.petal-label { font-size: 13px; font-weight: 700; fill: #16304f; pointer-events: none; }
.petal-group.muted .petal-score { font-size: 14px; }
.center-score { font-size: 30px; font-weight: 800; fill: #fff; font-variant-numeric: tabular-nums; }
.center-label { font-size: 14px; font-weight: 700; fill: #dce9ff; }
.center-sub { font-size: 9px; fill: #a9bfe0; letter-spacing: 0.05em; }
.flower-tooltip { position: absolute; left: 50%; bottom: 2px; z-index: 4; width: min(92%, 360px); transform: translateX(-50%); padding: 10px 12px; border: 1px solid var(--v3-line, #d5e2f2); border-radius: 12px; background: var(--v3-surface, #fff); box-shadow: var(--v3-shadow, 0 12px 26px rgba(18, 44, 82, 0.12)); font-size: 12px; line-height: 1.5; display: grid; gap: 2px; color: var(--v3-ink, #14233b); }
.flower-tooltip strong { font-size: 13px; }
.flower-tooltip span { color: var(--v3-muted, #61738b); }
.flower-tooltip p { color: var(--v3-muted, #61738b); font-size: 11px; margin: 2px 0 0; }
.sr-only { position: absolute; width: 1px; height: 1px; padding: 0; margin: -1px; overflow: hidden; clip: rect(0,0,0,0); white-space: nowrap; border: 0; }
@media (prefers-reduced-motion: reduce) { .petal-shape { transition: none; } }
</style>
